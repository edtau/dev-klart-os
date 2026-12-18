"""Terminalgränssnitt byggt på Textual.

Tangenter: skriv för att söka · ↑↓ välj · Enter starta · F2 välj emulator
F3 favorit · F4 hämta spel från nätet · F5 skanna om · Tab växla fokus · ^Q avsluta
"""

from __future__ import annotations

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import DataTable, Footer, Header, Input, OptionList, Static
from textual.widgets.option_list import Option

from ..app import EmuService
from ..core.models import Game
from ..online.models import RemoteFile, RemoteItem
from .presenter import GameRow, LibraryPresenter, RemoteRow, remote_rows

CSS = """
Screen { background: $surface; }
#sidebar { width: 30; border-right: tall $primary-background; }
#search, #online-search { margin: 0 1; border: tall $accent; }
#games, #results { height: 1fr; margin: 0 1; }
#details, #online-status {
    height: 4; padding: 0 2; color: $text-muted; border-top: solid $primary-background;
}
ModalScreen { align: center middle; }
#picker { width: 60; height: auto; max-height: 20; border: thick $accent; }
"""


class EmulatorPicker(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "dismiss(None)", "Avbryt")]

    def __init__(self, choices: list[tuple[str, str]]) -> None:
        super().__init__()
        self._choices = choices

    def compose(self) -> ComposeResult:
        yield OptionList(*(Option(name, id=eid) for eid, name in self._choices), id="picker")

    @on(OptionList.OptionSelected)
    def _picked(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)


class FilePicker(ModalScreen[RemoteFile | None]):
    BINDINGS = [Binding("escape", "dismiss(None)", "Avbryt")]

    def __init__(self, files: list[RemoteFile]) -> None:
        super().__init__()
        self._files = files

    def compose(self) -> ComposeResult:
        yield OptionList(*(Option(f.name, id=str(i)) for i, f in enumerate(self._files)),
                         id="picker")

    @on(OptionList.OptionSelected)
    def _picked(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(self._files[int(event.option.id)])


class OnlineScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Tillbaka"),
    ]

    def __init__(self, service: EmuService, system_id: str | None) -> None:
        super().__init__()
        self.service = service
        self.system_id = system_id
        self._rows: list[RemoteRow] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield Input(placeholder="Sök på Aminet och GitHub (homebrew) …", id="online-search")
        table = DataTable(id="results", cursor_type="row", zebra_stripes=True)
        table.add_columns("Titel", "System", "Källa")
        yield table
        yield Static("Skriv ett sökord och tryck Enter. Bara fritt distribuerade spel.",
                     id="online-status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#online-search", Input).focus()

    @on(Input.Submitted, "#online-search")
    def _submit(self, event: Input.Submitted) -> None:
        if event.value.strip():
            self._status("Söker …")
            self._search(event.value)

    @work(thread=True, exclusive=True)
    def _search(self, query: str) -> None:
        res = self.service.online_search(query, self.system_id)
        self.app.call_from_thread(self._show, remote_rows(res.items), res.errors)

    def _show(self, rows: list[RemoteRow], errors: dict[str, str]) -> None:
        self._rows = rows
        table = self.query_one("#results", DataTable)
        table.clear()
        for r in rows:
            table.add_row(r.title, r.system, r.source)
        msg = f"{len(rows)} träffar."
        if errors:
            msg += "  Fel: " + "; ".join(f"{k}: {v}" for k, v in errors.items())
        self._status(msg)
        if rows:
            table.focus()

    @on(DataTable.RowHighlighted, "#results")
    def _highlight(self, event: DataTable.RowHighlighted) -> None:
        if 0 <= event.cursor_row < len(self._rows):
            r = self._rows[event.cursor_row]
            self._status(f"{r.description}\n{r.item.page_url}")

    @on(DataTable.RowSelected, "#results")
    def _selected(self, event: DataTable.RowSelected) -> None:
        self.action_download()

    def action_download(self) -> None:
        table = self.query_one("#results", DataTable)
        if not self._rows or not table.has_focus:
            return
        item = self._rows[table.cursor_row].item
        self._status(f"Hämtar fillista för {item.title} …")
        self._fetch_files(item)

    @work(thread=True, exclusive=True)
    def _fetch_files(self, item: RemoteItem) -> None:
        try:
            files = self.service.online_files(item)
        except Exception as exc:  # noqa: BLE001 – visa allt i UI:t
            self.app.call_from_thread(self._status, f"Fel: {exc}")
            return
        self.app.call_from_thread(self._choose_file, item, files)

    def _choose_file(self, item: RemoteItem, files: list[RemoteFile]) -> None:
        if not files:
            self._status(f"Inga spelfiler i releaser. Se {item.page_url}")
        elif len(files) == 1:
            self._download(item, files[0])
        else:
            self.app.push_screen(FilePicker(files),
                                 lambda f: f and self._download(item, f))

    def _download(self, item: RemoteItem, file: RemoteFile) -> None:
        self._status(f"Laddar ner {file.name} …")
        self._do_download(item, file)

    @work(thread=True)
    def _do_download(self, item: RemoteItem, file: RemoteFile) -> None:
        def progress(done: int, total: int | None) -> None:
            pct = f" {done * 100 // total}%" if total else ""
            self.app.call_from_thread(self._status, f"Laddar ner {file.name}{pct}")

        try:
            path = self.service.download(item, file, progress)
        except Exception as exc:  # noqa: BLE001
            self.app.call_from_thread(self._status, f"Nedladdning misslyckades: {exc}")
            return
        self.app.call_from_thread(self._status, f"Sparad i biblioteket: {path}")
        self.app.call_from_thread(self.app.refresh_library)

    def _status(self, text: str) -> None:
        self.query_one("#online-status", Static).update(text)


class EmuApp(App):
    TITLE = "emu"
    SUB_TITLE = "spelstartare"
    CSS = CSS
    # F-tangenterna fungerar även när sökfältet har fokus.
    BINDINGS = [
        Binding("f2,e", "pick_emulator", "Emulator", key_display="F2"),
        Binding("f3,f", "favorite", "Favorit", key_display="F3"),
        Binding("f4,o", "online", "Hämta spel", key_display="F4"),
        Binding("f5,r", "rescan", "Skanna om", key_display="F5"),
        Binding("slash", "focus_search", "Sök", show=False),
        Binding("ctrl+q,q", "quit", "Avsluta", key_display="^Q"),
    ]

    def __init__(self, service: EmuService) -> None:
        super().__init__()
        self.service = service
        self.presenter = LibraryPresenter(service)
        self._rows: list[GameRow] = []

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield OptionList(id="sidebar")
            with Vertical():
                yield Input(placeholder="Sök i biblioteket …", id="search")
                table = DataTable(id="games", cursor_type="row", zebra_stripes=True)
                table.add_columns(" ", "Titel", "System", "Info")
                yield table
                yield Static(id="details")
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_library()
        self.query_one("#search", Input).focus()
        self._warm_emulators()

    @work(thread=True)
    def _warm_emulators(self) -> None:
        self.service.installed_emulators()  # flatpak-listning kan ta en stund

    # ------------------------------------------------------------- data
    def refresh_library(self) -> None:
        sidebar = self.query_one("#sidebar", OptionList)
        current = self.presenter.filter
        entries = self.presenter.sidebar()
        sidebar.clear_options()
        for e in entries:
            sidebar.add_option(Option(f"{e.label}  [dim]{e.count}[/]", id=e.key))
        keys = [e.key for e in entries]
        self.presenter.filter = current if current in keys else keys[0]
        sidebar.highlighted = keys.index(self.presenter.filter)
        self._refresh_rows()

    def _refresh_rows(self) -> None:
        self._rows = self.presenter.rows()
        table = self.query_one("#games", DataTable)
        table.clear()
        for r in self._rows:
            table.add_row("★" if r.favorite else "", r.title, r.system, r.info)
        self._update_details()

    def _current(self) -> Game | None:
        table = self.query_one("#games", DataTable)
        if not self._rows:
            return None
        return self._rows[min(table.cursor_row, len(self._rows) - 1)].game

    def _update_details(self) -> None:
        game = self._current()
        text = self.presenter.details(game) if game else "Inga spel. Tryck o för att hämta, r för att skanna."
        self.query_one("#details", Static).update(text)

    # ----------------------------------------------------------- events
    @on(Input.Changed, "#search")
    def _search(self, event: Input.Changed) -> None:
        self.presenter.query = event.value
        self._refresh_rows()

    @on(Input.Submitted, "#search")
    def _search_submit(self, event: Input.Submitted) -> None:
        self.action_launch()

    @on(OptionList.OptionHighlighted, "#sidebar")
    def _filter(self, event: OptionList.OptionHighlighted) -> None:
        if event.option.id and event.option.id != self.presenter.filter:
            self.presenter.filter = event.option.id
            self._refresh_rows()

    @on(DataTable.RowHighlighted, "#games")
    def _highlight(self, event: DataTable.RowHighlighted) -> None:
        self._update_details()

    @on(DataTable.RowSelected, "#games")
    def _selected(self, event: DataTable.RowSelected) -> None:
        self.action_launch()

    def on_key(self, event) -> None:
        # Piltangenter i sökfältet flyttar markeringen i listan – snabbt flöde.
        if getattr(self.focused, "id", None) == "search" and event.key in ("down", "up"):
            table = self.query_one("#games", DataTable)
            (table.action_cursor_down if event.key == "down" else table.action_cursor_up)()
            event.stop()

    # ---------------------------------------------------------- actions
    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_launch(self, emulator_id: str | None = None) -> None:
        game = self._current()
        if not game:
            return
        if self.service.is_terminal_launch(game, emulator_id):
            with self.suspend():
                result = self.service.launch(game, emulator_id)
        else:
            result = self.service.launch(game, emulator_id)
        self.notify(result.message, severity="information" if result.ok else "error")

    def action_pick_emulator(self) -> None:
        game = self._current()
        if not game:
            return
        choices = [(e.id, e.spec.name) for e in self.service.emulators_for(game)]
        if not choices:
            self.notify("Ingen installerad emulator kan köra spelet.", severity="warning")
            return
        self.push_screen(EmulatorPicker(choices),
                         lambda eid: eid and self.action_launch(eid))

    def action_favorite(self) -> None:
        game = self._current()
        if game:
            row = self.query_one("#games", DataTable).cursor_row
            self.service.toggle_favorite(game)
            self.refresh_library()
            self.query_one("#games", DataTable).move_cursor(row=row)

    def action_rescan(self) -> None:
        self.notify("Skannar biblioteket …")
        self._rescan()

    @work(thread=True, exclusive=True)
    def _rescan(self) -> None:
        games = self.service.rescan()
        self.call_from_thread(self.refresh_library)
        self.call_from_thread(self.notify, f"{len(games)} spel hittades.")

    def action_online(self) -> None:
        f = self.presenter.filter
        system = None if f.startswith("__") else f
        self.push_screen(OnlineScreen(self.service, system))


def run(service: EmuService) -> int:
    EmuApp(service).run()
    return 0
