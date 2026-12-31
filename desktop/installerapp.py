"""Installera KLART OS: five questions, one clear warning, then a progress bar.

The window runs as the live user. klart-install does the work as root through sudo, with the
answers (and the password) on its standard input only.
"""
import json
from pathlib import Path
import subprocess
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, button, label, mark, message, use_style
from gi.repository import Gtk, Gio, GLib
import installer
import lang

GLib.set_prgname("se.klart.Installer")
BACKEND = ["sudo", "-n", "/usr/sbin/klart-install", "--yes", "--plan", "-"]
LSBLK = ["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,SIZE,MODEL,RM,RO,FSTYPE,LABEL,MOUNTPOINTS"]
PAGES = ("start", "disk", "konto", "region", "bekrafta", "installerar", "klart")


def wrapped(text, cls=None):
    item = label(text, cls)
    item.set_line_wrap(True)
    item.set_max_width_chars(60)
    item.set_xalign(0)
    return item


def live_device():
    run = lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    try:
        source = run(["findmnt", "-n", "-o", "SOURCE", "/run/live/medium"])
        parent = run(["lsblk", "-n", "-o", "PKNAME", source]) if source else ""
    except (OSError, subprocess.TimeoutExpired):
        return None
    return f"/dev/{parent}" if parent else (source or None)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Installera KLART OS"))
        self.set_default_size(720, 560)
        self.disk, self.disks, self.installing = None, [], False
        page = box(True)
        self.add(page)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        add(page, self.stack, True)
        for name in PAGES:
            inner = box(True, space=12)
            inner.set_border_width(32)
            setattr(self, "page_" + name, inner)
            self.stack.add_named(inner, name)
        bar = add(page, box(space=8, cls="bar"))
        self.step_label = add(bar, label("", "small"), True)
        self.back = add(bar, button("Tillbaka", self.go_back))
        self.next = add(bar, button("Nästa", self.go_next))
        self.build_start()
        self.build_disk()
        self.build_account()
        self.build_region()
        self.build_confirm()
        self.build_progress()
        self.build_done()
        self.connect("delete-event", self.closing)
        self.show_all()
        self.show_page("start")

    # ------------------------------------------------------------------ pages
    def build_start(self):
        p = self.page_start
        add(p, label("Installera KLART OS", "title"))
        add(p, wrapped("KLART OS installeras på en hel disk på den här datorn. Det tar ungefär tio minuter, "
                       "och du kan fortsätta använda livesystemet under tiden."))
        add(p, wrapped("Vill du behålla Windows eller dela upp disken själv? Starta om och välj "
                       "Avancerad installation (Install) i startmenyn i stället.", "small"))
        self.secure = add(p, wrapped("Secure Boot är på. KLART:s installation startar inte med det. Stäng av "
                                     "Secure Boot i datorns inställningar eller använd Avancerad installation.",
                                     "warning"))
        self.secure.set_no_show_all(True)

    def build_disk(self):
        p = self.page_disk
        add(p, label("Välj disk", "title"))
        add(p, wrapped("Allt som finns på disken du väljer raderas.", "small"))
        self.disk_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        add(p, self.disk_list)
        quick = installer.quick_encryption()
        self.encrypt = add(p, Gtk.CheckButton(label=T("Kryptera disken")))
        self.encrypt.set_active(quick)
        add(p, wrapped("Bara ditt lösenord öppnar disken, även om någon flyttar den till en annan dator. Du skriver "
                       "det varje gång datorn startar. Glömmer du det kan ingen få tillbaka filerna.", "small"))
        if not quick:
            add(p, wrapped("Den här datorns processor krypterar långsamt. Med kryptering blir disken märkbart "
                           "långsammare.", "small"))

    def fill_disks(self):
        for old in self.disk_list.get_children():
            old.destroy()
        try:
            listing = subprocess.run(LSBLK, capture_output=True, text=True, timeout=10).stdout
            self.disks = installer.disks(listing, live_device())
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.disks = []
        group, radios = None, {}
        for disk in self.disks:
            row = box(True, space=2)
            row.set_border_width(10)
            choice = Gtk.RadioButton.new_with_label_from_widget(group, disk.label)
            group = group or choice
            choice.set_sensitive(not disk.reason)
            choice.connect("toggled", lambda c, d=disk: c.get_active() and self.choose(d))
            radios[disk.path] = choice
            add(row, choice)
            detail = disk.reason or (T("Innehåller: {list}", list=", ".join(disk.contents)) if disk.contents else T("Tom"))
            add(row, wrapped(detail, "small")).set_margin_start(26)
            self.disk_list.add(row)
        if not self.disks:
            self.disk_list.add(wrapped("Ingen disk hittades.", "small"))
        self.disk = None
        if group is not None:
            self.none_choice = Gtk.RadioButton.new_from_widget(group)  # Nothing chosen until the user picks,
            self.none_choice.set_active(True)                          # unless there is only one disk.
        usable = [d for d in self.disks if not d.reason]
        if len(usable) == 1:
            radios[usable[0].path].set_active(True)
        self.disk_list.show_all()
        self.update()

    def choose(self, disk):
        self.disk = disk
        self.update()

    def build_account(self):
        p = self.page_konto
        add(p, label("Ditt konto", "title"))
        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        add(p, grid)
        self.fields = {}
        for row, (key, title, secret) in enumerate((("name", "Ditt namn", False), ("user", "Användarnamn", False),
                                                    ("password", "Lösenord", True), ("again", "Upprepa lösenordet", True),
                                                    ("host", "Datorns namn", False))):
            grid.attach(label(title), 0, row, 1, 1)
            entry = Gtk.Entry(visibility=not secret, hexpand=True, activates_default=False)
            entry.get_accessible().set_name(T(title))
            entry.connect("changed", self.typed, key)
            grid.attach(entry, 1, row, 1, 1)
            self.fields[key] = entry
        self.edited = set()
        self.account_note = add(p, wrapped("", "small"))

    def typed(self, entry, key):
        if key == "name" and "user" not in self.edited:
            self.fields["user"].handler_block_by_func(self.typed)
            self.fields["user"].set_text(installer.username_from(entry.get_text()))
            self.fields["user"].handler_unblock_by_func(self.typed)
        if key in ("name", "user") and "host" not in self.edited:
            self.fields["host"].handler_block_by_func(self.typed)
            self.fields["host"].set_text(installer.hostname_from(self.fields["user"].get_text()))
            self.fields["host"].handler_unblock_by_func(self.typed)
        if key in ("user", "host") and entry.has_focus():
            self.edited.add(key)
        self.update()

    def account_problem(self):
        f = {k: e.get_text() for k, e in self.fields.items()}
        if not f["name"].strip():
            return "Skriv ditt namn."
        return (installer.check_username(f["user"])
                or installer.check_password(f["password"], f["again"], self.encrypt.get_active())
                or installer.check_hostname(f["host"]))

    def build_region(self):
        p = self.page_region
        add(p, label("Språk och plats", "title"))
        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        add(p, grid)
        self.language, self.keyboard = Gtk.ComboBoxText(), Gtk.ComboBoxText()
        for code, title in installer.LANGUAGES:
            self.language.append(code, title)
        for code, title in installer.KEYBOARDS:
            self.keyboard.append(code, T(title))
        # The language KLART speaks now is the likely choice for the installed system too.
        self.language.set_active_id(lang.info()["#locale"])
        self.keyboard.set_active_id("se")
        self.zone = Gtk.ComboBoxText.new_with_entry()
        zones = installer.read_zones()
        self.zones = set(zones) | {"UTC"}
        for zone in zones:
            self.zone.append(zone, zone)
        self.zone.set_active_id("Europe/Stockholm")
        completion = Gtk.EntryCompletion(model=self.zone.get_model(), text_column=0, inline_completion=True)
        completion.set_match_func(lambda c, key, it: key.lower() in c.get_model()[it][0].lower())
        self.zone.get_child().set_completion(completion)
        self.zone.connect("changed", lambda *_: self.update())
        for row, (title, widget) in enumerate((("Språk", self.language), ("Tangentbord", self.keyboard),
                                               ("Tidszon", self.zone))):
            grid.attach(label(title), 0, row, 1, 1)
            widget.set_hexpand(True)
            grid.attach(widget, 1, row, 1, 1)
        self.keyboard.connect("changed", lambda *_: self.update())
        self.region_note = add(p, wrapped("", "small"))

    def build_confirm(self):
        p = self.page_bekrafta
        add(p, label("Bekräfta", "title"))
        self.summary = add(p, wrapped(""))
        self.warning = add(p, wrapped("", "warning"))
        self.understood = add(p, Gtk.CheckButton(label=T("Jag förstår att allt på disken raderas för alltid")))
        self.understood.connect("toggled", lambda *_: self.update())

    def build_progress(self):
        p = self.page_installerar
        add(p, label("Installerar KLART OS", "title"))
        self.progress_text = add(p, wrapped("Startar …"))
        self.progress = add(p, Gtk.ProgressBar(show_text=True))
        add(p, wrapped("Du kan använda livesystemet under tiden. Stäng inte av datorn.", "small"))

    def build_done(self):
        p = self.page_klart
        self.done_title = add(p, label("KLART OS är installerat", "title"))
        self.done_text = add(p, wrapped("Starta om datorn och ta ut USB-minnet när skärmen blir svart. "
                                        "Logga sedan in med ditt användarnamn och lösenord."))
        self.restart = add(p, button("Starta om nu", lambda: subprocess.Popen(["systemctl", "reboot"])))
        self.restart.set_halign(Gtk.Align.START)

    # ------------------------------------------------------------------ flow
    def show_page(self, name):
        self.current = name
        self.stack.set_visible_child_name(name)
        if name == "start":
            self.secure.set_visible(installer.secure_boot())
        if name == "disk" and not self.disks:
            self.fill_disks()
        if name == "konto":
            self.fields["name"].grab_focus()
        if name == "bekrafta":
            self.understood.set_active(False)
            self.fill_summary()
        self.update()

    def update(self):
        name = getattr(self, "current", "start")
        index = PAGES.index(name)
        questions = PAGES.index("bekrafta")
        self.step_label.set_text(T("Steg {n} av {total}", n=index + 1, total=questions + 1) if index <= questions else "")
        self.back.set_visible(0 < index <= questions)
        self.next.set_visible(index <= questions)
        mark(self.next, "destructive-action", name == "bekrafta")
        self.next.set_label(T("Radera disken och installera" if name == "bekrafta" else "Nästa"))
        ok = True
        if name == "start":
            ok = not installer.secure_boot()
        elif name == "disk":
            ok = self.disk is not None
        elif name == "konto":
            problem = self.account_problem()
            shown = problem if any(e.get_text() for e in self.fields.values()) else ""
            self.account_note.set_text(shown)
            ok = not problem
        elif name == "region":
            problem = installer.check_letters(self.fields["password"].get_text(), self.keyboard.get_active_id())
            self.region_note.set_text(problem)
            ok = not problem and self.zone.get_child().get_text() in self.zones
        elif name == "bekrafta":
            ok = self.understood.get_active()
        self.next.set_sensitive(ok)

    def fill_summary(self):
        f = {k: e.get_text() for k, e in self.fields.items()}
        locked = T("Disken krypteras och öppnas med ditt lösenord." if self.encrypt.get_active()
                   else "Disken krypteras inte.")
        self.summary.set_text(T("Disk: {disk}\n{locked}\nKonto: {name} ({user})\nDatorns namn: {host}\n"
                                "Språk: {language}, tangentbord: {keyboard}\nTidszon: {zone}",
                                disk=self.disk.label, locked=locked, name=f["name"], user=f["user"], host=f["host"],
                                language=self.language.get_active_text(), keyboard=self.keyboard.get_active_text(),
                                zone=self.zone.get_child().get_text()))
        content = (" " + T("Där finns nu: {list}.", list=", ".join(self.disk.contents))) if self.disk.contents else ""
        self.warning.set_text(T("Allt på {disk} raderas.{content} Det går inte att ångra.", disk=self.disk.label,
                                content=content))

    def go_back(self):
        index = PAGES.index(self.current)
        self.show_page(PAGES[max(0, index - 1)])

    def go_next(self):
        if self.current == "bekrafta":
            self.start_install()
            return
        self.show_page(PAGES[PAGES.index(self.current) + 1])

    # ------------------------------------------------------------------ install
    def plan(self):
        f = {k: e.get_text() for k, e in self.fields.items()}
        return {"disk": self.disk.path, "confirm": self.disk.path, "full_name": f["name"].strip(),
                "user": f["user"], "hostname": f["host"], "password": f["password"],
                "timezone": self.zone.get_child().get_text(), "keyboard": self.keyboard.get_active_id(),
                "locale": self.language.get_active_id(), "encrypt": self.encrypt.get_active()}

    def start_install(self):
        plan = self.plan()
        try:
            installer.plan_from(plan, self.zones)
        except ValueError as err:
            message(self, str(err))
            return
        self.installing = True
        if plan["encrypt"]:
            self.done_text.set_text(T("Starta om datorn och ta ut USB-minnet när skärmen blir svart. Skriv ditt "
                                      "lösenord när datorn frågar efter det, och logga sedan in som vanligt."))
        self.show_page("installerar")
        try:
            proc = subprocess.Popen(BACKEND, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as err:
            self.finish(False, str(err))
            return
        proc.stdin.write(json.dumps(plan))
        proc.stdin.close()
        for entry in self.fields.values():
            if not entry.get_visibility():
                entry.set_text("")  # The password is not kept in this window afterwards.

        def read():
            last_error = ""
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("FEL "):
                    last_error = line[4:]
                GLib.idle_add(self.line, line)
            code = proc.wait()
            GLib.idle_add(self.finish, code == 0, last_error or (T("sudo kräver lösenord: installationen kan bara "
                                                                    "startas från livesystemet.") if code else ""))
        threading.Thread(target=read, daemon=True).start()

    def line(self, line):
        if line.startswith("STEG "):
            self.progress_text.set_text(T(line.split(" ", 2)[2]) + " …")
        elif line.startswith("PROCENT "):
            try:
                value = int(line.split()[1])
            except (IndexError, ValueError):
                return False
            self.progress.set_fraction(value / 100)
            self.progress.set_text(f"{value} %")
        return False

    def finish(self, ok, error):
        self.installing = False
        if not ok:
            self.done_title.set_text(T("Installationen stoppades"))
            # The installer's own messages (packaging/klart-install) are in en.json; a failed
            # command's output stays as it is.
            self.done_text.set_text((T(error) if error else T("Okänt fel.")) + "\n\n" + T(
                "Detaljer finns i /var/log/klart-install.log. Datorn startar fortfarande från USB-minnet, "
                "och du kan försöka igen."))
            self.restart.hide()
        self.show_page("klart")
        return False

    def closing(self, *_):
        if self.installing:
            message(self, "Installationen pågår. Vänta tills den är klar.")
            return True
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Installer", flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        use_style()

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
