"""Skrivbordsgränssnitt i GTK4 + libadwaita.

Kräver systempaketen för GTK4/libadwaita och PyGObject
(Fedora: ``sudo dnf install python3-gobject gtk4 libadwaita``).
"""

from __future__ import annotations

import threading
from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from ..app import EmuService  # noqa: E402
from ..core.models import Game  # noqa: E402
from ..online.models import RemoteFile, RemoteItem  # noqa: E402
from .presenter import LibraryPresenter, RemoteRow, remote_rows  # noqa: E402

APP_ID = "se.edtau.Emu"


def in_background(fn: Callable[[], object], done: Callable[[object], None]) -> None:
    """Kör fn i en tråd och lämna resultatet (eller undantaget) till done i GTK-tråden."""

    def worker() -> None:
        try:
            result: object = fn()
        except Exception as exc:  # noqa: BLE001
            result = exc
        GLib.idle_add(lambda: (done(result), False)[1])

    threading.Thread(target=worker, daemon=True).start()


def clear(listbox: Gtk.ListBox) -> None:
    while (child := listbox.get_first_child()) is not None:
        listbox.remove(child)


class LibraryPage(Gtk.Box):
    def __init__(self, window: "EmuWindow") -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.window = window
        self.presenter = LibraryPresenter(window.service)
        self._games: list[Game] = []

        self.sidebar = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.sidebar.connect("row-selected", self._on_system)
        side_scroll = Gtk.ScrolledWindow(child=self.sidebar, width_request=230,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(side_scroll)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True,
                        margin_top=6, margin_bottom=6, margin_start=18, margin_end=18)
        right.append(Gtk.Label(label="Spelbibliotek", xalign=0, css_classes=["title-2", "page-title"]))
        self.search = Gtk.SearchEntry(placeholder_text="Sök spel …")
        self.search.connect("search-changed", self._on_search)
        self.search.connect("activate", lambda *_: self._launch(self._selected()))
        right.append(self.search)

        self.games = Gtk.ListBox(css_classes=["boxed-list", "games"],
                                 selection_mode=Gtk.SelectionMode.SINGLE)
        self.games.connect("row-activated", lambda _lb, row: self._launch(row.game))
        self.status = Adw.StatusPage(icon_name="input-gaming-symbolic", title="Inga spel",
                                     description="Lägg spel i ~/Games/roms/<system>/ "
                                                 "eller hämta från fliken Hämta.")
        self.stack = Gtk.Stack()
        self.stack.add_named(Gtk.ScrolledWindow(child=self.games, vexpand=True), "list")
        self.stack.add_named(self.status, "empty")
        right.append(self.stack)
        self.append(right)

        self.refresh()

    def refresh(self) -> None:
        current = self.presenter.filter
        clear(self.sidebar)
        for e in self.presenter.sidebar():
            row = Gtk.ListBoxRow()
            row.key = e.key
            box = Gtk.Box(spacing=6, margin_top=6, margin_bottom=6, margin_start=6,
                          margin_end=6)
            box.append(Gtk.Label(label=e.label, xalign=0, hexpand=True))
            box.append(Gtk.Label(label=str(e.count), css_classes=["dim-label", "count"]))
            row.set_child(box)
            self.sidebar.append(row)
            if e.key == current:
                self.sidebar.select_row(row)
        self._refresh_games()

    def _refresh_games(self) -> None:
        clear(self.games)
        rows = self.presenter.rows(limit=1500)
        self._games = [r.game for r in rows]
        for r in rows:
            row = Adw.ActionRow(title=GLib.markup_escape_text(r.title),
                                subtitle=" · ".join(x for x in (r.system, r.info) if x),
                                activatable=True)
            row.game = r.game
            fav = Gtk.ToggleButton(icon_name="starred-symbolic" if r.favorite
                                   else "non-starred-symbolic",
                                   active=r.favorite, valign=Gtk.Align.CENTER,
                                   css_classes=["flat", "favorite"], tooltip_text="Favorit")
            fav.connect("toggled", self._on_fav, r.game)
            row.add_suffix(fav)
            choose = Gtk.MenuButton(icon_name="view-more-symbolic", valign=Gtk.Align.CENTER,
                                    css_classes=["flat", "more"], tooltip_text="Starta med …")
            choose.set_create_popup_func(self._emulator_popover, r.game)
            row.add_suffix(choose)
            play = Gtk.Button(icon_name="media-playback-start-symbolic",
                              valign=Gtk.Align.CENTER, css_classes=["flat", "play"],
                              tooltip_text="Starta")
            play.connect("clicked", lambda _b, g=r.game: self._launch(g))
            row.add_suffix(play)
            self.games.append(row)
        self.stack.set_visible_child_name("list" if rows else "empty")
        first = self.games.get_row_at_index(0)
        if first:
            self.games.select_row(first)

    def _emulator_popover(self, button: Gtk.MenuButton, game: Game) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        emus = self.window.service.emulators_for(game)
        if not emus:
            box.append(Gtk.Label(label="Ingen installerad emulator", margin_top=6,
                                 margin_bottom=6, margin_start=6, margin_end=6))
        popover = Gtk.Popover(child=box)
        for e in emus:
            b = Gtk.Button(label=e.spec.name, css_classes=["flat"])
            b.connect("clicked", lambda _b, eid=e.id: (popover.popdown(),
                                                        self._launch(game, eid)))
            box.append(b)
        button.set_popover(popover)

    def _selected(self) -> Game | None:
        row = self.games.get_selected_row()
        return getattr(row, "game", None)

    def _launch(self, game: Game | None, emulator_id: str | None = None) -> None:
        if game is None:
            return
        if self.window.service.is_terminal_launch(game, emulator_id):
            self.window.toast("Textäventyr körs i terminalen – använd 'emu play'.")
            return
        result = self.window.service.launch(game, emulator_id)
        self.window.toast(result.message)

    def _on_fav(self, button: Gtk.ToggleButton, game: Game) -> None:
        on = self.window.service.toggle_favorite(game)
        button.set_icon_name("starred-symbolic" if on else "non-starred-symbolic")

    def _on_search(self, entry: Gtk.SearchEntry) -> None:
        self.presenter.query = entry.get_text()
        self._refresh_games()

    def _on_system(self, _lb: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is not None and row.key != self.presenter.filter:
            self.presenter.filter = row.key
            self._refresh_games()


class OnlinePage(Gtk.Box):
    def __init__(self, window: "EmuWindow") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6,
                         margin_bottom=6, margin_start=12, margin_end=12)
        self.window = window
        self.search = Gtk.SearchEntry(
            placeholder_text="Sök fritt distribuerade spel på Aminet och GitHub …")
        self.search.connect("activate", self._on_search)
        self.append(self.search)
        self.results = Gtk.ListBox(css_classes=["boxed-list"],
                                   selection_mode=Gtk.SelectionMode.NONE)
        self.append(Gtk.ScrolledWindow(child=self.results, vexpand=True))
        self.label = Gtk.Label(xalign=0, css_classes=["dim-label"], wrap=True,
                               label="Tryck Enter för att söka. Nedladdningar hamnar "
                                     "direkt i rätt systemmapp.")
        self.append(self.label)

    def _on_search(self, entry: Gtk.SearchEntry) -> None:
        query = entry.get_text().strip()
        if not query:
            return
        self.label.set_label("Söker …")
        system = self.window.library.presenter.filter
        system = None if system.startswith("__") else system
        in_background(lambda: self.window.service.online_search(query, system), self._show)

    def _show(self, result) -> None:
        clear(self.results)
        if isinstance(result, Exception):
            self.label.set_label(f"Fel: {result}")
            return
        rows = remote_rows(result.items)
        for r in rows:
            self.results.append(self._row(r))
        msg = f"{len(rows)} träffar."
        if result.errors:
            msg += " Fel: " + "; ".join(f"{k}: {v}" for k, v in result.errors.items())
        self.label.set_label(msg)

    def _row(self, r: RemoteRow) -> Adw.ActionRow:
        row = Adw.ActionRow(
            title=GLib.markup_escape_text(r.title),
            subtitle=GLib.markup_escape_text(" · ".join(x for x in (r.system, r.source,
                                                                     r.description) if x)),
            subtitle_lines=2,
        )
        if r.item.page_url:
            link = Gtk.LinkButton(uri=r.item.page_url, icon_name="web-browser-symbolic",
                                  valign=Gtk.Align.CENTER, tooltip_text="Öppna sidan")
            row.add_suffix(link)
        dl = Gtk.Button(icon_name="folder-download-symbolic", valign=Gtk.Align.CENTER,
                        css_classes=["flat"], tooltip_text="Ladda ner")
        dl.connect("clicked", lambda b: self._download(b, r.item))
        row.add_suffix(dl)
        return row

    def _download(self, button: Gtk.Button, item: RemoteItem) -> None:
        button.set_sensitive(False)
        self.label.set_label(f"Hämtar {item.title} …")
        svc = self.window.service

        def job():
            files: list[RemoteFile] = svc.online_files(item)
            return [svc.download(item, f) for f in files]

        def done(result) -> None:
            button.set_sensitive(True)
            if isinstance(result, Exception):
                self.label.set_label(f"Nedladdning misslyckades: {result}")
            elif not result:
                self.label.set_label(f"Inga spelfiler hittades. Se {item.page_url}")
            else:
                self.label.set_label("Sparad: " + ", ".join(str(p) for p in result))
                self.window.library.refresh()
                self.window.toast(f"{item.title} finns nu i biblioteket")

        in_background(job, done)


class EmuWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, service: EmuService) -> None:
        super().__init__(application=app, title="emu", default_width=1100, default_height=720)
        # Named parts, so a desktop's own GTK 4 style sheet can restyle emu without touching it
        # (KLART OS: window.emu, .count, .games, .favorite, .more, .play).
        self.add_css_class("emu")
        self.service = service
        self.toasts = Adw.ToastOverlay()

        stack = self.stack = Adw.ViewStack()
        self.library = LibraryPage(self)
        self.online = OnlinePage(self)
        stack.add_titled_with_icon(self.library, "library", "Bibliotek",
                                   "input-gaming-symbolic")
        stack.add_titled_with_icon(self.online, "online", "Hämta", "folder-download-symbolic")

        # A quiet header: the library is the window; fetching games and rescanning are in a menu.
        header = Adw.HeaderBar(title_widget=Gtk.Label(label=""))
        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        popover = Gtk.Popover(child=menu)
        for text, action in (("Bibliotek", lambda: stack.set_visible_child_name("library")),
                             ("Hämta spel …", lambda: stack.set_visible_child_name("online")),
                             ("Skanna om (F5)", self.rescan)):
            item = Gtk.Button(label=text, css_classes=["flat"])
            item.connect("clicked", lambda _b, act=action: (popover.popdown(), act()))
            menu.append(item)
        more = Gtk.MenuButton(icon_name="open-menu-symbolic", popover=popover,
                              tooltip_text="Meny", css_classes=["flat", "main-menu"])
        header.pack_end(more)

        view = Adw.ToolbarView(content=stack)
        view.add_top_bar(header)
        self.toasts.set_child(view)
        self.set_content(self.toasts)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        in_background(service.installed_emulators, lambda _r: None)

    def _on_key(self, _ctl, keyval, _code, _state) -> bool:
        from gi.repository import Gdk

        if keyval == Gdk.KEY_F5:
            self.rescan()
            return True
        return False

    def rescan(self) -> None:
        self.toast("Skannar biblioteket …")

        def done(result) -> None:
            if isinstance(result, Exception):
                self.toast(f"Fel vid skanning: {result}")
            else:
                self.library.refresh()
                self.toast(f"{len(result)} spel hittades")

        in_background(self.service.rescan, done)

    def toast(self, text: str) -> None:
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=3))


def run(service: EmuService) -> int:
    app = Adw.Application(application_id=APP_ID)
    app.connect("activate", lambda a: EmuWindow(a, service).present())
    return app.run([])
