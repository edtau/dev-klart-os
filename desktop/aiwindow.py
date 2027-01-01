"""AI: local help with writing, code and pictures. Super + A.

Everything runs on this computer through Ollama. The window starts Ollama when it opens and
offers to download the model a mode needs, with its size, before the first question.
"""
import os
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, PREFS, CombinedHeader, Sheet, add, glass, box, button, follow, label, launch, mark, menu, message, Notice, run_async, scroll, use_style
from gi.repository import Gtk, Gdk, Gio, GLib, Pango
import ai
import design
import aiactions
import aimake
import models
import palette
import termopts
import tune

TRANSCRIPT = os.environ.get("KLART_AI_TRANSCRIPT")  # Tests read finished answers here.
PICTURES = ("image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp")


def called(name):
    """A model as the store calls it, and not Ollama's name for it. Short enough for the header."""
    name = T(models.title(name))
    return name if len(name) <= 30 else name[:29].rstrip() + "…"


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("AI"))
        glass(self)
        self.set_default_size(760, 600)
        self.client, self.hardware = ai.Ollama(), ai.read_hardware()
        self.advice, self.stand_in = ai.recommend(self.hardware), {}  # Mode -> another model that is here.
        self.mode, self.ready, self.busy = "skriva", False, False
        self.stop, self.closed = threading.Event(), threading.Event()  # Answer, window.
        self.turns = {mode: [] for mode in ai.MODES}
        self.has = {}  # Model name -> on this computer (True/False), once checked.
        self.picture = self.document = self.tune = None
        self.maker = aimake.Maker(self)  # Bild and Musik: what is made here instead of written.
        self.where, self.rate = {}, {}  # Model -> processor/grafik, tokens a second: the line beside it.
        self.source = {mode: None for mode in ai.MODES}  # The document the latest answer is about.
        self.summary = False
        page = box(True)
        Sheet(self, page, design.READ)

        # KLART LUFT 2.0: the modes as quiet centred words in the combined header, the model
        # and + to the right, then Minimera, Maximera and Stäng. No toolbar of its own.
        modes = box(space=28)
        mark(modes, "modes")
        self.tabs = {}
        group = None
        for mode, (title, _) in ai.MODES.items():
            tab = Gtk.RadioButton.new_with_label_from_widget(group, T(title))
            tab.set_mode(False)
            group = group or tab
            tab.connect("toggled", lambda t, m=mode: t.get_active() and self.switch(m))
            number = list(ai.MODES).index(mode) + 1
            tab.set_tooltip_text(T(ai.GUIDE[mode]) + f"  ·  Ctrl + {number}")
            self.tabs[mode] = add(modes, tab)
        right = box(space=6)
        # The model that answers, and the way to another: a click or Ctrl + M shows those on the computer.
        self.model_label = label("", "small")
        self.model_label.set_justify(Gtk.Justification.RIGHT)
        self.model_label.set_xalign(1)
        self.model_button = add(right, mark(Gtk.Button(focus_on_click=False), "flat"))
        self.model_button.add(self.model_label)
        self.model_button.set_tooltip_text(T("Byt modell · Ctrl + M"))
        self.model_button.get_accessible().set_name(T("Byt modell"))
        self.model_button.set_margin_start(design.SPACE)  # Never against the modes, however long its name.
        self.model_button.connect("clicked", lambda *_: self.choose_model())
        self.vision = {}  # Models from elsewhere: whether they can look at pictures, once asked.
        # A new conversation is only something to offer once there is one (Ctrl+N always works).
        self.new_button = add(right, button("Ny konversation · Ctrl + N", self.clear, glyph="+"))
        self.new_button.set_no_show_all(True)
        handle = add(page, CombinedHeader(self, end=[right], title=modes))
        mark(handle.bar, "ai-head")

        self.view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        for side in ("left", "right"):
            getattr(self.view, f"set_{side}_margin")(22)
        self.view.set_top_margin(16)
        self.view.set_bottom_margin(16)
        self.text = self.view.get_buffer()
        self.text.create_tag("who", weight=Pango.Weight.BOLD, pixels_above_lines=14, pixels_below_lines=2)
        self.text.create_tag("made", pixels_above_lines=8)
        self.colors()
        follow(self.colors, self)
        self.answer_mark = None
        # Before the first question: a short guide and the model, instead of an empty page.
        self.pages = add(page, Gtk.Stack(), True)
        self.pages.add_named(self.guide_page(), "guide")
        self.scroller = scroll(self.view, Gtk.PolicyType.NEVER)
        self.pages.add_named(self.scroller, "chat")
        self.following = True
        self.scroller.get_vadjustment().connect("value-changed", self.scrolled)

        # Shown when the mode's model is not on this computer yet.
        self.offer = add(page, box(space=10, cls="bar"))
        self.offer_text = add(self.offer, label(""), True)
        self.offer_text.set_line_wrap(True)
        self.progress = add(self.offer, Gtk.ProgressBar(valign=Gtk.Align.CENTER))
        self.progress.set_size_request(150, -1)
        self.fetch = add(self.offer, button("Hämta", self.download))
        self.offer_help = add(self.offer, self.help_row())

        # What KLART can do with the latest answer: fixed actions, run on a click. The model only writes.
        self.answer_bar = add(page, box(space=8, cls="bar"))
        mark(self.answer_bar, "answer-actions")
        self.answer_name = add(self.answer_bar, label("Svaret", "small"))
        self.answer_buttons = {
            "copy": add(self.answer_bar, button("Kopiera", self.copy_answer)),
            "save": add(self.answer_bar, button("Spara som fil", self.save_answer)),
            "note": add(self.answer_bar, button("Ny anteckning", self.note_answer)),
            "code": add(self.answer_bar, button("Öppna i VSCodium", self.code_answer)),
        }
        self.made_buttons = {
            "open": add(self.answer_bar, button("Öppna", lambda: self.maker.open())),
            "folder": add(self.answer_bar, button("Visa i mappen", lambda: self.maker.folder())),
            "background": add(self.answer_bar, button("Använd som bakgrund", lambda: self.maker.background())),
            "program": add(self.answer_bar, button("Ändra i LMMS", lambda: self.maker.program())),
        }
        self.answer_buttons["copy"].set_tooltip_text(T("Ctrl + Shift + C"))
        self.answer_buttons["save"].set_tooltip_text(T("Ctrl + S"))
        self.answer_bar.set_no_show_all(True)
        for child in self.answer_bar.get_children():
            child.show()

        compose = add(page, box(space=6, cls="bar"))
        mark(compose, "compose")
        self.attach = add(compose, mark(button("Bifoga bild", self.choose_picture), "attach"))
        self.attach.set_tooltip_text(T("Ctrl + O, dra in en bild eller klistra in med Ctrl + V"))
        # Writing and code read documents: their text goes with the question.
        self.attach_document = add(compose, mark(button("Bifoga dokument", self.choose_document), "attach"))
        self.attach_document.set_tooltip_text(T("Ctrl + O eller dra in ett dokument: text, Writer, Word eller PDF"))
        # Musik: sound, or notes that can be changed in a music program. A song of one's own gets drums.
        self.attach_tune = add(compose, mark(button("Bifoga MIDI", self.choose_tune), "attach"))
        self.attach_tune.set_tooltip_text(T("Ctrl + O eller dra in en MIDI-låt, så görs trummor till den"))
        self.as_midi = add(compose, mark(Gtk.ToggleButton(label=T("Som MIDI"), focus_on_click=False), "attach"))
        self.as_midi.set_tooltip_text(T("Noter i stället för ljud, att ändra i ett musikprogram"))
        self.as_midi.connect("toggled", lambda *_: self.notes_or_sound())
        self.tune_chip = add(compose, button("", lambda: self.set_tune(None), raw=True))
        self.tune_chip.set_tooltip_text(T("Ta bort låten"))
        self.chip = add(compose, button("", lambda: self.set_picture(None)))
        self.chip.set_tooltip_text(T("Ta bort bilden"))
        self.document_chip = add(compose, button("", lambda: self.set_document(None), raw=True))
        self.document_chip.set_tooltip_text(T("Ta bort dokumentet"))
        self.entry = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.entry.set_left_margin(8)
        self.entry.set_top_margin(6)
        self.entry.set_bottom_margin(6)
        self.entry.get_accessible().set_name(T("Fråga"))
        field = Gtk.ScrolledWindow(min_content_height=44, max_content_height=140, propagate_natural_height=True)
        field.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        field.add(self.entry)
        # The question field as in the refined mockup: "Vad vill du göra?" while empty, a round
        # send arrow at the end.
        holder = Gtk.Overlay()
        holder.add(field)
        self.hint = label("Vad vill du göra?", "hint")
        self.hint.set_valign(Gtk.Align.CENTER)
        self.hint.set_margin_start(10)
        holder.add_overlay(self.hint)
        holder.set_overlay_pass_through(self.hint, True)
        self.entry.get_buffer().connect("changed", lambda b: self.hint.set_visible(b.get_char_count() == 0))
        add(compose, holder, True)
        mark(compose, "ask")
        self.entry.connect("key-press-event", self.key)
        self.send_button = add(compose, button("Skicka", self.send, glyph="↑"))
        mark(self.send_button, "send")
        self.send_button.set_valign(Gtk.Align.CENTER)
        keys = T("Enter skickar · Shift + Enter ny rad · Esc stoppar")
        self.entry.set_tooltip_text(keys)
        self.send_button.set_tooltip_text(keys)

        # Only messages and progress. Where the AI runs is said once, beside the model; the keys
        # are told where they are used.
        self.status = Notice(page, "Startar lokal AI …", limit=70)
        if ai.live_session():
            self.status.set_tooltip_text(T("I livesystemet hamnar modeller i arbetsminnet och försvinner vid omstart."))

        targets = [Gtk.TargetEntry.new("text/uri-list", 0, 0)]
        self.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.COPY)
        self.connect("drag-data-received", self.dropped)
        self.connect("key-press-event", self.window_key)
        self.connect("destroy", lambda *_: (self.stop.set(), self.closed.set()))  # What is being made goes on (aimake).
        self.show_all()
        self.offer.hide()
        self.switch("skriva")
        self.entry.grab_focus()
        run_async(lambda: ai.start(self.client), self.started, self.failed)

    def guide_page(self):
        outer = box(True, cls="reading")
        inner = add(outer, box(True, space=10), True)
        inner.set_halign(Gtk.Align.CENTER)
        inner.set_valign(Gtk.Align.CENTER)
        inner.set_size_request(600, -1)
        # One calm question and one line on what the chosen mode does. The modes themselves are the
        # words in the header (Ctrl + 1 to 6): no cards repeating them in the middle.
        question = add(inner, label("Hur kan jag stötta dig idag?", "ai-question"))
        question.set_halign(Gtk.Align.CENTER)
        self.guide_line = add(inner, label("", "ai-subline", raw=True))
        self.guide_line.set_halign(Gtk.Align.CENTER)
        self.guide_line.set_margin_bottom(18)
        self.guide_model = add(inner, label(""))
        self.guide_model.set_line_wrap(True)
        # Centred under the question, as the line above it: one axis down the middle of the page.
        self.guide_model.set_justify(Gtk.Justification.CENTER)
        self.guide_model.set_xalign(0.5)
        line = add(inner, box(space=10))
        line.set_halign(Gtk.Align.CENTER)  # Under the words, also before there is any progress to show.
        self.guide_progress = add(line, Gtk.ProgressBar(valign=Gtk.Align.CENTER))
        self.guide_progress.set_size_request(design.SIDEBAR, -1)
        self.guide_fetch = add(line, mark(button("Hämta", self.download), "suggested-action"))
        self.guide_progress.set_no_show_all(True)
        self.guide_fetch.set_no_show_all(True)
        self.guide_help = add(inner, self.help_row())
        self.guide_help.set_halign(Gtk.Align.CENTER)
        return outer

    def help_row(self):
        """When the local AI cannot start or a model cannot be fetched: what to do next, as buttons
        (ai.help_actions). Hidden until something went wrong."""
        row = box(space=8)
        for text, command in ai.help_actions(termopts.terminal()):
            action = self.retry if command is None else (lambda c=command: launch(self, *c))
            add(row, button(text, action))
        row.set_no_show_all(True)
        for child in row.get_children():
            child.show_all()
        return row

    def trouble(self, shown):
        for row in (self.offer_help, self.guide_help):
            row.set_visible(shown)

    def retry(self):
        """Försök igen: start the local AI again, and look for the model once it answers."""
        self.trouble(False)
        self.status.set_text(T("Startar lokal AI …"))
        run_async(lambda: ai.start(self.client), self.started, self.failed)

    def update_guide(self, error=None):
        kind = self.maker.kind()
        if kind:
            self.guide_line.set_text(T("Beskriv en låt så skrivs den i noter, ett spår för varje instrument." if kind is tune.MIDI else ai.GUIDE[self.mode]))
            about, offer = self.maker.guide(kind)
            self.guide_model.set_text(about)
            self.guide_fetch.set_label(offer)
            self.guide_fetch.set_visible(bool(offer))
            self.trouble(False)
            return
        name = self.model()
        has = self.has.get(name)
        self.guide_line.set_text(T(ai.GUIDE[self.mode]))
        self.guide_model.set_text(error or ai.model_status(self.mode, name, has))
        size = ai.SIZES.get(name)
        self.guide_fetch.set_label(T("Hämta {name}", name=called(name)) + (f" · {ai.size_text(size)}" if size else ""))
        self.guide_fetch.set_visible(has is False and not error)

    def colors(self):
        """Text colours from the palette, again when the desktop switches light and dark."""
        c, table = palette.colors(P["dark"]), self.text.get_tag_table()
        for name, props in (("you", {"foreground": c["muted"]}),
                            ("code", {"family": palette.MONO, "paragraph-background": c["panel"], "left-margin": 34}),
                            ("note", {"style": Pango.Style.ITALIC, "foreground": c["dim"]})):
            tag = table.lookup(name) or self.text.create_tag(name)
            for key, value in props.items():
                tag.set_property(key, value)

    # ------------------------------------------------------------------ the model
    def choose_model(self):
        """The models on the computer that can do what the mode asks, the one in use marked, and the store."""
        mode, kind = self.mode, self.maker.kind()
        notes = kind is tune.MIDI
        if kind and not notes:
            menu(self, [(f"{kind.name}   " + T("används"), lambda: None), None,
                        ("Fler modeller …", lambda: launch(self, "klart", "models", kind.key))], at=self.model_button)
            return

        def look():
            here = [name for name, _size in self.client.models()]
            for name in here:
                if mode == "bild" and name not in models.BY_KEY and name not in self.vision:
                    self.vision[name] = self.client.sees(name)
            return here

        if notes:  # The one that writes thinks out songs in notes too.
            mode = "skriva"

        def done(here):
            if self.closed.is_set() or mode != ("skriva" if self.mode == "musik" else self.mode):
                return
            now, own = self.model(), ai.own(mode, P, self.advice)
            wanted = [name for name in here if models.suits(name, mode, self.vision.get)]
            names = [*(() if own in wanted else (own,)), *wanted]
            rows = [(f"{called(name)}   " + (T("används") if name == now else
                                                                                       T("rekommenderas") if name in (self.advice.text, self.advice.code) else ""),
                     lambda key=name: self.use_model(mode, "" if key == own else key)) for name in names]
            use = mode if mode in models.TITLES else "skriva"
            menu(self, [*rows, None, ("Fler modeller …", lambda: launch(self, "klart", "models", use))], at=self.model_button)
        run_async(look, done, lambda _err: launch(self, "klart", "models"))

    def use_model(self, mode, name):
        """Another model for this mode, from the next question on. Kept, and the same in Inställningar."""
        change = getattr(self.get_application(), "change", PREFS.change)
        change(**{ai.SETTING[mode]: name})
        self.show_place()
        self.render()
        if self.ready:
            self.check_model()
        self.entry.grab_focus()

    # ------------------------------------------------------------------ state
    def model(self, mode=None):
        mode = mode or self.mode
        mode = "skriva" if mode == "musik" else mode
        return self.stand_in.get(mode) if not P[ai.SETTING[mode]] and mode in self.stand_in else ai.model_for(mode, P, self.advice)

    def started(self, version):
        self.ready = True
        self.status.set_text("")
        self.trouble(False)
        self.check_model()

    def failed(self, err):
        """Said once: on the guide while it is shown, otherwise in the bar above the field."""
        text = T("Lokal AI kunde inte starta: {err}", err=err)
        self.status.set_text("")
        if self.maker.kind():  # Made without Ollama.
            return
        self.update_guide(text)
        self.fetch.hide()
        self.progress.hide()
        self.trouble(True)
        if self.pages.get_visible_child_name() == "guide":
            self.offer.hide()
        else:
            self.offer_text.set_text(text)
            self.offer.show()

    def switch(self, mode):
        self.mode = mode
        self.tabs[mode].set_active(True)
        self.attach.set_visible(mode == "bild")
        self.attach_document.set_visible(mode not in ("bild", "datorn", "musik"))
        for widget in (self.attach_tune, self.as_midi):
            widget.set_visible(mode == "musik")
        self.set_tune(self.tune if mode == "musik" else None)
        self.set_picture(self.picture if mode == "bild" else None)
        self.set_document(self.document if mode not in ("bild", "datorn", "musik") else None)
        self.show_place()
        self.render()
        if self.ready or self.maker.kind():
            self.check_model()
        if mode == "datorn":  # Read the knowledge once the tab is drawn, so the first question is quick.
            GLib.idle_add(self.read_knowledge)
        self.entry.grab_focus()

    def read_knowledge(self):
        import expert
        expert.index()
        return False

    def check_model(self):
        """Is the mode's model here? Nobody has chosen one, KLART's own is not fetched, but another that is
        made for the same thing is: then that one answers, and nothing is asked."""
        if self.maker.kind():
            self.offer.hide()
            self.update_guide()
            return
        mode, name = self.mode, self.model()

        def look():
            here = dict(self.client.models())
            if models.full(name) in here or P[ai.SETTING[mode]]:
                return models.full(name) in here, None
            return False, models.instead("skriva" if mode == "datorn" else mode, here, self.hardware.ram_gb)

        def done(found):
            has, other = found
            if other:
                self.stand_in[mode] = other
                if mode == self.mode:
                    self.show_place()
                self.offer_model(other, True)
            else:
                self.offer_model(name, has)
        run_async(look, done, lambda err: self.status.set_text(str(err)))

    def offer_model(self, name, has):
        self.has[name] = has
        if name != self.model():
            return
        if has and getattr(self, "send_when_ready", False):
            self.send_when_ready = False
            GLib.idle_add(self.send)
        self.update_guide()
        if has or self.pages.get_visible_child_name() == "guide":
            self.offer.hide()  # The guide offers the model itself.
            return
        size = ai.SIZES.get(name)
        what = ai.WHAT[self.mode]
        self.offer_text.set_text(T("För {what} behövs {sized}. Den hämtas en gång och körs sedan utan internet.",
                                   what=T(what), sized=called(name) + (f" ({ai.size_text(size)})" if size else "")))
        self.progress.set_fraction(0)
        self.progress.hide()
        self.fetch.show()
        self.fetch.set_sensitive(True)
        self.offer.show()

    def download(self):
        if self.maker.kind():
            self.maker.fetch()
            return
        name = self.model()
        for fetch in (self.fetch, self.guide_fetch):
            fetch.set_sensitive(False)
        self.progress.show()
        self.guide_progress.show()

        def progress(done, total, status):
            for bar in (self.progress, self.guide_progress):
                GLib.idle_add(bar.set_fraction, done / total if total else 0)
            GLib.idle_add(self.status.set_text, T("Hämtar {name} · {status}", name=called(name), status=status))

        def fetched(_):
            self.status.set_text(T("{name} är hämtad", name=called(name)))
            self.guide_progress.hide()
            self.guide_fetch.set_sensitive(True)
            self.check_model()

        def failed(err):
            self.status.set_text(str(err))
            for fetch in (self.fetch, self.guide_fetch):
                fetch.set_sensitive(True)
            self.trouble(True)  # Hämta stays for another try; the settings and the log beside it.
        run_async(lambda: self.client.pull(name, progress, self.closed.is_set), fetched, failed)

    # ------------------------------------------------------------------ conversation
    def show_place(self):
        """Lokalt · qwen3.5:4b over processor · 8 token/s: where the AI runs and how fast it answered."""
        name, kind = self.model(), self.maker.kind()
        if kind is tune.MIDI and self.has.get(name):
            self.model_label.set_text(ai.status_line(called(name), live=ai.live_session()))
            self.hint.set_text(T(self.maker.hint(kind)))
            return
        self.model_label.set_text(ai.status_line(kind.name, live=ai.live_session()) if kind else
                                  ai.status_line(called(name), self.where.get(name), self.rate.get(name), ai.live_session()))
        self.hint.set_text(T(self.maker.hint(kind) if kind else "Vad vill du göra?"))

    def last_answer(self):
        turns = self.turns[self.mode]
        return turns[-1]["content"] if turns and turns[-1]["role"] == "assistant" and not self.busy else None

    def last_asked(self):
        asked = [t for t in self.turns[self.mode] if t["role"] == "user"]
        return asked[-1] if asked else {}

    def last_question(self):
        return self.last_asked().get("question", "")

    def render(self):
        self.text.set_text("")
        self.new_button.set_visible(bool(self.turns[self.mode]))
        answer, made = self.last_answer(), self.maker.latest()
        self.answer_bar.set_visible(bool(answer or made))
        for button_ in self.answer_buttons.values():
            button_.set_visible(not made)
        self.answer_buttons["code"].set_visible(bool(answer) and bool(aiactions.code(answer)[0]))
        for button_ in self.made_buttons.values():
            button_.set_visible(bool(made))
        if made:
            self.made_buttons["background"].set_visible(made["kind"] == "rita")
            self.made_buttons["program"].set_visible(made["kind"] == "midi" and self.maker.has_program())
            self.made_buttons["open"].set_label(T("Öppna" if made["kind"] == "rita" else "Spela"))
        self.answer_name.set_text(T("Svaret" if not made else "Bilden" if made["kind"] == "rita" else "Låten" if made["kind"] == "midi" else "Musiken"))
        if not self.turns[self.mode]:
            self.pages.set_visible_child_name("guide")
            self.update_guide()
            self.offer.hide()
            return
        self.pages.set_visible_child_name("chat")
        for turn in self.turns[self.mode]:
            self.show_turn(turn["role"], turn.get("shown", turn["content"]), bool(turn.get("images")))
            if turn.get("file"):
                self.maker.show(turn)
            if turn.get("klart"):  # Datorn: the documentation's own lines, under the question they answer.
                self.text.insert_with_tags_by_name(self.text.get_end_iter(), "\n" + turn["klart"] + "\n", "note")

    def show_klart(self, turn):
        """Datorn: KLART's own lines for the question, at once and word for word, before the model
        has read a word. On an old processor its answer takes a minute; the right command does not.
        Read here, not in the worker: the knowledge is read in Swedish, and a worker doing that would
        switch the language under this window."""
        import expert
        lines = expert.shown(turn.get("question", ""))
        if not lines:
            return
        turn["klart"] = lines
        self.text.insert_with_tags_by_name(self.text.get_end_iter(), "\n" + lines + "\n", "note")
        if TRANSCRIPT:
            with open(TRANSCRIPT + "-klart", "a", encoding="utf-8") as out:
                out.write(f"{lines!r}\n")

    def show_turn(self, role, content, picture=False):
        end = self.text.get_end_iter()
        if self.text.get_char_count():
            self.text.insert(end, "\n")
        self.text.insert_with_tags_by_name(self.text.get_end_iter(), (T("Du") if role == "user" else "AI") + "\n", "who")
        if picture:
            self.text.insert_with_tags_by_name(self.text.get_end_iter(), T("[bild]") + "\n", "note")
        for code, piece in ai.blocks(content) if content else ():
            tags = ["code"] if code else (["you"] if role == "user" else [])
            self.text.insert_with_tags_by_name(self.text.get_end_iter(), piece + "\n", *tags)

    def scroll_down(self):
        adj = self.scroller.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def scrolled(self, adj):
        """Whether the end is in view. An answer is followed only from there: on an old computer it
        takes minutes, and meanwhile the person may be reading further up."""
        self.following = adj.get_value() + adj.get_page_size() >= adj.get_upper() - design.TARGET

    def scroll_back(self, place, tries=20):
        """To where the person was reading, once the text drawn anew has its height."""
        adj = self.scroller.get_vadjustment()
        if adj.get_upper() - adj.get_page_size() < place and tries:
            GLib.timeout_add(25, self.scroll_back, place, tries - 1)
        else:
            adj.set_value(place)
        return False

    def send(self):
        if self.busy:
            self.stop.set()
            self.maker.stop.set()
            return
        question = self.entry.get_buffer().get_property("text").strip()
        if (question or self.tune) and self.maker.kind(question):
            self.maker.send(self.maker.kind(question), question)
            return
        if not question and not self.picture and not self.document:
            return
        if not self.ready:
            self.status.set_text(T("Lokal AI startar fortfarande …"))
            return
        if self.has.get(self.model()) is False:
            self.status.set_text(T("Hämta modellen först."))
            return
        mode, name = self.mode, self.model()
        try:
            document = None
            if self.document and mode != "bild":
                text, cut = ai.document_text(self.document)
                document = (Path(self.document).name, text, cut)
            default = T("Sammanfatta dokumentet.") if document else T("Beskriv bilden.")
            turn = ai.message(mode, question or default, [self.picture] if self.picture else [], document)
            turn["question"] = question or default  # The words asked, for titles of saved answers.
            if self.summary and document:
                turn["summary"] = True  # Saved beside its document as "… – sammanfattning.md".
            self.source[mode] = self.document if document else None
        except (OSError, ai.DocumentError) as err:
            message(self, str(err))
            return
        fresh = getattr(self, "fresh_next", None)
        if fresh:  # Its own thread: the health report, a question from the search, a summary.
            turn.update(fresh=True, system=fresh if isinstance(fresh, str) else None)
        self.fresh_next = None
        start = self.begin(turn)
        self.status.set_text(T("{name} svarar …", name=called(name)))
        history = ai.conversation(mode, list(self.turns[mode]))
        if mode == "datorn":
            # KLART-hjälpen: the documentation and this computer's facts go with the latest question.
            # Read in the worker, so the window never waits for systemctl or dpkg.
            import expert
            turns = list(self.turns[mode])

            def ask():
                return self.client.chat(name, expert.conversation(turns), piece, self.stop.is_set,
                                        gpu=P["ai_gpu"] != "off", temperature=0.2)
        else:
            def ask():
                return self.client.chat(name, history, piece, self.stop.is_set, gpu=P["ai_gpu"] != "off")

        def piece(text):
            GLib.idle_add(self.stream, mode, text)

        def done(answer):
            self.finish(mode, start, answer)

        def failed(err):
            self.finish(mode, start, "")
            self.status.set_text(str(err))
        run_async(ask, done, failed)

    def begin(self, turn):
        """The question into the conversation, and the window as it is while the answer comes. Where the answer starts."""
        mode = self.mode
        if not self.turns[mode]:
            self.text.set_text("")
            self.pages.set_visible_child_name("chat")
            self.offer.hide()
            self.new_button.show()
        self.turns[mode].append(turn)
        self.show_turn("user", turn.get("shown", turn["content"]), "images" in turn)
        if mode == "datorn":
            self.show_klart(turn)
        self.entry.get_buffer().set_text("")
        self.set_picture(None)
        self.set_document(None)
        self.set_tune(None)
        self.text.insert_with_tags_by_name(self.text.get_end_iter(), "\nAI\n", "who")
        start = self.text.get_end_iter().get_offset()
        self.busy = True
        self.answer_bar.hide()
        self.stop.clear()
        self.send_button.set_label("■")
        self.send_button.set_tooltip_text(T("Stoppa · Esc"))
        self.send_button.get_accessible().set_name(T("Stoppa"))
        self.following = True
        GLib.idle_add(self.scroll_down)
        return start

    def idle_again(self):
        self.busy = False
        self.send_button.set_label("↑")
        self.send_button.set_tooltip_text(T("Skicka · Enter"))
        self.send_button.get_accessible().set_name(T("Skicka"))

    def finish_made(self, mode, turn):
        """A picture or a tune is there, or was stopped: then what was asked for stands in the field again."""
        self.idle_again()
        if turn:
            self.turns[mode].append(turn)
        else:
            asked = self.turns[mode].pop()
            if mode == self.mode and not self.entry.get_buffer().get_char_count():
                self.entry.get_buffer().set_text(asked["question"])
                self.set_tune(asked.get("tune"))
        if mode == self.mode:
            self.render()
            GLib.idle_add(self.scroll_down)

    def stream(self, mode, text):
        if mode == self.mode and self.busy:
            self.text.insert(self.text.get_end_iter(), text)
            if self.following:
                GLib.idle_add(self.scroll_down)
        return False

    def finish(self, mode, start, answer):
        self.idle_again()
        if answer:
            self.turns[mode].append({"role": "assistant", "content": answer})
            self.status.set_text("")
            name = self.model(mode)
            if getattr(self.client, "speed", None):
                self.rate[name] = self.client.speed
            run_async(lambda: self.client.where(name), lambda w: (self.where.__setitem__(name, w), self.show_place()),
                      lambda err: None)
            if self.summary and self.source.get(mode):
                self.summary = False
                self.status.set_text(T("Spara som fil lägger sammanfattningen bredvid {name}.",
                                       name=Path(self.source[mode]).name))
            if TRANSCRIPT:
                with open(TRANSCRIPT, "a", encoding="utf-8") as out:
                    out.write(f"{mode}\t{answer!r}\n")
        elif self.turns[mode] and self.turns[mode][-1]["role"] == "user" and not self.turns[mode][-1].get("klart"):
            self.turns[mode].pop()  # Nothing came back: let the question be asked again.
        # A Datorn question keeps KLART's lines even without an answer: they are the answer then.
        if mode == self.mode:
            at_end, place = self.following, self.scroller.get_vadjustment().get_value()
            self.render()
            GLib.idle_add(self.scroll_down if at_end else lambda: self.scroll_back(place))

    def clear(self):
        if not self.busy:
            self.turns[self.mode] = []
            self.set_picture(None)
            self.show_place()
            self.render()

    # ------------------------------------------------------------------ pictures
    def set_picture(self, path):
        self.picture = path
        self.chip.set_visible(bool(path))
        if path:
            self.chip.set_label(Path(path).name + "  ×")
        if self.mode == "bild" and not self.busy:  # A picture to look at asks for another model than one to be made.
            self.show_place()
            if self.ready or self.maker.kind():
                self.check_model()

    # ------------------------------------------------------------------ songs in notes
    def set_tune(self, path):
        """A song to make drums to. What comes of it is notes, so there is nothing to choose then."""
        self.tune = path
        self.tune_chip.set_visible(bool(path))
        if path:
            self.tune_chip.set_label(Path(path).name + "  ×")
        self.as_midi.set_visible(self.mode == "musik" and not path)
        self.notes_or_sound()

    def notes_or_sound(self):
        if self.mode == "musik":
            self.show_place()
            if self.pages.get_visible_child_name() == "guide":
                self.update_guide()

    def choose_tune(self):
        picker = Gtk.FileChooserNative(title=T("Välj MIDI-låt"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        songs = Gtk.FileFilter()
        songs.set_name(T("MIDI-låtar"))
        for suffix in tune.midi.SUFFIXES:
            songs.add_pattern("*" + suffix)
            songs.add_pattern("*" + suffix.upper())
        picker.add_filter(songs)
        if picker.run() == Gtk.ResponseType.ACCEPT and picker.get_filename():
            self.set_tune(picker.get_filename())
        picker.destroy()
        self.entry.grab_focus()

    # ------------------------------------------------------------------ documents
    def ask(self, question, document=None, fresh=True, send=True):
        """A question from elsewhere in KLART, in its own thread: sent as soon as the model is
        there; without the model the guide offers it first."""
        if self.mode in ("bild", "musik") or (document and self.mode != "skriva"):
            self.switch("skriva")
        if document:
            self.set_document(str(document))
        self.entry.get_buffer().set_text(question)
        self.fresh_next = fresh
        if not send:
            self.entry.grab_focus()
            return
        self.send_when_ready = True
        if self.ready and self.has.get(self.model()):
            self.send_when_ready = False
            self.send()

    def summarize(self, path):
        """Utforskaren's Sammanfatta med AI: the document attached, a short summary asked for."""
        self.summary = True
        self.ask(T("Sammanfatta dokumentet kort, med det viktigaste först."), path)

    # ------------------------------------------------------------------ what KLART does with an answer
    def copy_answer(self):
        answer = self.last_answer()
        if answer:
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(answer, -1)
            clipboard.store()
            self.status.set_text(T("Svaret är kopierat."))

    def save_answer(self):
        answer = self.last_answer()
        if not answer:
            return
        question, source = self.last_question(), self.source.get(self.mode)
        suggested = aiactions.summary_file(source) if source and self.last_asked().get("summary") else \
            aiactions.file_for(question, source)
        picker = Gtk.FileChooserNative(title=T("Spara svaret"), transient_for=self, action=Gtk.FileChooserAction.SAVE)
        picker.set_do_overwrite_confirmation(True)
        picker.set_current_folder(str(suggested.parent))
        picker.set_current_name(suggested.name)
        if picker.run() == Gtk.ResponseType.ACCEPT and picker.get_filename():
            target = Path(picker.get_filename())
            try:
                target.write_text(aiactions.text_of(question, answer), encoding="utf-8")
                self.status.set_text(T("Sparat som {name}.", name=target.name))
            except OSError as err:
                self.status.set_text(str(err))
        picker.destroy()

    def note_answer(self):
        answer = self.last_answer()
        if not answer:
            return
        try:
            page = aiactions.note(self.last_question() or T("AI-svar"), answer)
        except (OSError, ValueError) as err:
            self.status.set_text(str(err))
            return
        launch(self, "klart", "notes", str(page))
        self.status.set_text(T("I Anteckningar under AI → Svar."))

    def code_answer(self):
        answer = self.last_answer()
        try:
            path = aiactions.code_file(answer) if answer else None
        except OSError as err:
            self.status.set_text(str(err))
            return
        if path:
            launch(self, "codium", str(path))
            self.status.set_text(T("Koden ligger i {path}.", path=str(path).replace(str(Path.home()), "~")))

    def ask_about_health(self):
        """The health report attached and the question written. It is sent as soon as the model is
        there, so the answer starts by itself; without the model the guide offers it first."""
        import health
        path = health.report_path()
        if path.is_file():
            self.ask(T("Vad i hälsorapporten ska jag göra något åt först, och vad kan vänta? "
                       "Högst fem korta punkter."), path, fresh=ai.HEALTH)

    def set_document(self, path):
        self.document = path
        self.document_chip.set_visible(bool(path))
        if path:
            self.document_chip.set_label(Path(path).name + "  ×")

    def choose_document(self):
        picker = Gtk.FileChooserNative(title=T("Välj dokument"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        documents = Gtk.FileFilter()
        documents.set_name(T("Dokument"))
        for suffix in sorted(ai.DOCUMENTS):
            documents.add_pattern("*" + suffix)
            documents.add_pattern("*" + suffix.upper())
        picker.add_filter(documents)
        if picker.run() == Gtk.ResponseType.ACCEPT and picker.get_filename():
            if self.mode in ("bild", "musik"):
                self.switch("skriva")
            self.set_document(picker.get_filename())
        picker.destroy()

    def choose_picture(self):
        picker = Gtk.FileChooserNative(title=T("Välj bild"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        images = Gtk.FileFilter()
        images.set_name(T("Bilder"))
        for mime in PICTURES:
            images.add_mime_type(mime)
        picker.add_filter(images)
        if picker.run() == Gtk.ResponseType.ACCEPT and picker.get_filename():
            if self.mode != "bild":
                self.switch("bild")
            self.set_picture(picker.get_filename())
        picker.destroy()

    def dropped(self, _widget, _context, _x, _y, data, _info, _time):
        for uri in data.get_uris():
            path = Gio.File.new_for_uri(uri).get_path()
            if path and Gio.content_type_guess(path, None)[0] in PICTURES:
                self.switch("bild")
                self.set_picture(path)
                return
            if path and tune.suffixed(path):
                self.switch("musik")
                self.set_tune(path)
                return
            if path and Path(path).suffix.lower() in ai.DOCUMENTS:
                if self.mode in ("bild", "musik"):
                    self.switch("skriva")
                self.set_document(path)
                return

    def paste_picture(self):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if not clipboard.wait_is_image_available():
            return False
        image = clipboard.wait_for_image()
        fd, path = tempfile.mkstemp(prefix="klart-ai-", suffix=".png")
        os.close(fd)
        image.savev(path, "png", [], [])
        self.switch("bild")
        self.set_picture(path)
        return True

    # ------------------------------------------------------------------ keys
    def key(self, _view, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not state & Gdk.ModifierType.SHIFT_MASK:
            self.send()
            return True
        if state == Gdk.ModifierType.CONTROL_MASK and Gdk.keyval_to_lower(event.keyval) == Gdk.KEY_v:
            return self.paste_picture()
        return False

    def window_key(self, _window, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        key = Gdk.keyval_to_lower(event.keyval)
        if key == Gdk.KEY_Escape and self.busy:
            self.stop.set()
            self.maker.stop.set()
        elif state == Gdk.ModifierType.CONTROL_MASK and key == Gdk.KEY_n:
            self.clear()
        elif state == Gdk.ModifierType.CONTROL_MASK and key == Gdk.KEY_o:
            {"bild": self.choose_picture, "musik": self.choose_tune}.get(self.mode, self.choose_document)()
        elif state == Gdk.ModifierType.CONTROL_MASK and key == Gdk.KEY_m:
            self.choose_model()
        elif state == Gdk.ModifierType.CONTROL_MASK and Gdk.KEY_1 <= key <= Gdk.KEY_6:
            self.switch(list(ai.MODES)[key - Gdk.KEY_1])
        elif state == Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK and key == Gdk.KEY_c \
                and self.last_answer():
            self.copy_answer()
        elif state == Gdk.ModifierType.CONTROL_MASK and key == Gdk.KEY_s and self.last_answer():
            self.save_answer()
        else:
            return False
        return True


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.AI", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        use_style()

    def do_command_line(self, line):
        show(self, line.get_arguments()[1:2], line.get_cwd(), self.get_active_window())
        return 0


def show(app, args, cwd=None, win=None):
    """AI: the window there is, or a new one, doing what args ask (a mode, halsa, or a
    request from Sök, the terminal or Utforskaren; paths are relative to cwd). Used by App on its
    own and by the running desktop (ui.Session), which opens it in its own process."""
    if args and (aiactions.request(args[0]) or ("",))[0] == "bok":
        import bookapp
        path = aiactions.request(args[0])[1]
        return bookapp.show(app, Path(cwd or ".") / path if path else None)
    win = win or Window(app)
    if args and args[0] in ai.MODES:
        win.switch(args[0])
    elif args and args[0] == "halsa":  # Inställningar → System → Fråga AI
        win.ask_about_health()
    elif args and aiactions.request(args[0]):
        kind, what = aiactions.request(args[0])
        if kind == "fråga":  # Super + Mellanslag: ? fråga
            win.ask(what)
        elif kind == "förklara":  # The terminal: Förklara med AI, in Kod, in a thread of its own.
            import termopts
            win.switch("kod")
            win.ask(termopts.explain_question(what, cwd))
        else:
            path = Path(cwd or ".") / what
            if kind == "sammanfatta":  # Utforskaren: Sammanfatta med AI
                win.summarize(path)
            else:  # Utforskaren: Fråga AI om filen, or klart ai rapport.odt
                win.ask("", path, send=False)
    win.present()
    return win


if __name__ == "__main__":
    GLib.set_prgname("se.klart.AI")  # Only for AI on its own: never inside the desktop.
    sys.exit(App().run(sys.argv))
