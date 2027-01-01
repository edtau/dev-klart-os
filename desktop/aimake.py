"""The AI window's own way with pictures and music: describe it, and it is made on this computer (create.py).

In Bild a description becomes a picture, and a picture that is attached is looked at as before. In Musik a
description becomes a tune. It takes minutes without a graphics card, so the time is said before it begins
and while it goes on, and the window can be closed meanwhile: what was asked for is still made, and said.
"""
from pathlib import Path
import threading
import time

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, launch
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
import ai
import create
import models

VIEW = 340  # The longer side of a picture in the conversation: whole in a new window, with its question.
HINTS = {"bild": "Beskriv bilden du vill ha", "musik": "Beskriv musiken. Text att sjunga skrivs efter en tom rad"}
WORK = threading.Lock()  # One at a time on the whole computer: two would each take twice as long.


def thread(work, done, failed):
    """Not the desktop's own four threads (run_async): this one is busy for minutes."""
    def run():
        try:
            result = work()
        except Exception as why:  # noqa: BLE001 - said in the window.
            GLib.idle_add(lambda err=why: failed(err) and False)
        else:
            GLib.idle_add(lambda: done(result) and False)
    threading.Thread(target=run, daemon=True).start()


def picture(path, side, scale=1):
    """A picture no larger than side, sharp on a screen that enlarges, or None."""
    try:
        loaded = GdkPixbuf.Pixbuf.new_from_file(str(path))
    except GLib.Error:
        return None
    part = side * scale / max(loaded.get_width(), loaded.get_height())
    size = (max(1, round(loaded.get_width() * part)), max(1, round(loaded.get_height() * part)))
    return Gdk.cairo_surface_create_from_pixbuf(loaded.scale_simple(*size, GdkPixbuf.InterpType.BILINEAR), scale, None)


class Maker:
    def __init__(self, win):
        self.win, self.stop = win, threading.Event()
        self.busy, self.until, self.timer = None, 0, 0  # The kind being made, when it ought to be done.
        self.now = None  # The picture in the conversation while it grows.
        self.fetching = False

    def kind(self):
        """What the mode in front makes, or None: then a model answers, as it does about an attached picture."""
        win = self.win
        if win.mode == "musik":
            return create.MUSIC
        if win.mode == "bild" and not win.picture and not win.last_asked().get("images"):
            return create.PICTURE
        return None

    # ------------------------------------------------------------ before the first one
    def guide(self, kind):
        """(what the mode does, about what it needs, the button's words or "") for the first page."""
        has, pace = create.here(kind), create.pace_text(kind, self.win.hardware.avx2)
        if has:
            return pace, ""
        return (T("{name} behövs: {size}, som hämtas en gång och sedan körs utan internet.", name=kind.name,
                  size=ai.size_text(kind.size)) + " " + pace + self.little(kind),
                T("Hämta {name}", name=kind.name) + f" · {ai.size_text(kind.size)}")

    def little(self, kind):
        """A computer with less memory than it wants is told so, before anything is fetched."""
        return "" if self.win.hardware.ram_gb >= kind.ram - .8 else \
            " " + T("Datorn har mindre minne än de {n} GB som behövs.", n=kind.ram)

    def fetch(self):
        """Fetched in the window, as the other models are: what has come is kept if it is closed."""
        win, kind = self.win, self.kind()
        if kind is None or self.fetching:
            return
        self.fetching = True
        for button in (win.fetch, win.guide_fetch):
            button.set_sensitive(False)
        win.guide_progress.show()

        def progress(done, total):
            GLib.idle_add(self.fetched_so_far, done / total)

        def over(_result=None, err=None):
            self.fetching = False
            if win.closed.is_set():
                return
            for button in (win.fetch, win.guide_fetch):
                button.set_sensitive(True)
            win.guide_progress.hide()
            win.status.set_text(str(err) if err else T("{name} är hämtad", name=kind.name))
            if self.kind() is kind:
                win.update_guide()
        thread(lambda: create.fetch(kind, progress, win.closed.is_set), over, lambda err: over(err=err))

    def fetched_so_far(self, part):
        if self.fetching and not self.win.closed.is_set():
            self.win.guide_progress.set_fraction(part)
            self.win.status.set_text(T("Hämtar … {n} %", n=int(part * 100)))
        return False

    # ------------------------------------------------------------ the work
    def send(self, kind, text):
        """What was asked for goes into the conversation at once, and the work begins."""
        win, mode = self.win, self.win.mode
        if not create.here(kind):
            win.status.set_text(T("Hämta {name} först.", name=kind.name))
            return
        if not WORK.acquire(blocking=False):
            win.status.set_text(T("Något annat görs redan. Vänta tills det är klart."))
            return
        asked = create.ask(kind, text, win.hardware.avx2)
        plain = asked.about
        turn = {"role": "user", "content": text, "question": text, "made": True}
        win.begin(turn)
        self.busy, self.now = kind, None
        self.stop.clear()
        self.expect(asked.seconds)
        self.timer = GLib.timeout_add_seconds(5, self.tick)
        app = win.get_application()
        app.hold()  # AI on its own ends with its last window, and the work with it.
        writer = win.model("skriva") if win.ready else None

        def words(messages):
            return ai.Ollama().chat(writer, messages, cancelled=self.stop.is_set, gpu=P["ai_gpu"] != "off", limit=200,
                                    temperature=0)

        def work():
            try:
                if writer and models.translates(writer) and ai.Ollama().has(writer):
                    asked.about = create.english(asked.about, words, kind)
                ai.Ollama().rest()  # Its memory is needed now.
            except ai.Unavailable:
                pass  # The words go as they are.
            return create.make(asked, lambda part, left: GLib.idle_add(self.expect, left), self.stop.is_set,
                               self.grown if kind is create.PICTURE else lambda _path: None, P["ai_gpu"] != "off")

        def over(path=None, err=None):
            WORK.release()
            app.release()
            self.busy = None
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            made = path and {"role": "assistant", "content": "", "made": True, "file": str(path), "kind": kind.key,
                             "about": asked.about if asked.about != plain else ""}
            if win.closed.is_set():
                self.tell(kind, path, err)
                return
            win.finish_made(mode, made or None)
            win.status.set_text(str(err) if err else "")
        thread(work, lambda path: over(path), lambda err: over(err=err))

    def expect(self, seconds):
        """When it ought to be done, from now."""
        if seconds is not None:
            self.until = time.monotonic() + seconds
        self.tick()
        return False

    def tick(self):
        """The line at the bottom: what is made, and about how long is left."""
        win = self.win
        if self.busy and not win.closed.is_set():
            left = max(5, self.until - time.monotonic())
            win.status.set_text(T("Bilden görs … ungefär {time} kvar" if self.busy is create.PICTURE else
                                  "Musiken görs … ungefär {time} kvar", time=create.said(left)))
        return bool(self.busy)

    def grown(self, path):
        """The picture as it stands after a step, still soft. Read here in the worker: the next step writes over it."""
        side = round(VIEW * self.win.get_scale_factor())
        try:
            loaded = GdkPixbuf.Pixbuf.new_from_file(str(path))
        except GLib.Error:
            return  # Half written.
        part = side / max(loaded.get_width(), loaded.get_height())
        size = (round(loaded.get_width() * part), round(loaded.get_height() * part))
        GLib.idle_add(self.show_grown, loaded.scale_simple(*size, GdkPixbuf.InterpType.BILINEAR))

    def show_grown(self, loaded):
        win = self.win
        if self.busy is create.PICTURE and not win.closed.is_set() and win.mode == "bild":
            surface = Gdk.cairo_surface_create_from_pixbuf(loaded, win.get_scale_factor(), None)
            if self.now is None or self.now.get_parent() is None:
                self.now = self.put(Gtk.Image())
            self.now.set_from_surface(surface)
            if win.following:
                GLib.idle_add(win.scroll_down)
        return False

    def tell(self, kind, path, err):
        """The window is closed: a word over whatever is on the screen, as KLART's others."""
        if not path and not err:
            return
        try:
            import notice
        except (ImportError, ValueError):
            return
        word = notice.Notice()
        word.show(T("Bilden är klar" if kind is create.PICTURE else "Musiken är klar") if path else kind.name,
                  T("{name} ligger i {folder}.", name=Path(path).name, folder=Path(path).parent.name) if path else str(err), 12)

    # ------------------------------------------------------------ what was made
    def put(self, widget):
        """A widget last in the conversation."""
        view = self.win.view
        anchor = view.get_buffer().create_child_anchor(view.get_buffer().get_end_iter())
        view.add_child_at_anchor(widget, anchor)
        widget.show_all()
        return widget

    def show(self, turn):
        """A turn with what was made: the picture itself, or the tune's name, and how the words were understood."""
        path, text = Path(turn["file"]), self.win.text
        surface = picture(path, VIEW, self.win.get_scale_factor()) if turn["kind"] == "rita" and path.exists() else None
        if surface is not None:
            image = Gtk.Image.new_from_surface(surface)
            image.get_accessible().set_name(path.stem)
            holder = Gtk.EventBox()
            holder.add(image)
            holder.connect("button-release-event", lambda *_: self.open(turn) or True)
            self.put(holder)
            text.insert(text.get_end_iter(), "\n")
        text.insert_with_tags_by_name(text.get_end_iter(), path.stem + "\n", "made")
        where = T("{folder} i {shelf}", folder=path.parent.name, shelf=path.parent.parent.name) if path.exists() else \
            T("Filen är flyttad eller borttagen.")
        lines = [where] + ([T("Tolkat som: {words}", words=turn["about"])] if turn.get("about") else [])
        text.insert_with_tags_by_name(text.get_end_iter(), "\n".join(lines) + "\n", "note")

    def open(self, turn=None):
        turn = turn or self.latest()
        if turn and Path(turn["file"]).exists():
            launch(self.win, *(("mpv", "--player-operation-mode=pseudo-gui", turn["file"]) if turn["kind"] == "musik" else
                               ("xdg-open", turn["file"])))

    def folder(self):
        turn = self.latest()
        if turn:
            launch(self.win, "klart", "files", str(Path(turn["file"]).parent))

    def background(self):
        turn, app = self.latest(), self.win.get_application()
        if turn and hasattr(app, "use_wallpaper"):
            app.use_wallpaper(Path(turn["file"]), self.win)

    def latest(self):
        """What was made last in this conversation, while nothing newer has been said."""
        turns = self.win.turns[self.win.mode]
        return turns[-1] if turns and turns[-1].get("file") and not self.win.busy else None
