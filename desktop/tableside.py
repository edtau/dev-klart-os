"""Samma bord, the desktop's side: pages that are open in Anteckningar while another computer at home writes in
them, where the cursor is, and the rows in Inställningar → Nätverk. link.py talks, and only once two computers know
each other.
"""
import sys
import threading
import time

# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, add, box, button, label, mark, message, run_async
from gi.repository import Gio, GLib, Gtk
import design
import link
import notes
import palette
import table
import xdg

KNOWN = xdg.config() / "klart/bord.json"
IDLE = 8  # Seconds without a key: then the cursor may follow the one on the other computer.


def on_main(work):
    """Runs work in GTK's thread and waits for what it gives: windows are touched nowhere else."""
    if threading.current_thread() is threading.main_thread():
        return work()
    out, ready = {}, threading.Event()

    def run():
        try:
            out["found"] = work()
        except Exception as err:
            out["error"] = err
        ready.set()
        return False
    GLib.idle_add(run)
    if not ready.wait(15):
        raise OSError("the desktop is busy")
    if "error" in out:
        raise out["error"]
    return out.get("found")


class Pages(table.Folder):
    """The pages on this computer, also those that are open and being written in."""

    def __init__(self, app, base, name):
        super().__init__(base, name)
        self.app = app

    def windows(self):
        import notesapp
        return [window for window in Gtk.Window.list_toplevels() if isinstance(window, notesapp.Window) and window.page]

    def listing(self):
        on_main(lambda: [window.flush() for window in self.windows()])
        return super().listing()

    def take(self, name, data, was, layer=None):
        path = self.path(name)

        def take():
            window = next((window for window in self.windows() if window.page == path), None)
            if window is None:
                return False
            if window.dirty or table.digest(window.contents().encode()) != was:
                raise table.Changed(name)
            window.take_in(data.decode("utf-8", "replace"), layer)
            return True
        if not (path.suffix.lower() in table.TEXT and was and on_main(take)):
            super().take(name, data, was, layer)
            on_main(self.changed)

    def remove(self, name, was):
        path = self.path(name)

        def leave():
            for window in self.windows():
                if window.page == path:
                    if window.dirty:
                        raise table.Changed(name)
                    window.leave_page()
        on_main(leave)
        super().remove(name, was)
        on_main(self.changed)

    def move(self, name, to, was):
        old, new = self.path(name), self.path(to)
        super().move(name, to, was)

        def follow():
            for window in self.windows():
                if window.page == old:
                    window.follow(new)
            self.changed()
        on_main(follow)

    def changed(self):
        for window in self.windows():
            window.refresh_lists()


class Side:
    """The table in the running desktop: app.table. Nothing is started while there is no other computer and no phone."""

    def __init__(self, app, base=None):
        self.app, self.phone, self.met, self.listeners = app, None, {}, []
        self.base = (base or notes.root(HOME))
        self.talk = link.Table(Pages(app, self.base, link.own_name()), link.Known(KNOWN), xdg.state() / "klart/bord", self.told, self.place)
        self.network = Gio.NetworkMonitor.get_default()
        self.network.connect("network-changed", lambda *_: GLib.timeout_add_seconds(2, lambda: self.talk.news(0) and False))
        if self.talk.known.pairs:
            self.start()

    def start(self):
        try:
            self.base.mkdir(exist_ok=True)
            self.talk.start()
        except OSError as err:
            print("KLART: Samma bord could not start:", err, file=sys.stderr, flush=True)

    def stop(self):
        self.talk.stop()
        self.show_on_phone(False)

    def told(self, what, **more):  # From one of its threads.
        def tell():
            if what == "met":
                self.met[more.get("who")] = time.monotonic()
            for listener in list(self.listeners):
                listener(what, more)
            return False
        if what == "trouble":
            return
        GLib.idle_add(tell)

    # ------------------------------------------------------------ where one is
    def window(self):
        import notesapp
        found = [window for window in Gtk.Window.list_toplevels() if isinstance(window, notesapp.Window) and window.page]
        return max(found, key=lambda window: window.used, default=None)

    def news(self):
        """Something was written, or another page was opened."""
        self.talk.news()
        self.tell_phone()

    def place(self, theirs):
        """Called from its threads: takes where the other one is, and says where this one is."""
        def both():
            import notesapp
            window = self.window()
            mine = None
            if window:
                mine = {"open": window.page.relative_to(window.base).as_posix(), "at": window.cursor(), "ago": round(time.monotonic() - window.used, 1)}
            if theirs and table.allowed(theirs.get("open")) and isinstance(theirs.get("at"), int) and isinstance(theirs.get("ago"), (int, float)):
                if mine is None or theirs["ago"] < mine["ago"]:
                    notesapp.left_at(theirs["open"], max(0, theirs["at"]))  # Where Anteckningar opens next.
                    if window and mine["open"] == theirs["open"] and mine["ago"] > IDLE:
                        window.go_to(theirs["at"])
            return mine
        try:
            return on_main(both)
        except OSError:
            return None

    # ------------------------------------------------------------ the phone
    def show_on_phone(self, on):
        if on and self.phone is None:
            import phone
            found = palette.colors(P["dark"])
            self.phone = phone.Phone({"paper": found["paper"], "ink": found["ink"], "accent": found["accent"]}, P["language"])
            self.phone.start()
            self.tell_phone()
        elif not on and self.phone:
            self.phone.stop()
            self.phone = None

    def tell_phone(self):
        if not self.phone:
            return
        window = self.window()
        if window:
            self.phone.show(window.page, notes.title(window.page), window.contents(), window.cursor())
        else:
            import notesapp
            page = notesapp.last(self.base)
            words = notes.load(page) if page else T("Öppna en sida i Anteckningar på datorn.")
            self.phone.show(page, notes.title(page) if page else T("Anteckningar"), words, -1)


# ------------------------------------------------------------------ Inställningar → Nätverk
def side(app):
    """app.table, made when it is first asked for."""
    if app.table is None:
        app.table = Side(app)
    return app.table


def fill(page):
    """The rows. They are read again when a computer comes or goes."""
    page.section("Samma bord")
    holder = add(page.content, box(True))
    if not link.possible():
        page.note("Det här finns inte på den här datorn än. Uppdatera KLART.")
        return
    here = side(page.win.app)

    seen = {}  # {number: the quiet words at its row}

    def heard(what, more):
        if what == "pairs":
            rows()
        elif what == "met" and more.get("who") in seen:
            seen[more["who"]].set_text(ago(here.met.get(more["who"])))

    def gone(*_):
        if heard in here.listeners:
            here.listeners.remove(heard)
        here.talk.hide_code()
    here.listeners.append(heard)
    holder.connect("destroy", gone)

    def rows():
        seen.clear()
        for child in holder.get_children():
            child.destroy()
        for pair in here.talk.known.pairs:
            row = add(holder, box(space=10, cls="setting"))
            add(row, label(pair["name"], raw=True), True)
            seen[pair["id"]] = add(row, label(ago(here.met.get(pair["id"])), "small", raw=True))
            forget = add(row, mark(button("Sluta dela", lambda number=pair["id"]: forgotten(number)), "reset"))
            forget.get_accessible().set_name(T("Sluta dela") + " " + pair["name"])
        quiet(holder, T("Anteckningarna ligger på båda. Det som skrivs på den ena finns på den andra, och det som skrivs på båda möts.") if here.talk.known.pairs
              else T("Anteckningarna kan ligga på två datorer hemma samtidigt. De går direkt mellan dem, utan konto, och inget lämnar hemmet."))
        show = opens(holder, "Visa en kod för en annan dator", lambda: shown(show))
        line = add(holder, box(space=10, cls="setting"))
        add(line, label("Kod från den andra datorn"), True)
        entry = add(line, Gtk.Entry(width_chars=15, max_length=20, input_hints=Gtk.InputHints.UPPERCASE_CHARS | Gtk.InputHints.NO_SPELLCHECK))
        entry.get_accessible().set_name(T("Kod från den andra datorn"))
        entry.connect("activate", lambda _e: written(entry))
        phone_rows(holder, here)
        holder.show_all()

    def shown(row):
        words = here.talk.show_code()
        at = holder.get_children().index(row)
        row.destroy()
        made = [mark(label(words, raw=True), "code-shown"), label("Skriv koden på den andra datorn, i Inställningar → Nätverk. Den gäller i fem minuter och bara en gång.", "small")]
        for n, child in enumerate(made):
            child.set_xalign(0)
            child.set_line_wrap(True)
            child.set_selectable(False)
            holder.pack_start(child, False, False, 0)
            holder.reorder_child(child, at + n)
            child.show()

    def written(entry):
        code = entry.get_text()
        entry.set_sensitive(False)

        def done(name):
            page.win.app.news_of_table(T("{name} och den här datorn har nu samma bord.", name=name))
            rows()

        def failed(err):
            entry.set_sensitive(True)
            entry.grab_focus()
            message(page.win, str(err))
        run_async(lambda: here.talk.write_code(code), done, failed)

    def forgotten(number):
        here.talk.known.forget(number)
        here.talk.rest()
        rows()
    rows()


def quiet(holder, words):
    line = add(holder, label(words, "small", raw=True))
    line.set_line_wrap(True)
    line.set_xalign(0)
    line.set_max_width_chars(60)
    return line


def opens(holder, title, action):
    item = add(holder, mark(Gtk.Button(), "link-row"))
    inner = box(space=10)
    add(inner, label(title), True)
    add(inner, label("›", "chevron", raw=True))
    item.add(inner)
    item.get_accessible().set_name(T(title))
    item.connect("clicked", lambda *_: action())
    return item


def ago(when):
    if when is None:
        return T("inte här just nu")
    return T("möttes nyss") if time.monotonic() - when < 120 else T("möttes tidigare")


def phone_rows(holder, here):
    line = add(holder, box(space=10, cls="setting"))
    add(line, label("Visa på telefonen"), True)
    switch = add(line, Gtk.Switch(active=here.phone is not None, valign=Gtk.Align.CENTER))
    switch.get_accessible().set_name(T("Visa på telefonen"))
    under = add(holder, box(True, design.VSPACE))

    def fill_in():
        for child in under.get_children():
            child.destroy()
        address = here.phone.address() if here.phone else None
        if here.phone and address is None:
            quiet(under, T("Datorn är inte på något nät hemma."))
        elif here.phone:
            squares = add(under, Gtk.Image.new_from_surface(squares_of(address, under.get_scale_factor())))
            squares.set_halign(Gtk.Align.START)
            squares.get_accessible().set_name(address)
            quiet(under, T("Rikta telefonens kamera hit. Den visar sidan du har öppen i Anteckningar och följer med när du skriver. Den kan inte ändra något."))
            quiet(under, T("Texten går okrypterad i ditt eget nät. Använd det inte på ett nät du delar med andra."))
        else:
            quiet(under, T("Sidan du har öppen i Anteckningar, att läsa på telefonen."))
        under.show_all()

    def turned(_switch, on):
        here.show_on_phone(on)
        fill_in()
        return False
    switch.connect("state-set", turned)
    fill_in()


def squares_of(text, scale, size=5):
    """The QR code as a picture, always dark on white: cameras read no other."""
    import cairo
    import qr
    grid = qr.code(text)
    edge, step = 4, size * scale
    across = (len(grid) + 2 * edge) * step
    made = cairo.ImageSurface(cairo.FORMAT_RGB24, across, across)
    cr = cairo.Context(made)
    cr.set_source_rgb(1, 1, 1)
    cr.paint()
    cr.set_source_rgb(0, 0, 0)
    for r, row in enumerate(grid):
        for c, on in enumerate(row):
            if on:
                cr.rectangle((c + edge) * step, (r + edge) * step, step, step)
    cr.fill()
    made.set_device_scale(scale, scale)
    return made
