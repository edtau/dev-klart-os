"""Klarspråk on the screen: Inställningar → Datorn, the computer in whole sentences (plain.py).

Tab goes from word to word. On a word its choices lie under the sentence: type to find one, or use the
arrows, and Enter changes it. Ctrl + Z takes the last change back. The mouse does the same with two clicks.
The choices have a line of their own under each paragraph, so nothing moves while they come and go.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, add, box, label, mark, run_async
from gi.repository import Gdk, GLib, Gtk
import design
import plain

GAP = design.SPACE  # Between two lines of a paragraph.


class Lines(Gtk.Fixed):
    """Words and buttons one after the other, as text, on as many lines as the width needs."""
    blank = None

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_get_preferred_width(self):
        sizes = [(child.get_preferred_width()[1], self.space(child)) for child in self.get_children()] or [(0, 0)]
        return max(size for size, _gap in sizes), sum(map(sum, sizes))

    def space(self, child):
        """What a word has before it, unless it begins a line."""
        if not getattr(child, "after_space", False):
            return 0
        if self.blank is None:
            layout = child.create_pango_layout("n n")
            whole = layout.get_pixel_size()[0]
            layout.set_text("nn", -1)
            self.blank = whole - layout.get_pixel_size()[0]
        return self.blank

    def places(self, width):
        """[(child, x, y, width, height)] and how high it all is."""
        out, x, y, high = [], 0, 0, 0
        for child in self.get_children():
            wide = min(child.get_preferred_width()[1], max(width, 1))
            tall = child.get_preferred_height()[1]
            gap = self.space(child)
            if x and x + gap + wide > width and (gap or not isinstance(child, Gtk.Label)):
                x, y, high = 0, y + high + GAP, 0  # Never before a full stop or a comma: it follows its word.
            elif x:
                x += gap
            out.append((child, x, y, wide, tall))
            x, high = x + wide, max(high, tall)
        return out, y + high

    def do_get_preferred_height_for_width(self, width):
        height = self.places(width)[1]
        return height, height

    def do_get_preferred_height(self):
        return self.do_get_preferred_height_for_width(design.COLUMN)

    def do_size_allocate(self, area):
        self.set_allocation(area)
        for child, x, y, width, height in self.places(area.width)[0]:
            place = Gdk.Rectangle()
            place.x, place.y, place.width, place.height = area.x + x, area.y + y, width, height
            child.size_allocate(place)


class Choices(Gtk.Box):
    """The line under a paragraph: what the word above could be instead. Empty until a word is gone to."""

    def __init__(self):
        super().__init__(spacing=design.SPACE * 2)
        mark(self, "plain-choices")
        self.set_size_request(-1, design.TARGET)

    def show_for(self, word_button, found, at, pick):
        for old in self.get_children():
            old.destroy()
        if not found:
            add(self, label("Inget sådant här.", "small"))
            self.show_all()
            return
        # From the word's own place if there is room, otherwise as far to the left as is needed.
        buttons = []
        for n, (value, text) in enumerate(found):
            choice = Gtk.Button(label=text, can_focus=False)
            mark(mark(choice, "plain-choice"), "current", n == at)
            choice.connect("clicked", lambda _b, v=value: pick(v))
            buttons.append(choice)
        room, shown, wide = self.get_allocated_width(), [], 0
        order = sorted(range(len(buttons)), key=lambda n: (abs(n - at), n))  # The nearest ones, as many as fit.
        for n in order:
            buttons[n].show()
            size = buttons[n].get_preferred_width()[1] + self.get_spacing()
            if shown and wide + size > room:
                break
            shown.append(n)
            wide += size
        x = word_button.get_allocation().x - self.get_allocation().x
        for n in sorted(shown):
            self.pack_start(buttons[n], False, False, 0)
        self.get_children()[0].set_margin_start(max(0, min(x, room - wide)))


class Page:
    def __init__(self, page):
        """page: the Settings tab, whose content is filled."""
        self.page, self.win = page, page.win
        self.holder = add(page.content, box(True, space=design.SPACE, cls="plain"))
        self.holder.connect("destroy", lambda *_: setattr(self, "holder", None))
        self.words, self.before, self.typed, self.at, self.facts = [], [], "", 0, None
        self.fill()
        run_async(plain.gather, self.known, lambda err: None)

    def known(self, facts):
        if self.holder is None:
            return
        self.facts = facts
        self.again()

    def again(self):
        """Written anew after a change, with the same word in focus."""
        here = next((button.word.key for button in self.words if button.has_focus()), None)
        self.fill()
        if here:
            button = next((one for one in self.words if one.word.key == here), None)
            if button:
                button.grab_focus()

    def fill(self):
        for old in self.holder.get_children():
            old.destroy()
        self.words = []
        for paragraph in plain.paragraphs(P, self.change_setting, self.facts):
            lines, choices = Lines(), Choices()
            for n, parts in enumerate(paragraph):
                for m, part in enumerate(parts):
                    spaced = bool(n) if not m else isinstance(parts[m - 1], str) and parts[m - 1].endswith(" ")
                    if isinstance(part, str):
                        self.text(lines, part, spaced or part.startswith(" "))
                    else:
                        self.word(lines, part, choices, plain.said(parts), spaced)
            add(self.holder, lines)
            add(self.holder, choices)
        add(self.holder, label("Tab går till nästa ord. Skriv för att byta det.", "small"))
        self.holder.show_all()

    def text(self, lines, words, spaced):
        """Ordinary words, one label each, so a line can end anywhere."""
        for n, word in enumerate(words.split()):
            piece = Gtk.Label(label=word)
            piece.after_space = bool(n) or spaced
            mark(piece, "plain-text")
            lines.add(piece)

    def word(self, lines, word, choices, sentence, spaced):
        button = Gtk.Button(label=word.text or "…")
        button.get_child().set_ellipsize(3)
        mark(button, "plain-word")
        button.word, button.choices, button.after_space = word, choices, spaced
        button.get_accessible().set_name(word.called + ": " + word.text)
        button.get_accessible().set_description(sentence)
        button.connect("focus-in-event", lambda *_: self.entered(button) and False)
        button.connect("focus-out-event", lambda *_: self.left(button) and False)
        button.connect("key-press-event", self.key)
        button.connect("button-press-event", lambda *_: button.grab_focus() or False)
        lines.add(button)
        self.words.append(button)

    # ------------------------------------------------------------ one word
    def entered(self, button):
        self.typed = ""
        self.at = next((n for n, (value, _text) in enumerate(button.word.choices) if value == button.word.value), 0)
        self.draw(button)

    def left(self, button):
        button.set_label(button.word.text or "…")
        for old in button.choices.get_children():
            old.destroy()

    def draw(self, button):
        if button.choices.get_allocated_width() <= 1:  # Just made: the page has to have its width first.
            GLib.idle_add(lambda: self.holder is not None and button.has_focus() and self.draw(button) and False)
            return
        found = button.word.matching(self.typed)
        self.at = max(0, min(self.at, len(found) - 1))
        button.set_label(self.typed or button.word.text or "…")
        button.choices.show_for(button, found, self.at, lambda value: self.choose(button, value))

    def key(self, button, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask() & ~Gdk.ModifierType.SHIFT_MASK
        letter = Gdk.keyval_to_unicode(event.keyval)
        if state == Gdk.ModifierType.CONTROL_MASK and Gdk.keyval_to_lower(event.keyval) == Gdk.KEY_z:
            return self.undo()
        if state:
            return False
        found = button.word.matching(self.typed)
        if event.keyval in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_Left, Gdk.KEY_Up):
            self.at = (self.at + (1 if event.keyval in (Gdk.KEY_Right, Gdk.KEY_Down) else -1)) % max(1, len(found))
        elif event.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            return self.step(button, 1 if event.keyval == Gdk.KEY_Tab else -1)
        elif event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if found:
                self.choose(button, found[self.at][0])
            return True
        elif event.keyval == Gdk.KEY_BackSpace and self.typed:
            self.typed, self.at = self.typed[:-1], 0
        elif event.keyval == Gdk.KEY_Escape and self.typed:
            self.entered(button)
        elif letter >= 32 and letter != 127 and (self.typed or letter != 32):
            self.typed, self.at = self.typed + chr(letter), 0
        else:
            return False
        self.draw(button)
        return True

    def step(self, button, by):
        """To the next word, in the order they are read. Before the first and after the last, out of the page."""
        place = self.words.index(button) + by
        if not 0 <= place < len(self.words):
            return False
        self.words[place].grab_focus()
        return True

    def choose(self, button, value):
        word, was = button.word, button.word.value
        self.typed = ""
        if value == was:
            self.entered(button)
            return
        self.before.append((word.key, was))
        self.make(word, value)

    def make(self, word, value):
        """The change, off the GTK loop when it is not KLART's own: a network takes a while to join."""
        if word.key in P:
            word.change(value)
            if self.holder is not None:
                self.again()
            return
        word.value = value
        self.again_words(word)
        run_async(lambda: (word.change(value), plain.gather())[1], self.known, lambda err: self.known(plain.gather()))

    def again_words(self, word):
        """What was chosen shows at once; what came of it when the computer has answered."""
        for button in self.words:
            if button.word is word:
                self.entered(button)

    def change_setting(self, **updates):
        self.win.app.change(**updates)

    def undo(self):
        while self.before:
            key, was = self.before.pop()
            word = next((button.word for button in self.words if button.word.key == key), None)
            if word and any(value == was for value, _text in word.choices):
                self.make(word, was)
                break
        return True


def fill(page):
    return Page(page)
