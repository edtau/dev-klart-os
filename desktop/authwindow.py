"""KLART's password window (auth.py): what will happen, one field, Avbryt and Fortsätt.

KLART LUFT: the same small window as KLART's other questions, with no title row. Enter goes on, Esc
or Avbryt leaves everything as it was. A wrong password says so in the window and can be tried again.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, label, mark, quiet_titlebar
from gi.repository import Gdk, GLib, Gtk
import auth
import catalog
import design

PASSWORD = {"password", "lösenord"}  # PAM's own words for it, in the languages of the system.


class Window(Gtk.Window):
    def __init__(self, app, request, closed, helper=auth.HELPER):
        super().__init__(title=T("Lösenord"), application=app, resizable=False,
                         window_position=Gtk.WindowPosition.CENTER)
        self.request, self.closed, self.helper = request, closed, helper
        self.talk = self.typed = None
        mark(self, "confirm")
        quiet_titlebar(self, close=False)
        heading, text = auth.words(request, T, catalog.BY_KEY)
        page = box(True, space=10, cls="paper")
        page.set_border_width(design.CONTENT)
        for words, cls in ((heading, "message-title"), (text, None)):
            line = add(page, label(words, cls, raw=True))
            line.set_line_wrap(True)
            line.set_max_width_chars(46)
        self.field = add(page, Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD,
                                         width_chars=34, margin_top=design.VSPACE))
        self.field.connect("activate", lambda *_: self.go())
        self.prompt("", True)
        self.status = add(page, label(" ", "small", raw=True))  # Keeps its row: nothing moves when it speaks.
        buttons = add(page, box(space=design.DERIVED["risk_gap"]))
        cancel = add(buttons, mark(Gtk.Button(label=T("Avbryt")), "secondary"))
        add(buttons, box(), True)
        self.on = add(buttons, mark(Gtk.Button(label=T("Fortsätt")), "primary"))
        cancel.connect("clicked", lambda *_: self.answer(None))
        self.on.connect("clicked", lambda *_: self.go())
        self.connect("delete-event", lambda *_: self.answer(None) or True)
        self.connect("key-press-event", lambda _w, event: event.keyval == Gdk.KEY_Escape and (self.answer(None) or True))
        self.add(page)
        page.show_all()
        self.set_keep_above(True)
        self.field.grab_focus()
        self.begin()
        self.present()

    def prompt(self, text, hidden):
        """The field asks for the password, or for what else PAM wants (a code from a phone)."""
        plain = text.rstrip(": ").casefold()
        words = T("Lösenord") if plain in PASSWORD or not plain else text.rstrip(": ")
        mine = self.request.user == GLib.get_user_name()
        if words == T("Lösenord") and not mine:  # An administrator's: say whose.
            words = T("Lösenord för") + " " + self.request.user
        self.field.set_visibility(not hidden)
        self.field.set_placeholder_text(words)
        self.field.get_accessible().set_name(words)

    def say(self, text):
        self.status.set_text(text or " ")

    def begin(self):
        """A new try. What is typed before the helper has asked waits for it."""
        self.typed = None
        self.talk = auth.Conversation(self.request, self.asked, self.say, self.done, self.helper)

    def asked(self, text, hidden):
        self.prompt(text, hidden)
        self.waiting = True
        if self.typed is not None:
            self.send()

    def go(self):
        if self.typed is not None or not self.field.get_text():
            self.field.grab_focus()
            return
        self.typed = self.field.get_text()
        self.field.set_text("")  # Not kept in the window: it is on its way to the helper.
        self.busy(True)
        if self.waiting:
            self.send()

    waiting = False  # The helper has asked and has no answer yet.

    def send(self):
        typed, self.typed, self.waiting = self.typed, None, False
        self.talk.send(typed)

    def busy(self, checking):
        self.field.set_sensitive(not checking)
        self.on.set_sensitive(not checking)
        self.say(T("Kontrollerar …") if checking else "")

    def done(self, ok, was_asked):
        """Right: polkit has been told, and the window goes. Wrong: once more."""
        self.waiting = False
        if ok:
            self.answer(True)
        elif was_asked:
            self.busy(False)
            self.say(T("Fel lösenord. Försök igen."))
            self.field.grab_focus()
            self.begin()
        else:  # Not one question: trying again would go on for ever.
            self.field.set_sensitive(False)
            self.on.set_sensitive(False)
            self.say(T("Det går inte att fråga efter lösenordet på den här datorn."))

    def answer(self, ok):
        self.leave()
        self.request.answer(ok)

    def leave(self):
        """Away, with nothing typed left behind."""
        if self.talk is not None:
            self.talk.stop()
            self.talk = None
        self.typed = None
        self.field.set_text("")
        self.closed()
        self.destroy()
