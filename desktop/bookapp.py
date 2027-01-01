"""Boken: a whole book corrected by the local AI, chapter after chapter, and its suggestions gone through one by one.

Three calm pages and nothing else. Before: how long it takes here. Meanwhile: how far it has come. Then one
suggestion at a time, in the writer's own sentence, with Enter for yes and Delete for no. The work itself is
bookjob's and goes on without this window. The book is never changed: what is said yes to goes into a copy.
"""
from pathlib import Path
import subprocess
import threading

# widgets first: it selects GTK 3 before gi loads it.
from widgets import (T, P, CombinedHeader, Notice, Sheet, add, box, button, confirm, follow, glass, label, launch, mark, menu, run_async,
                     scroll)
from gi.repository import Gdk, GLib, Gtk
import ai
import bookjob
import create
import design
import lang
import manuscript
import models
import palette
import proof

LINE = 62  # Letters in a line of the book.
LOOK = 2  # Seconds between two looks at how far the work has come.


def number(count):
    return f"{count:,}".replace(",", "," if lang.point(".") == "." else "\u00a0")


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Boken"))
        glass(self)
        self.set_default_size(760, 560)
        self.noted = True  # After an error in the desktop it is not opened again by itself: the work never stopped.
        self.closed, self.client = threading.Event(), ai.Ollama()
        self.hardware = ai.read_hardware()
        self.book = self.job = self.answers = None  # The document, what is asked for, and what has been said.
        self.chapter, self.at, self.has, self.saved = "", 0, None, None
        page = box(True)
        Sheet(self, page, design.READ)
        self.count = label("", "small", raw=True)
        add(page, CombinedHeader(self, end=[self.count]))
        self.pages = add(page, Gtk.Stack(), True)
        for name, make in (("before", self.before_page), ("meanwhile", self.meanwhile_page), ("review", self.review_page)):
            self.pages.add_named(make(), name)
        self.status = Notice(page, "", limit=70)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY)
        self.connect("drag-data-received", lambda _w, _c, _x, _y, data, *_: [self.open(GLib.filename_from_uri(uri)[0]) for uri in data.get_uris()[:1]])
        self.connect("key-press-event", self.key)
        self.connect("destroy", lambda *_: self.closed.set())
        follow(self.show_change, self)
        self.show_all()
        GLib.timeout_add_seconds(LOOK, self.look)
        self.job = bookjob.Job.latest()
        self.show_state()
        bookjob.seen(True)

    # ------------------------------------------------------------------ the three pages
    def centred(self):
        outer = box(True, cls="reading")
        inner = add(outer, box(True, space=design.VSPACE), True)
        inner.set_halign(Gtk.Align.CENTER)
        inner.set_valign(Gtk.Align.CENTER)
        inner.set_size_request(480, -1)
        for side in ("start", "end", "top", "bottom"):
            getattr(inner, f"set_margin_{side}")(design.CONTENT)
        return outer, inner

    def words(self, parent, cls=None):
        """Centred lines that wrap."""
        text = add(parent, label("", cls, raw=True))
        text.set_line_wrap(True)
        text.set_justify(Gtk.Justification.CENTER)
        text.set_xalign(.5)
        text.set_max_width_chars(LINE)
        return text

    def buttons(self, parent, *made):
        row = add(parent, box(space=8))
        row.set_halign(Gtk.Align.CENTER)
        row.set_margin_top(design.VSPACE)
        return [add(row, each) for each in made]

    def before_page(self):
        outer, inner = self.centred()
        self.name = self.words(inner, "ai-question")
        self.about = self.words(inner, "ai-subline")
        self.which = add(inner, mark(Gtk.Button(focus_on_click=False, halign=Gtk.Align.CENTER), "flat"))
        self.which.connect("clicked", lambda *_: self.choose_chapter())
        self.how = self.words(inner)
        self.fetching = add(inner, Gtk.ProgressBar(halign=Gtk.Align.CENTER))
        self.fetching.set_size_request(design.SIDEBAR, -1)
        self.begin_button, self.other = self.buttons(inner, mark(button("Börja", self.begin), "suggested-action"),
                                                     button("Välj dokument …", self.choose))
        for hidden in (self.which, self.fetching, self.begin_button):
            hidden.set_no_show_all(True)
        return outer

    def meanwhile_page(self):
        outer, inner = self.centred()
        self.now = self.words(inner, "ai-question")
        self.bar = add(inner, Gtk.ProgressBar())
        self.left = self.words(inner, "ai-subline")
        self.note = self.words(inner)
        self.go, self.rest, self.stop = self.buttons(inner, mark(button("Gå igenom förslagen", self.review), "suggested-action"),
                                                     button("Pausa", self.pause), button("Avbryt", self.leave))
        for hidden in (self.go, self.rest, self.stop, self.bar, self.note):
            hidden.set_no_show_all(True)
        return outer

    def review_page(self):
        outer = box(True, cls="reading")
        column = box(True, space=design.VSPACE)
        column.set_halign(Gtk.Align.CENTER)
        column.set_valign(Gtk.Align.CENTER)
        for side in ("start", "end", "top", "bottom"):
            getattr(column, f"set_margin_{side}")(design.CONTENT)
        self.where = add(column, label("", "small", raw=True))
        self.sentence = add(column, label("", "sentence", raw=True))
        self.sentence.set_line_wrap(True)
        self.sentence.set_xalign(0)
        self.sentence.set_width_chars(LINE // 2)  # A short reply stands where a long paragraph does.
        self.sentence.set_max_width_chars(LINE)
        self.own = add(column, Gtk.Entry(halign=Gtk.Align.START))  # The place was right, but not the word.
        self.own.set_no_show_all(True)
        self.own.connect("activate", lambda entry: self.say(entry.get_text()))
        add(outer, scroll(column), True)
        row = add(outer, box(space=8))
        row.set_halign(Gtk.Align.CENTER)
        row.set_margin_bottom(design.CONTENT)
        self.yes = add(row, mark(button("Ta med", lambda: self.say(True)), "suggested-action"))
        self.no = add(row, button("Hoppa över", lambda: self.say(False)))
        self.write = add(row, button("Skriv själv", self.write_own))
        self.all = add(row, button("", lambda: self.say(True, True), raw=True))
        self.back = add(row, button("Förra", lambda: self.step(-1)))
        self.all.set_no_show_all(True)
        self.back.set_no_show_all(True)
        for each, tip in ((self.yes, "Enter"), (self.no, "Delete"), (self.write, "F2"), (self.all, "Shift + Enter"), (self.back, "Vänsterpil")):
            each.set_tooltip_text(T(tip))
        return outer

    # ------------------------------------------------------------------ before it begins
    def open(self, path):
        """A document from Utforskaren, the chooser or dropped here. One that is being read is shown instead."""
        path = str(Path(path).resolve())
        if self.job and (self.job.book == path or bookjob.alive()):
            if self.job.book != path:
                self.status.set_text(T("{name} läses. En bok i taget.", name=self.job.title))
            return
        self.saved = None

        def read():
            book = manuscript.Manuscript(path)
            return book, bookjob.language("\n".join(book.paragraphs)), book.chapters()

        def done(found):
            if self.closed.is_set():
                return
            self.book, self.language, self.chapters = found
            self.job, self.chapter = None, ""
            self.status.set_text("")
            self.show_state()
            run_async(lambda: (ai.start(self.client), self.client.has(self.model()))[1], self.model_here, lambda err: self.status.set_text(str(err)))
        self.status.set_text(T("Läser {name} …", name=Path(path).name))
        run_async(read, done, lambda err: self.status.set_text(str(err)))

    def choose(self):
        picker = Gtk.FileChooserNative.new(T("Välj dokument"), self, Gtk.FileChooserAction.OPEN, None, None)
        documents = Gtk.FileFilter()
        documents.set_name(T("Dokument"))
        for suffix in manuscript.SUFFIXES:
            documents.add_pattern("*" + suffix)
            documents.add_pattern("*" + suffix.upper())
        picker.add_filter(documents)
        if picker.run() == Gtk.ResponseType.ACCEPT:
            self.open(picker.get_filename())

    def model(self):
        return proof.model(self.hardware.ram_gb)

    def model_here(self, has):
        self.has = has
        if not self.closed.is_set() and not self.job:
            self.show_before()

    def letters(self):
        first, last = bookjob.part_of(self.book, self.chapter)
        return sum(len(text) for text in self.book.paragraphs[first:last] if proof.worth(text))

    def show_before(self):
        self.pages.set_visible_child_name("before")
        self.count.set_text("")
        for each in (self.which, self.begin_button):
            each.set_visible(bool(self.book))
        if not self.book:
            self.name.set_text(T("Låt datorn rätta boken medan du sover"))
            self.about.set_text(T("Stavfel, särskrivningar, upprepade ord och grammatik.\nInte stilen, replikerna eller innehållet."))
            self.how.set_text(T("Dokumentet ändras aldrig. Det du säger ja till hamnar i en kopia bredvid."))
            mark(self.other, "suggested-action")
            self.other.grab_focus()
            return
        mark(self.other, "suggested-action", False)
        first, last = bookjob.part_of(self.book, self.chapter)
        name = self.model()
        self.name.set_text(self.book.path.stem)
        self.about.set_text(T("{n} ord", n=number(self.book.words(first, last))) + " · " +
                            T("ungefär {time} på den här datorn", time=create.said(bookjob.seconds(self.letters(), name))))
        self.which.set_label((self.chapter or T("Hela boken")) + "  ▾")
        self.which.set_visible(len(self.chapters) > 1)
        self.how.set_text(T("Du kan stänga fönstret och stänga av datorn. Den fortsätter där den var.") + (
            "" if name == proof.MODELS[0][0] else "\n" + T("Datorns minne räcker till den mindre modellen. Den hittar ungefär hälften av felen.")))
        size = ai.SIZES.get(name)
        self.begin_button.set_label(T("Börja") if self.has is not False else
                                    T("Hämta {name}", name=T(models.title(name))) + (f" · {ai.size_text(size)}" if size else ""))
        self.begin_button.set_sensitive(self.has is not None)
        self.begin_button.grab_focus()

    def choose_chapter(self):
        def pick(title):
            self.chapter = title
            self.show_before()
        whole = (T("Hela boken"), lambda: pick(""))
        rows = [(title, lambda title=title: pick(title)) for title, _first, _last in self.chapters]
        menu(self, [whole, None, *rows], at=self.which)

    def begin(self):
        if self.has is False:
            return self.fetch()
        try:
            self.job = bookjob.Job.new(self.book.path, self.chapter, self.model(), self.language)
        except manuscript.Trouble as err:
            return self.status.set_text(str(err))
        bookjob.start()
        self.status.set_text("")
        self.book = None
        self.show_state()

    def fetch(self):
        name = self.model()
        self.begin_button.set_sensitive(False)
        self.fetching.show()

        def over(_done=None, err=None):
            if self.closed.is_set():
                return
            self.fetching.hide()
            self.status.set_text(str(err) if err else T("{name} är hämtad", name=T(models.title(name))))
            self.model_here(not err)
        run_async(lambda: self.client.pull(name, lambda done, total, _s: GLib.idle_add(self.fetching.set_fraction, done / total if total else 0),
                                           self.closed.is_set), over, lambda err: over(err=err))

    # ------------------------------------------------------------------ meanwhile
    def look(self):
        """How far the work has come, from what it saves. Nothing is read while the window is not seen."""
        if self.closed.is_set():
            return False
        if self.job and self.is_active():
            self.job = bookjob.Job.latest() or self.job
            bookjob.seen(self.job.over)
            if self.pages.get_visible_child_name() == "meanwhile":
                self.show_meanwhile()
            elif self.pages.get_visible_child_name() == "review":
                self.show_count()
        return True

    def show_state(self):
        if self.job:
            self.show_meanwhile()
        else:
            self.show_before()

    def show_meanwhile(self):
        job, paused = self.job, bookjob.paused()
        self.pages.set_visible_child_name("meanwhile")
        self.count.set_text(job.title)
        found, answers = job.count(), bookjob.Answers(job)
        waiting, working = len(answers.waiting()), not (job.over or job.trouble or paused)
        yes = answers.taken()
        suggestions = T("Inga förslag") if not found else T("Ett förslag") if found == 1 else T("{n} förslag", n=number(found))
        self.bar.set_visible(not job.over)
        self.bar.set_fraction(job.part)
        if self.saved:
            self.now.set_text(T("Kopian är sparad"))
            self.left.set_text(self.saved.name)
            self.note.set_text(self.lost_words)
        elif job.over and not waiting:
            self.now.set_text(T("Boken är genomgången"))
            self.left.set_text(suggestions + " · " + T("{n} tas med", n=number(yes)) if found else T("Inga fel hittades."))
            self.note.set_text("")
        else:
            self.now.set_text(T("Boken är läst") if job.over else T("Pausad") if paused else T("Läsningen stannade") if job.trouble else
                              T("Läser {chapter}", chapter=job.now) if job.now else T("Börjar läsa …"))
            self.left.set_text(suggestions + ("" if job.over or job.left is None or not working else
                                              " · " + T("ungefär {time} kvar", time=create.said(job.left))))
            self.note.set_text(job.trouble if job.trouble and not paused else "" if job.over else
                               T("Du kan stänga fönstret och stänga av datorn. Den fortsätter där den var."))
        self.note.set_visible(bool(self.note.get_text()))
        self.go.set_visible(bool(found) or bool(self.saved))
        self.go.set_label(T("Öppna") if self.saved else T("Gå igenom förslagen") if waiting else T("Spara kopian") if yes else T("Ändra svaren"))
        self.rest.set_visible(not job.over)
        self.rest.set_label(T("Pausa") if working else T("Fortsätt"))
        self.stop.set_visible(True)
        self.stop.set_label(T("Ny bok") if job.over else T("Avbryt"))

    def pause(self):
        if bookjob.paused() or self.job.trouble or not bookjob.alive():
            self.job.data["trouble"] = ""
            bookjob.start()
        else:
            bookjob.pause()
        self.show_meanwhile()

    def leave(self):
        """Ny bok, or Avbryt: asked about once, when there is something to lose."""
        def gone():
            bookjob.pause()

            def later():
                if bookjob.alive():
                    return True
                bookjob.forget()
                self.job, self.book, self.saved = None, None, None
                self.show_state()
                return False
            if later():
                GLib.timeout_add(200, later)
        if self.saved or not self.job.count() or confirm(self, T("Glöm förslagen?"), T("Förslagen till {name} tas bort. Boken själv rörs inte.",
                                                                                       name=self.job.title), "Glöm förslagen"):
            gone()

    # ------------------------------------------------------------------ one suggestion at a time
    def review(self):
        if self.saved:
            launch(self, "xdg-open", str(self.saved))
            return
        self.answers = bookjob.Answers(self.job)
        waiting = self.answers.waiting()
        if not waiting and self.answers.taken():
            return self.save()
        names = [name for name, _part, _change in self.answers.all()]
        self.at = names.index(waiting[0]) if waiting else 0
        self.pages.set_visible_child_name("review")
        self.show_change()
        self.yes.grab_focus()

    def show_count(self):
        """More may have been found meanwhile."""
        self.answers.job = self.job
        self.count.set_text(T("{n} av {total}", n=number(self.at + 1), total=number(self.job.count())))

    def alike(self):
        """The suggestions still without an answer that say the same thing as this one."""
        every = self.answers.all()
        _name, _part, now = every[self.at]
        return [name for name, _part, change in every if (change.old, change.new) == (now.old, now.new) and name not in self.answers.said]

    def show_change(self):
        if not self.answers or self.pages.get_visible_child_name() != "review":
            return
        self.own.hide()
        name, part, change = self.answers.all()[self.at]
        colours, text, said = palette.colors(P["dark"]), part["text"], self.answers.said.get(name)
        before, after = text[:change.start], text[change.end:]
        if len(before) > 420:
            before = "… " + before[-400:].partition(" ")[2]
        if len(after) > 420:
            after = after[:400].rpartition(" ")[0] + " …"

        def safe(words):
            return GLib.markup_escape_text(words)
        old = f'<span foreground="{colours["muted"]}" strikethrough="true">{safe(change.old)}</span>' if change.old.strip() else ""
        if isinstance(said, str):
            change = proof.Change(change.start, change.end, change.old, said)
        new = f'<span foreground="{colours["accent"]}" weight="bold">{safe(change.new)}</span>' if change.new.strip() else ""
        self.sentence.set_markup(safe(before) + old + (" " if old and new else "") + new + safe(after))
        self.sentence.get_accessible().set_name(T("{old} blir {new}", old=change.old.strip() or T("ingenting"), new=change.new.strip() or T("ingenting")))
        answer = "" if said is None else T("hoppas över") if said is False else T("tas med")
        self.where.set_text(" · ".join(filter(None, (part["chapter"], answer))))
        many = len(self.alike())
        self.all.set_visible(many > 1 and said is None)
        self.all.set_label(T("Ta med alla {n} likadana", n=many))
        self.back.set_visible(self.at > 0)
        self.show_count()

    def say(self, yes, every=False):
        name = self.answers.all()[self.at][0]
        for each in self.alike() if every else [name]:
            self.answers.say(each, yes)
        self.step(1)

    def write_own(self):
        """A field with the suggested words, to change them in. Enter takes them, Esc leaves the suggestion as it was."""
        name, _part, change = self.answers.all()[self.at]
        said = self.answers.said.get(name)
        self.own.set_text(said if isinstance(said, str) else change.new)
        self.own.get_accessible().set_name(T("Skriv själv"))
        self.own.show()
        self.own.grab_focus()

    def step(self, way):
        """To the next one without an answer, or back to the one before. After the last, to the page that saves."""
        names = [name for name, _part, _change in self.answers.all()]
        if way < 0:
            self.at = max(0, self.at - 1)
        else:
            following = [n for n in range(self.at + 1, len(names)) if names[n] not in self.answers.said] or \
                        [n for n in range(len(names)) if names[n] not in self.answers.said]
            if not following:
                self.show_meanwhile()
                self.go.grab_focus()
                return
            self.at = following[0]
        self.show_change()

    def save(self):
        job = self.job

        def done(found):
            self.saved, lost = found
            self.lost_words = "" if not lost else T("{n} förslag togs inte med: de styckena har du ändrat sedan boken lästes.", n=number(lost))
            if not self.closed.is_set():
                self.show_meanwhile()
                self.go.grab_focus()
        run_async(lambda: bookjob.save(job), done, lambda err: self.status.set_text(str(err)))

    # ------------------------------------------------------------------ keys
    def key(self, _win, event):
        """Enter and Delete answer, F2 is for words of one's own, the left arrow goes back, Escape leaves for now."""
        held = event.state & Gtk.accelerator_get_default_mod_mask()
        if self.pages.get_visible_child_name() != "review":
            return False
        if self.own.get_visible():  # The field has the keys.
            if event.keyval != Gdk.KEY_Escape:
                return False
            self.own.hide()
            self.yes.grab_focus()
            return True
        enter = event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
        if enter and held == Gdk.ModifierType.SHIFT_MASK:
            self.say(True, True)
        elif held:
            return False
        elif enter:
            self.say(True)
        elif event.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete, Gdk.KEY_BackSpace):
            self.say(False)
        elif event.keyval == Gdk.KEY_F2:
            self.write_own()
        elif event.keyval in (Gdk.KEY_Left, Gdk.KEY_Up):
            self.step(-1)
        elif event.keyval in (Gdk.KEY_Right, Gdk.KEY_Down):
            self.at = min(self.at + 1, len(self.answers.all()) - 1)
            self.show_change()
        elif event.keyval == Gdk.KEY_Escape:
            self.show_meanwhile()
        else:
            return False
        return True


def show(app, path=None):
    """The window there is, or a new one, with the document if one is given."""
    win = next((win for win in app.get_windows() if isinstance(win, Window)), None) or Window(app)
    if path:
        win.open(path)
    win.present()
    return win


def tell():
    """The work is done and nobody may be there: a word that stays until it is clicked, and then the suggestions."""
    import notice
    from widgets import use_style
    job = bookjob.Job.latest()
    if not job:
        return
    use_style()
    word, found = notice.Notice(), job.count()

    def opened():
        subprocess.run(["klart", "ai", "bok"], check=False)
        Gtk.main_quit()
    word.show(T("{name} är läst", name=job.title), T("{n} förslag väntar. Klicka för att gå igenom dem.", n=number(found)) if found else
              T("Inga fel hittades."), 0, opened)
    GLib.timeout_add_seconds(LOOK, lambda: Gtk.main_quit() if bookjob.seen() else True)
    if word.window:
        Gtk.main()


if __name__ == "__main__":
    GLib.set_prgname("se.klart.Bok")
    tell()
