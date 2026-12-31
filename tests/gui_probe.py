"""Run only with the ephemeral HOME and headless Wayland display set by gui.yml."""
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
import faulthandler

# A hang must end with a stack trace in the log instead of the job's timeout.
faulthandler.dump_traceback_later(60, exit=True)
from ui import GLib, Gtk, HOME, Gdk

import contextlib
import explorer
import icons
import folder
import settingspage
import programspage
import model
import palette


def walk(widget):
    """The widget and everything inside it, for finding buttons and labels."""
    yield widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            yield from walk(child)


@contextlib.contextmanager
def messages(**kw):
    """Dialogs come from several modules since ui.py was split. Replace them all at once."""
    shared = Mock(**kw)
    with contextlib.ExitStack() as stack:
        for module in (ui, folder, settingspage, programspage):
            stack.enter_context(patch.object(module, "message", shared))
        yield shared

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.WorkspaceProbe")
assert app.register() and not app.get_is_remote()
app.hold()
errors = []


def wait(condition, why, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        GLib.MainContext.default().iteration(False)
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError((why, errors))


def ready(page):
    wait(lambda: page.monitor is not None, "file monitor did not start")


def frame(name):
    until = time.monotonic() + 0.4
    wait(lambda: time.monotonic() > until, "frame timeout")
    subprocess.run(["grim", "evidence/" + name + ".png"], check=True)


def check():
    win = app.window("files")
    home = win.current()
    ready(home)
    assert all(isinstance(cell, Gtk.CellRendererText)
               for col in home.tree.get_columns() for cell in col.get_cells())
    # The grid with KLART's own pictures is the first view; the list is one menu choice away.
    assert home.views.get_visible_child_name() == "grid" and home.view() is home.grid
    import design
    assert all(row[6] is not None and row[6].get_width() == design.SYMBOL for row in home.listing), "every item has a picture"
    folder_picture = next(row[6] for row in home.listing if row[0] == "Projekt")
    file_picture = next(row[6] for row in home.listing if row[0] == "Läs mig.txt")
    # Home: Projekt is a tile above the user's own folders, and not listed twice.
    tiles = [row[0] for row in home.tiles]
    assert "Projekt" in tiles and home.system.get_visible() and home.system_title.get_visible(), tiles
    assert "Projekt" not in [row[0] for row in home.store]
    assert all(row[2] is not None and row[2].get_width() == design.SYMBOL for row in home.tiles)
    # The side panel stays the same in Home (mockup): Hem and the system folders beside the cards.
    assert home.links[HOME / "Dokument"].get_visible() and home.links[HOME].get_visible()
    # Datorns hälsa: the round button lights only on Hem, opens the suggestions, and Dölj keeps it dark.
    import health
    assert not home.health_dot.get_visible(), "dark until a check finds something"
    sample = [health.Finding("thumbnails", False, "Bildförhandsvisningarna tar 380 MB.", "clear_thumbnails"),
              health.Finding("heat", True, "Datorn är 90 °C varm."), health.Finding("battery", False, "Batteriet.")]
    app.health_seen({}, sample)
    assert home.health_dot.get_visible() and [i.key for i in app.health] == ["thumbnails", "heat"]
    home.health_dot.clicked()
    wait(lambda: getattr(home, "health_offer", None) is not None and home.health_offer.get_visible(), "health offer")
    offered = [b for b in walk(home.health_offer) if isinstance(b, Gtk.Button)]
    titles = [b.get_label() for b in offered]
    assert {"Rensa", "Visa allt", "Dölj"} <= set(titles), titles
    next(b for b in offered if b.get_label() == "Dölj").clicked()
    assert not home.health_dot.get_visible() and app.health == []
    app.health_seen({}, sample)
    assert not home.health_dot.get_visible(), "what was hidden stays dark"
    app.health_seen({}, [sample[0], health.Finding("trash", True, "Papperskorgen tar 1,4 GB.", "empty_trash")])
    assert home.health_dot.get_visible() and [i.key for i in app.health] == ["trash"], "something new lights it"
    app.health_seen({}, [])
    assert not home.health_dot.get_visible()
    print("PASS round health button on Hem")
    assert folder_picture is not file_picture
    entries = {row[0]: (row[1], row[2]) for row in home.listing}
    assert entries["Projekt"] == (500, "Mapp")
    assert entries["Läs mig.txt"][0] == 400
    # Utforskaren fits a 1280 × 800 screen and a 1366 × 768 one at 125 %: Hem's cards never ask
    # for more height than one row, so the foot of the side panel stays in view.
    least = win.get_preferred_size()[0]
    print("MIN_SIZE explorer", least.width, least.height, flush=True)
    assert least.height <= 600, least.height
    one_row = home.system.one_row()
    assert home.system.get_preferred_height_for_width(300)[0] <= one_row
    assert home.system.get_preferred_height_for_width(300)[1] > one_row, "the cards still wrap"
    # On a 1280 × 800 screen Utforskaren opens 900 × 720, and every row of the side panel shows
    # without scrolling: Hem, the places (on the ISO also Musik and Video), Program, Papperskorg,
    # Inställningar and the foot. On a smaller screen it keeps to the screen and the rows scroll.
    def area(w, h):
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = 0, 0, w, h
        return r
    assert explorer.fitting_size(area=area(1280, 800)) == (900, 720)
    assert explorer.fitting_size(area=area(1092, 614)) == (900, 574)  # 1366 × 768 at 125 %.
    assert explorer.fitting_size(area=area(1920, 1080)) == (900, 720)
    win.resize(900, 720)
    wait(lambda: win.get_allocated_height() >= 715, "900 × 720")
    rows = home.sidebar.get_children()[0].get_vadjustment()
    shown = [p for p in home.links if home.links[p].get_visible()]
    pitch = home.links[shown[1]].get_allocation().y - home.links[shown[0]].get_allocation().y
    missing = max(0, 8 - len(shown))  # Hem, Dokument, Bilder, Projekt, Spel, Hämtade filer, Musik, Video.
    content = home.sidebar.get_children()[0].get_child().get_preferred_height()[1]
    print("SIDE rows", len(shown), "pitch", pitch, "content", content, "page", rows.get_page_size(), flush=True)
    assert 32 <= pitch <= 40, pitch
    assert content + missing * pitch <= rows.get_page_size(), "every row shows at 900 × 720"
    # KLART LUFT 2.0: ← and → live in the combined header, monochrome symbols with their names.
    assert "Bakåt" in home.back.get_accessible().get_name() and home.back.get_parent() is home.header[0]
    assert home.links[HOME].get_accessible().get_name() == "Hem"
    # A right-click on a file offers what is done with the file; on empty space, with the folder.
    home.unselect_all()
    home.select_path(Gtk.TreePath.new_from_indices([home.names().index("Läs mig.txt")]))
    on_file = [title for title, _a in home.item_actions(home.selection())]
    in_folder = [title for title, _a in home.folder_actions()]
    assert on_file[:5] == ["Öppna", "Öppna med …", "Snabbvisning   Mellanslag", "Byt namn   F2", "AI"] and "Ny mapp   Ctrl + Shift + N" not in on_file, on_file
    assert not any(t.startswith(("Kopiera", "Byt namn", "Öppna  ")) for t in in_folder), in_folder
    assert "Inställningar" not in on_file and "Ny mapp   Ctrl + Shift + N" in in_folder, (on_file, in_folder)
    assert len(on_file) <= 8 and len(in_folder) <= 12, (len(on_file), len(in_folder))
    print("PASS right-click: a file's own menu, and the folder's on empty space", flush=True)
    # Snabbvisning: Space shows the selected file, ← → step, a picture fits the window.
    assert home.quick_look()
    look = home.look
    wait(lambda: look.get_mapped(), "Snabbvisning")
    assert look.heading.get_text().startswith("Läs mig.txt"), look.heading.get_text()
    assert any(isinstance(w, Gtk.TextView) for w in walk(look.area)), "the text shows"
    # A short text gets a small window, not one the size of the screen with a line in its corner.
    import preview
    assert look.size == preview.SMALL, (look.size, look.full)
    wait(lambda: look.get_allocated_width() < look.full[0], "a small window for a short text")
    frame("snabbvisning-text")
    before = look.path
    look.key(look, Mock(keyval=Gdk.KEY_Left))
    assert look.path != before and home.selected() == look.path, "← steps and selects"
    picture = Path("/tmp/klart-snabbvisning.png")
    from gi.repository import GdkPixbuf
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 3000, 1500)
    pixbuf.fill(0x5b7d9aff)
    pixbuf.savev(str(picture), "png", [], [])
    look.show_path(picture)
    shown = [w for w in walk(look.area) if isinstance(w, Gtk.Image)]
    assert shown and shown[0].get_pixbuf().get_width() <= look.box_size[0], "the picture fits"
    assert look.size == preview.SMALL, "stepping keeps the size: a growing window would leave the screen"
    frame("snabbvisning-bild")
    look.key(look, Mock(keyval=Gdk.KEY_space))
    wait(lambda: not look.get_mapped(), "Space closes Snabbvisning")
    # Typing in the folder searches it at once.
    home.view().grab_focus()
    home.type_to_find("L")
    home.refilter()
    assert home.search.get_text() == "L" and win.get_focus() is home.search, (home.search.get_text(), win.get_focus())
    assert "Läs mig.txt" in home.names() and all("l" in n.casefold() for n in home.names()), home.names()
    home.clear_search()
    print("PASS Snabbvisning: text, ← →, a picture that fits, Space closes; typing searches the folder")
    frame("explorer")
    def check_header():
        # One combined header (KLART LUFT 2.0): the window's title bar, 44 px, with the folder's
        # navigation, place, search and Mer; no toolbar row of its own in the tab.
        assert win.header.get_style_context().has_class("combined") and win.header.get_mapped()
        assert win.get_titlebar().get_style_context().has_class("no-titlebar")
        assert win.header.get_allocated_height() <= design.HEADER + 1, win.header.get_allocated_height()
        assert not any(c.get_style_context().has_class("bar") for c in home.get_children())
        assert not home.search.get_visible() and home.search_button.get_visible(), "search waits behind its symbol"
        assert home.place.get_visible_child_name() == "crumbs", "the address field waits too"
        search = home.search_button.get_allocation()
        more = home.more.get_allocation()
        gap = more.x - (search.x + search.width)
        assert 0 <= gap <= 6, f"Unexpected space after the search symbol: {gap}"
    check_header()
    home.find()
    assert home.search.get_visible() and not home.search_button.get_visible() and win.get_focus() is home.search
    home.clear_search()
    assert not home.search.get_visible() and home.search_button.get_visible()
    home.edit_address()
    assert home.place.get_visible_child_name() == "entry" and win.get_focus() is home.address
    home.reset_address()
    assert home.place.get_visible_child_name() == "crumbs"
    win.resize(640, 560)
    wait(lambda: 570 <= home.get_allocated_width() <= 645, "half-width window")
    frame("half")
    check_header()
    win.resize(876, 573)
    wait(lambda: home.get_allocated_width() > 800, "restore width")
    print("PASS combined header: search and address hidden until wanted, at desktop and half width")
    # As in the VM: a new tab at Home, Ctrl+L, "..", Enter. The tiles go away with Home.
    extra = win.page("files", HOME)
    ready(extra)
    assert extra.system.get_visible()
    extra.address.grab_focus()
    extra.address.set_text("..")
    extra.address.emit("activate")
    wait(lambda: extra.history.path == HOME.parent, "parent folder from a new tab")
    wait(lambda: not extra.system.get_visible(), "no tiles outside Home")
    win.tabs.set_current_page(win.tabs.page_num(home))
    win.tabs.set_current_page(win.tabs.page_num(extra))
    for _ in range(30):
        ui.Gtk.main_iteration_do(False)
    win.close_page(extra)
    print("PASS new tab, parent folder by address, tiles gone and back")
    home.address.grab_focus()
    home.address.set_text("Projekt/ej färdig")
    old_monitor = home.monitor
    home.reload()
    wait(lambda: home.monitor != old_monitor, "refresh")
    assert home.address.get_text() == "Projekt/ej färdig"
    home.reset_address()
    assert home.address.get_text() == str(HOME)
    home.address.set_text("~klart-nonexistent-account-0987654/test")
    home.address.emit("activate")
    assert "Hemmappen" in home.count.get_text()
    home.reset_address()
    home.find()
    home.search.set_text("projekt")
    with patch.object(home, "open_path") as opened:
        home.search.emit("activate")
        opened.assert_called_once_with("Projekt")
    assert home.count.get_text().startswith("1 av ")
    assert home.search_key(home.search, Mock(keyval=Gdk.KEY_Down))
    assert home.selected() == HOME / "Projekt"
    assert not home.system.get_visible(), "a search shows matches only, tiles included"
    home.clear_search()
    assert len(home.store) + len(home.tiles) == len(home.listing) and home.system.get_visible()
    print("PASS address edit, invalid home, immediate Enter, Down and reset")
    win.duplicate()
    work = win.current()
    ready(work)
    work.address.set_text("Projekt")
    work.address.emit("activate")
    wait(lambda: work.history.path.name == "Projekt", "open")
    assert home.history.path == HOME
    source = HOME / "Läs mig.txt"
    home.copy(source)
    work.paste()
    target = HOME / "Projekt" / source.name
    wait(lambda: target.exists() and len(work.store) == 1, "copy")
    assert source.read_bytes() == target.read_bytes()
    target.write_text("Behåll")
    work.paste()
    wait(lambda: len(errors) == 1, "overwrite not rejected")
    assert "används" in errors.pop() and target.read_text() == "Behåll"
    with patch.object(work, "prompt", return_value="Ändrad.txt"):
        work.rename(target)
    changed = target.with_name("Ändrad.txt")
    wait(lambda: changed.exists() and not target.exists(), "rename")
    with patch.object(work, "prompt", return_value="Underlag"):
        work.mkdir()
    wait(lambda: len(work.store) == 2, "create folder")
    base = work.listing
    with patch.object(work, "render", side_effect=AssertionError("search rebuilt every row")):
        work.search.set_text("ändr")
        wait(lambda: len(work.store) == 1, "search")
    assert base is work.listing and len(base) == 2
    work.select_path(Gtk.TreePath.new_first())
    assert work.selected() == changed
    work.sort("size")
    assert work.selected() == changed
    wait(lambda: len(work.store) == 1, "search")
    work.clear_search()
    work.step(-1)
    wait(lambda: work.history.path == HOME, "back")
    work.step(1)
    wait(lambda: work.history.path.name == "Projekt", "forward")
    # Monitor a directory update, filter hidden names, inspect link labels and
    # keep the user's data recoverable when trashing a synthetic file.
    folder = HOME / "Projekt"
    hidden = folder / ".dold"
    hidden.write_text("test")
    link = folder / "länk"
    link.symlink_to(changed)
    wait(lambda: len(work.store) == 3, "monitor")
    assert any(r[0] == "länk" and r[2] == "Länk" for r in work.store)
    assert app.change(hidden=True, compact=True)
    wait(lambda: len(work.store) == 4, "show hidden")
    assert win.get_style_context().has_class("compact")
    assert app.change(hidden=False, compact=False)
    wait(lambda: len(work.store) == 3, "hide hidden")
    sample = folder / ("Å" * 75 + " <&>.txt")
    sample.write_text("återställ")
    wait(lambda: any(r[0] == sample.name for r in work.store), "long literal filename")
    with messages(return_value=False):
        work.trash(sample)
    assert sample.read_text() == "återställ"
    with messages(return_value=True):
        work.trash(sample)
    trash = HOME / ".local/share/Trash/files" / sample.name
    wait(lambda: trash.exists() and not sample.exists(), "move to trash")
    assert trash.read_text() == "återställ"
    assert (HOME / ".local/share/Trash/info" / (sample.name + ".trashinfo")).is_file()
    print("PASS monitor, hidden, compact, symlink, long name, cancel and real trash")
    # Select a real file and a directory together, copy across tabs, then move.
    source_dir = folder / "Underlag"
    (source_dir / ".dold").write_text("ÅÄÖ")
    work.unselect_all()
    for i, row in enumerate(work.store):
        if row[0] in ("Underlag", "Ändrad.txt"):
            work.select_path(Gtk.TreePath.new_from_indices([i]))
    assert len(work.selection()) == 2 and work.selected() is None
    # The selection survives a change between grid and list, both ways.
    app.change(view="list")
    assert work.view() is work.tree and set(work.selection()) == {changed, source_dir}
    app.change(view="grid")
    assert work.view() is work.grid and set(work.selection()) == {changed, source_dir}
    work.sort("name")
    assert set(work.selection()) == {changed, source_dir}
    work.copy(work.selection())
    home.paste()
    wait(lambda: not app.transferring, "batch copy")
    assert (HOME / "Underlag/.dold").read_text() == "ÅÄÖ"
    assert (HOME / "Ändrad.txt").read_text() == "Behåll"
    assert changed.exists()
    destination = win.page("files", HOME / "Bilder")
    ready(destination)
    assert destination.links[HOME / "Dokument"].get_visible(), "inside a folder the side panel is whole"
    home.copy((HOME / "Underlag", HOME / "Ändrad.txt"), move=True)
    destination.paste()
    wait(lambda: not app.transferring, "cut and paste")
    assert app.copied is None and not (HOME / "Underlag").exists()
    assert (HOME / "Bilder/Underlag/.dold").read_text() == "ÅÄÖ"
    assert (HOME / "Bilder/Ändrad.txt").read_text() == "Behåll"
    # A photo shows itself in the grid instead of the file symbol.
    from gi.repository import GdkPixbuf
    photo = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 400, 300)
    photo.fill(0x6a8fa8ff)
    photo.savev(str(HOME / "Bilder/Sjö.png"), "png", [], [])
    destination.reload()
    wait(lambda: any(row[4] == "Sjö.png" and row[6] is not None and row[6].get_width() == icons.PREVIEW_W
                     for row in destination.listing), "photo preview")
    win.close_page(destination)
    print("PASS multiple selection, sort, copy directory with hidden data, cut and paste")
    win.settings()
    settings = win.current()
    win.settings()
    assert settings == win.current() and win.tabs.get_n_pages() == 3
    for name in settings.links:
        settings.select(name)
    # Inställningar → AI: the model choice comes first, seen without scrolling at the window's size.
    settings.select("AI")
    chooser = next(w for w in walk(settings.content) if isinstance(w, Gtk.ComboBoxText)
                   and w.get_accessible().get_name() == "Modell för Skriva och bilder")
    wait(lambda: chooser.get_allocated_height() > 1, "AI page drawn")
    place = chooser.translate_coordinates(settings.sw, 0, 0)
    assert place and 0 <= place[1] and place[1] + chooser.get_allocated_height() <= settings.sw.get_allocated_height(), \
        (place, settings.sw.get_allocated_height())
    assert place[0] + chooser.get_allocated_width() <= settings.sw.get_allocated_width(), place
    print("PASS Inställningar → AI: the model choice first, inside the window", win.get_size())
    # No empty progress line and no Hämta before Ollama has said a model is missing; without
    # Ollama (as here) the line says so and offers nothing it cannot do.
    bars = [w for w in walk(settings.content) if isinstance(w, Gtk.ProgressBar)]
    fetch = [w for w in walk(settings.content) if isinstance(w, Gtk.Button) and w.get_label() == "Hämta"]
    assert len(bars) == 2 and len(fetch) == 2, (len(bars), len(fetch))
    wait(lambda: not any(w.get_text() == "Kontrollerar …" for w in walk(settings.content) if isinstance(w, Gtk.Label)),
         "Ollama answered", 50)
    assert not any(w.get_visible() for w in bars), "a progress line with nothing coming"
    if any(w.get_text() == "Ollama är inte installerat." for w in walk(settings.content) if isinstance(w, Gtk.Label)):
        assert not any(w.get_visible() for w in fetch), "Hämta without Ollama"
    print("PASS Inställningar → AI: no empty progress line, Hämta only when it can work")
    # Ljud: volume and microphone here where PipeWire answers, otherwise a line pointing on.
    import sound
    settings.select("Ljud")
    sliders = [w for w in walk(settings.content) if isinstance(w, Gtk.Scale)]
    if sound.read(sound.SINK) is None and sound.read(sound.SOURCE) is None:
        assert not sliders and any(w.get_text().startswith("Ljudet kunde inte läsas")
                                   for w in walk(settings.content) if isinstance(w, Gtk.Label))
        print("PASS Ljud without PipeWire: no sliders, a line to the system tool")
    else:
        assert sliders and sliders[0].get_accessible().get_name() in ("Volym", "Mikrofon")
        print("PASS Ljud: volume and microphone sliders", len(sliders))
    # With tabs the tab row names each place: the header drops the program's name.
    names = [w for stack in win.header_parts for w in walk(stack)
             if isinstance(w, Gtk.Label) and w.get_style_context().has_class("app-name")]
    assert names and not any(w.get_visible() for w in names), [w.get_text() for w in names if w.get_visible()]
    settings.select("System")
    # The desktop's memory is read when System opens: no Mät to press.
    shown = [w.get_text() for w in walk(settings.content) if isinstance(w, Gtk.Label)]
    assert any("MiB" in text for text in shown), shown
    print("METRIC", settings.measure())
    # Datorns hälsa: a check gives suggestions or the all-clear and a report; the two ways onward
    # (Fråga AI, the prompt for Claude) only when there is something to do (KLART LUGNT).
    settings.health_button.clicked()
    wait(lambda: settings.health_button.get_sensitive() and settings.health.get_children(), "health check")
    found = [w for w in walk(settings.health) if isinstance(w, Gtk.Button)]
    titles = [b.get_label() for b in found]
    clear = any(isinstance(w, Gtk.Label) and w.get_text() == "Allt ser bra ut. Inget behöver göras."
                for w in walk(settings.health))
    if clear:
        assert "Fråga AI" not in titles and "Kopiera prompt för Claude" not in titles, titles
    else:
        assert "Fråga AI" in titles and "Kopiera prompt för Claude" in titles, titles
        copy = next(b for b in found if b.get_label() == "Kopiera prompt för Claude")
        copy.clicked()
        assert copy.get_label() == "Kopierat"
        pasted = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ""
        assert "edtau/dev-klart-os" in pasted and "<hälsorapport>" in pasted, pasted[:200]
    report = [w for w in walk(settings.health) if isinstance(w, Gtk.Expander)]
    assert report, "the report can be read before it is copied"
    print("PASS computer health: check, report, prompt for Claude")
    frame("system")
    win.resize(380, 610)
    wait(lambda: settings.sections.get_mapped() and not settings.sidebar.get_visible()
         and settings.get_allocated_width() <= 400, "compact settings")
    # No extra row in a narrow window: Hem and the sections are in the combined header.
    assert settings.place.get_visible_child_name() == "sections" and settings.home_button.get_mapped()
    assert not any(child.get_style_context().has_class("bar") for child in settings.get_children())
    for section in settings.links:
        settings.sections.set_active_id(section)
        assert settings.current == section
        end = time.monotonic() + .10
        wait(lambda: time.monotonic() > end, "update section")
        assert settings.sw.get_hadjustment().get_upper() <= settings.sw.get_allocated_width() + 1, section
    print("PASS all settings sections with no horizontal scrolling", settings.get_allocated_width())
    settings.sections.set_active_id("Skrivbord")
    frame("narrow-settings")
    assert settings.sw.get_hadjustment().get_upper() <= settings.sw.get_allocated_width() + 1
    theme_switch = next(w for w in walk(settings.content) if isinstance(w, Gtk.Switch)
                        and w.get_accessible().get_name() == "Samma färger i andra program")
    for value in (False, True):
        theme_switch.set_active(value)
        wait(lambda: ui.P["app_theme"] == value, "change program theme")
        assert model.Preferences(ui.PREFS.path).values["app_theme"] == value
    win.tabs.set_current_page(1)
    wait(lambda: work.get_allocated_width() <= 400, "compact folder")
    work.find()
    work.search.set_text("ändr")
    wait(lambda: len(work.store)==1 and not work.address.get_visible(), "compact search")
    frame("narrow-search")
    work.clear_search()
    assert work.address.get_visible()
    win.settings()
    win.resize(876,573)
    wait(lambda: settings.sidebar.get_mapped() and not settings.home_button.get_visible()
         and settings.place.get_visible_child_name() == "title", "full settings")
    print("PASS compact categories, saved theme toggle and narrow file search")
    # Hem tops every side panel: from Inställningar one click goes back to the files, in Hem.
    win.home()
    wait(lambda: win.current().kind == "files" and win.current().history.path == HOME, "Hem from settings")
    win.settings()
    assert win.current() == settings
    print("PASS Hem in the settings side panel")
    # Lås and Stäng av sit at the foot of every side panel.
    def names(widget):
        found = []
        if isinstance(widget, Gtk.Button):
            found.append(widget.get_accessible().get_name())
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                found += names(child)
        return found
    for panel in (settings.sidebar, win.tabs.get_nth_page(0).sidebar):
        assert names(panel)[-2:] == ["Lås", "Ström …"], names(panel)[-3:]
    print("PASS Lås and Stäng av in the side panels")
    # A disk's name fits beside ⏏ in the side panel (it showed as "KLA…" on an FX 8350).
    import widgets
    first = win.tabs.get_nth_page(0)
    win.tabs.set_current_page(0)
    line = widgets.mark(widgets.add(first.drives, widgets.box(space=0)), "drive-line")
    disk = widgets.add(line, widgets.mark(widgets.button("KLART_OS_13", lambda: None, side=True, raw=True, icon="drive"),
                                          "drive"), True)
    widgets.add(line, widgets.mark(widgets.button("Mata ut KLART_OS_13", lambda: None, glyph="⏏"), "eject"))
    first.drives.show_all()

    def disk_label(widget):
        if isinstance(widget, Gtk.Label):
            return widget
        for child in (widget.get_children() if isinstance(widget, Gtk.Container) else ()):
            found = disk_label(child)
            if found:
                return found
    wait(lambda: disk.get_mapped() and disk.get_allocated_width() > 1, "a disk row in the side panel")
    for _ in range(10):
        Gtk.main_iteration_do(False)
    label = disk_label(disk)
    assert not label.get_layout().is_ellipsized(), (label.get_allocated_width(), label.get_layout().get_pixel_size(),
                                                     disk.get_allocated_width(), line.get_allocated_width())
    assert first.sidebar.get_allocated_width() == design.SIDEBAR
    line.destroy()
    print("PASS a disk's name fits beside its eject symbol")
    # Förfining 3: Inställningar's side panel as wide as Program's and Utforskaren's.
    wait(lambda: settings.sidebar.get_allocated_width() == design.SIDEBAR, "Inställningar's side panel width")
    settings.select("Skrivbord")
    def look():
        controls = [w for row in settings.content.get_children() if isinstance(row, Gtk.Box)
                    for w in row.get_children() if isinstance(w, Gtk.ComboBoxText)]
        return next(w for w in controls if w.get_accessible().get_name() == "Ljust och mörkt")
    look().set_active_id("dark")
    wait(lambda: ui.P["dark"], "dark preference")
    assert model.Preferences(ui.PREFS.path).values["appearance"] == "dark"
    frame("dark")
    wait(lambda: look().get_active_id() == "dark", "settings page rebuilt")
    look().set_active_id("light")
    wait(lambda: not ui.P["dark"], "reset")
    frame("light")
    def program(name, app_id, text=""):
        item = Mock()
        item.get_display_name.return_value = name
        item.get_id.return_value = app_id
        item.get_description.return_value = text
        item.get_executable.return_value = app_id.split(".")[0]
        item.should_show.return_value = True
        return item
    editor = program("Anteckningar", "klart-anteckningar.desktop", "Anteckningar i Markdown")
    terminal = program("Terminal", "se.klart.Terminal.desktop", "Terminal")
    with patch.object(ui.Gio.AppInfo, "get_all", return_value=[terminal, editor]):
        apps = win.page("apps")
    # Program opens with every program in view, the first in focus, the search behind its symbol, and
    # the header shows Program's own parts (not the folder's ← → from the tab before).
    in_view = [item.entry.name for item in apps.overview.items()]
    assert apps.views.get_visible_child_name() == "all" and in_view == ["Anteckningar", "AI", "Terminal"], in_view
    assert win.get_focus() is apps.overview.items()[0], win.get_focus()
    assert not apps.search.get_visible() and apps.finder.symbol.get_visible()
    assert win.header_parts[0].get_visible_child_name() == apps.header_name
    # Typing searches at once.
    win.key(win, Mock(keyval=Gdk.KEY_t, state=0))
    assert apps.search.get_visible() and apps.search.get_text() == "t", apps.search.get_text()
    # A search is a list, with what can be installed too; without it every program is in view again.
    wait(lambda: apps.views.get_visible_child_name() == "list", "a search is a list")
    assert any(not row.entry.installed for row in apps.visible_rows())
    apps.search.emit("stop-search")
    wait(lambda: apps.views.get_visible_child_name() == "all", "every program in view again")
    # Förfining 3: every side panel exactly as wide, whatever the words in it.
    wait(lambda: apps.sidebar.get_allocated_width() == design.SIDEBAR,
         f"Program's side panel {apps.sidebar.get_allocated_width()} != {design.SIDEBAR}")
    # Categories, not one long list: each program under a heading, the store last in each.
    shown = {row.entry.name: row.entry.category for row in apps.visible_rows()}
    assert shown["Anteckningar"] == "office" and shown["Terminal"] == "code", shown
    assert apps.links["games"].get_visible() and apps.numbers["store"].get_text() not in ("", "0")
    assert apps.numbers["games"].get_text() == "" and apps.numbers["all"].get_text() == ""  # No counters.
    assert apps.home.get_accessible().get_name() == "Hem"
    apps.pick("store")
    assert apps.views.get_visible_child_name() == "list"
    assert apps.visible_rows() and all(not row.entry.installed for row in apps.visible_rows())
    # Installera once: while the helper works, neither the button, a click on the row, Enter nor a
    # list built anew starts it again; it is offered again only when the helper is done.
    first = apps.visible_rows()[0]
    key = first.entry.key
    waits = []
    helper = Mock()
    helper.get_stdout_pipe.return_value = programspage.Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(b""))
    helper.wait_async.side_effect = lambda _c, done: waits.append(done)
    helper.get_successful.return_value = False
    real_exists, real_which = programspage.os.path.exists, programspage.shutil.which
    with messages(return_value=True), patch.object(programspage.Gio.Subprocess, "new", return_value=helper) as started, \
            patch.object(programspage.shutil, "which",
                         side_effect=lambda name: "/usr/bin/pkexec" if name == "pkexec" else real_which(name)), \
            patch.object(programspage.os.path, "exists", side_effect=lambda p: p == programspage.catalog.HELPER or real_exists(p)):
        first.action.clicked()
        wait(lambda: waits, "the helper read to its end")
        assert key in programspage.BUSY and not first.action.get_sensitive()
        apps.act(first)
        first.action.clicked()
        with patch.object(ui.Gio.AppInfo, "get_all", return_value=[terminal, editor]):
            apps.fill()  # The list built anew while the helper works, with the same programs.
        again = apps.row_of(key)
        assert again is not first and not again.action.get_sensitive() and again.note.get_visible()
        apps.act(again)
        assert started.call_count == 1, started.call_count
        waits[0](helper, None)
        assert key not in programspage.BUSY and apps.row_of(key).action.get_sensitive()
    apps.pick("all")
    apps.search.set_text("ingen träff")
    wait(lambda: not apps.visible_rows(), "no match")
    apps.search.emit("activate")
    wait(lambda: apps.empty.get_mapped(), "missing no-match message")
    apps.search.emit("stop-search")
    wait(lambda: not apps.empty.get_mapped() and apps.search.get_text() == "", "reset programs")
    # Esc puts the search back behind its symbol in the header (KLART LUFT 2.0); Ctrl + F opens it.
    assert not apps.search.get_visible() and apps.finder.symbol.get_visible()
    apps.find()
    assert apps.search.get_visible() and not apps.finder.symbol.get_visible()
    assert apps.finder.get_parent().get_parent() is win.header_parts[2], "the search is in the header"
    apps.search.set_text("term")
    apps.search.emit("activate")
    assert terminal.launch.call_count == 1 and terminal.launch.call_args[0][0] == []
    editor.launch.assert_not_called()
    apps.search.set_text("")
    assert apps.search.has_focus() or win.get_focus() == apps.search
    frame("programs")
    # Program took Inställningar's tab: the system's places share one tab, the row does not grow.
    assert win.tabs.get_n_pages() == 3 and not any(p.kind == "settings" for p in win.tabs.get_children())
    with_ctrl = win.page("settings", new_tab=True)  # Ctrl + click: a tab of its own beside it.
    assert win.tabs.get_n_pages() == 4 and with_ctrl.kind == "settings"
    win.close_page(with_ctrl)
    for kind in ("trash", "keys", "apps"):
        win.page(kind)
        assert win.tabs.get_n_pages() == 3, (kind, win.tabs.get_n_pages())
    # Program again, from a category and a search: every program in view, not where it was left.
    again = win.current()
    again.pick("games")
    again.search.set_text("amiga")
    assert win.page("apps") is again and again.category == "all" and not again.search.get_text()
    assert again.views.get_visible_child_name() == "all" and win.get_focus() is again.overview.items()[0]
    print("PASS Inställningar, Program, Papperskorg and Kortkommandon share one tab; Ctrl gives another")
    win.close_page(win.current())
    assert win.tabs.get_n_pages() == 2
    app.desktop = ui.Switcher()
    desk = app.desktop
    def active_name():
        active = desk.screen.get_active_window()
        return active.get_name() if active else ""
    wait(lambda: "Utforskaren" in active_name(), "active window")
    # The window in use gets its picture once it has settled, before anything covers it.
    wait(lambda: any(desk.pictures.store.values()), "settled picture", 8)
    first_window = desk.screen.get_active_window()
    second = app.window("settings")
    def active():
        return desk.screen.get_active_window()
    wait(lambda: len(desk.windows()) == 2 and active() not in (None, first_window), "second window")
    second_window = active()
    wait(lambda: len(desk.pictures.store) == 2, "picture of the second window", 8)
    numbered = desk.order.numbered(desk.windows())
    assert numbered == {first_window: 1, second_window: 2}, numbered
    # Draw the switcher without the Alt watch, to look at it.
    desk.choices = desk.order.used(desk.windows())
    desk.selected = 1
    desk.draw()
    desk.panel.show_all()
    wait(lambda: desk.panel.get_mapped(), "switcher shown")
    tiles = desk.tiles()
    assert len(tiles) == 2 and "current" in tiles[1].get_style_context().list_classes()
    parts = tiles[1].get_child().get_children()
    assert isinstance(parts[0], Gtk.Image) and parts[0].get_pixbuf().get_width() <= ui.switcher.WIDTH
    assert parts[-1].get_text() == "Super + 1", parts[-1].get_text()
    frame("switcher")
    assert app.change(titles=False)
    desk.draw()
    assert desk.tiles()[0].get_accessible().get_name() == "Fönster 1"
    assert app.change(thumbs=False, titles=True)
    desk.draw()
    assert desk.pictures.store == {}, "turning pictures off must clear memory"
    parts = desk.tiles()[0].get_child().get_children()
    assert not isinstance(parts[0], Gtk.Image), parts
    frame("private")
    desk.finish()
    assert app.change(thumbs=True)
    # Alt + Tab marks the next window; it comes forward when Alt is released.
    # Closing the row above brought its marked window forward, a moment later (ACTIVATE_MS). Wait for
    # it: on a slow computer it would otherwise come in the middle of the round that starts here.
    wait(lambda: active() is first_window, "the marked window after the row")
    desk.order.front(active())
    now, previous = desk.order.used(desk.windows())
    real_held = desk.held
    desk.held = lambda: True  # Alt is down for as long as the row lives.
    desk.switch(1)
    wait(lambda: desk.panel.get_visible() and len(desk.choices) == 2, "row shown while Alt is held")
    for _ in range(20):
        ui.Gtk.main_iteration_do(False)
    assert active() is now and desk.choices, "nothing changes and nothing closes while Alt is held"
    desk.switch(1)  # Tab again: back round to the window in use, then on.
    desk.switch(1)
    assert desk.choices[desk.selected] is previous
    desk.held = lambda: False  # Alt released.
    wait(lambda: active() is previous, "Alt released brings the marked window")
    wait(lambda: not desk.panel.get_visible() and not desk.choices, "row hidden", 4)
    assert desk.order.used(desk.windows())[0] is previous
    desk.held = lambda: True
    desk.switch(1)
    # As with a real Esc: the row is on the screen with the keyboard before Esc reaches it. Hidden
    # in the same moment it was shown, the compositor could still be giving it the keyboard.
    wait(lambda: desk.panel.get_mapped(), "row shown before Escape")
    for _ in range(20):
        ui.Gtk.main_iteration_do(False)
    desk.finish(False)  # Escape keeps the window in use.
    wait(lambda: not desk.panel.get_visible(), "row hidden after Escape")
    wait(lambda: active() is previous, "Escape keeps the window in use")
    desk.held = real_held
    desk.switch(1)  # A tap: Alt is already up when the row gets the keyboard.
    wait(lambda: active() is now, "quick Alt + Tab")
    wait(lambda: not desk.panel.get_visible() and not desk.choices, "row hidden", 4)
    assert desk.order.used(desk.windows())[0] is now
    desk.number(2)
    wait(lambda: active() is second_window, "Super + 2")
    win.iconify()
    wait(lambda: first_window.is_minimized(), "minimize")
    desk.number(1)
    wait(lambda: active() is first_window and not first_window.is_minimized(),
         "Super + 1 restores a minimized window")
    app.activate_action("forget", None)
    assert desk.pictures.store == {}, "lock must clear pictures"
    second.destroy()
    wait(lambda: len(desk.windows()) == 1, "second window closed")
    print("PASS text rows, sidebar, tab controls, switcher pictures, private titles and pictures off")
    print("PASS quick Alt + Tab, Super + 1 and 2, restore from minimized; forget clears all pictures")
    app.start_index()
    watcher, index = app.indexer, ui.findex.index_path(HOME)
    wait(lambda: watcher.count and watcher.monitors and not watcher.running, "file name index")
    assert str(HOME / "Läs mig.txt") in ui.findex.read(index)
    assert index.stat().st_mode & 0o777 == 0o600
    created = HOME / "Projekt/Indexprov åäö.txt"
    created.write_text("innehåll")
    wait(lambda: str(created) in (ui.findex.read(index) or []), "event-driven index after create")
    created.rename(HOME / "Projekt/Omdöpt.txt")
    wait(lambda: str(HOME / "Projekt/Omdöpt.txt") in (ui.findex.read(index) or [])
         and str(created) not in ui.findex.read(index), "event-driven index after rename")
    assert "innehåll" not in index.read_text()
    settings = win.page("settings")  # Its tab went to Program above: the shared tab again.
    settings.select("Filer")
    wait(lambda: "filnamn i indexet" in settings.index_label.get_text(), "index status")
    print("INDEX", settings.index_label.get_text())
    frame("search-settings")
    assert app.change(index_folders=[str(HOME / "Projekt")])
    wait(lambda: not watcher.running and ui.findex.read(index)
         and all(n.startswith(str(HOME / "Projekt") + "/") for n in ui.findex.read(index)), "selected folder")
    assert app.change(index_files=False)
    wait(lambda: not index.exists() and not watcher.monitors, "index removed when turned off")
    assert app.change(index_files=True, index_folders=[])
    wait(lambda: str(HOME / "Läs mig.txt") in (ui.findex.read(index) or []), "index restored")
    print("PASS event-driven file name index, selected folders and removal when turned off")
    from PIL import Image
    photo = HOME / "Bilder/Fjällfoto.webp"
    Image.new("RGB", (64, 36), (40, 90, 120)).save(photo, "WEBP")
    assert app.use_wallpaper(photo)
    copy = Path(ui.P["wallpaper"])
    assert copy.parent == HOME / ".local/share/klart/bakgrund" and copy.suffix == ".webp", copy
    photo.unlink()
    assert ui.wallpaper() == copy and copy.is_file()
    broken = HOME / "Bilder/trasig.png"
    broken.write_bytes(b"inte en bild")
    with messages() as told:
        assert not app.use_wallpaper(broken)
    assert "kunde inte läsas" in told.call_args[0][1] and Path(ui.P["wallpaper"]) == copy
    settings.select("Skrivbord")
    def cards():  # Only the pictures that Bakgrund is about: places, or pictures that stay the same.
        found = [w for w in settings.content.get_children() if isinstance(w, Gtk.FlowBox)
                 and w.get_style_context().has_class("cards")]
        assert len(found) <= 1, "two galleries on one page"
        return [child.get_child() for child in found[0].get_children()] if found else []

    def kind(name, count):
        settings.wallpaper_kinds.set_active_id(name)
        wait(lambda: settings.wallpaper_kinds.get_active_id() == name and len(cards()) == count, f"Bakgrund: {name}")
    buttons = cards()
    assert settings.wallpaper_kinds.get_active_id() == "picture"
    # The own picture is the last card (KLART LUGNT: no Välj bild and Återställ rows), chosen now.
    assert [b.get_accessible().get_name() for b in buttons] == ["Bakgrund Gryning", "Bakgrund Kväll", "Bakgrund Natt",
                                                               "Bakgrund Fjäll", "Egen bild …"]
    assert buttons[4].get_style_context().has_class("current")
    buttons[2].clicked()
    wait(lambda: ui.P["wallpaper"].endswith("/natt.jpg"), "built-in wallpaper")
    assert not copy.exists(), "old copy tidied"
    assert cards()[2].get_style_context().has_class("current")
    frame("wallpapers")
    # The packs: a card shows its place in this hour's light, then the clock changes it.
    def current():
        return [n for n, b in enumerate(cards()) if b.get_style_context().has_class("current")]
    kind("place", 15)  # The place of the colour theme in use, KLART's own.
    assert ui.P["pack"] == "sjo" and current() == [0]
    from datetime import datetime
    real = ui.daylight.phase
    cards()[4].clicked()
    assert (ui.P["pack"], ui.P["wallpaper"]) == ("skog", "") and current() == [4]
    assert ui.wallpaper().name == f"skog-{real(datetime.now(), ui.P['light_from'], ui.P['dark_from'])}.webp"
    for phase in ("gryning", "dag", "kvall", "natt"):
        with patch.object(ui.daylight, "phase", return_value=phase):
            app.follow_clock()
        assert ui.P["phase"] == phase and ui.wallpaper().name == f"skog-{phase}.webp"
        assert ui.wallpaper_tint() == ui.wallpapers.colours(ui.wallpaper())[0]
    assert all(b.picture.get_children() for b in cards()), "a wallpaper card without its picture"
    assert settings.open_named("bakgrund")
    wait(lambda: settings.sw.get_vadjustment().get_value() > 0, "scrolled to Bakgrund")
    frame("wallpaper-packs")
    place = settings.sw.get_vadjustment().get_value()
    cards()[3].clicked()
    assert settings.sw.get_vadjustment().get_value() == place, "a click on a card leaves the page where it is"
    assert ui.P["pack"] == "skargard" and current() == [3]
    # Följer färgtemat: KLART's own place now, the theme's after a change of theme, and no pictures here.
    kind("theme", 0)
    assert ui.P["pack"] == "tema" and ui.wallpaper().name.startswith("sjo-")
    kind("place", 15)
    assert ui.P["pack"] == "sjo", "the picture in use stays when it no longer follows the theme"
    kind("flat", 0)
    assert ui.P["flat"] and not settings.pack_note.get_visible()
    kind("picture", 5)
    assert not ui.P["flat"] and ui.P["pack"] == "" and current() == [0]
    cards()[2].clicked()
    assert ui.P["pack"] == "" and ui.wallpaper().name == "natt.jpg" and current() == [2]
    print("PASS wallpaper packs: chosen, changed by the clock, following the colour theme, and left again")
    # Anteckningar and AI are windows of this same process: their text colours follow the desktop too.
    import aiwindow
    import notesapp
    import tempfile
    notebook = Path(tempfile.mkdtemp()) / "Anteckningar"  # Not in HOME: the language probes come after.
    was = {"appearance": ui.P["appearance"], "dark": ui.P["dark"]}
    assert app.change(appearance="light", dark=False)
    note, chat = notesapp.show(app, notebook, []), aiwindow.show(app, [])
    hue = lambda text, tag: text.get_tag_table().lookup(tag).get_property("foreground-rgba").to_string()  # noqa: E731

    def dim(dark):
        colour = Gdk.RGBA()
        colour.parse(palette.colors(dark)["dim"])
        return colour.to_string()
    assert hue(note.text, "marker") == dim(False) and hue(chat.text, "note") == dim(False)
    assert app.change(appearance="dark", dark=True)
    wait(lambda: hue(note.text, "marker") == dim(True) and hue(chat.text, "note") == dim(True),
         "the text in Anteckningar and AI kept its light colours in the dark")
    frame("anteckningar-morkt")
    note.destroy()
    chat.destroy()
    assert app.change(**was)
    print("PASS Anteckningar and AI follow light and dark while they are open")
    assert app.use_wallpaper("")
    assert ui.P["wallpaper"] == ""
    print("PASS wallpaper copy survives the original, WebP, refused broken image, built-in choice and reset")
    # Sök in Inställningar: one field for every section, the rows themselves to change at once.
    def first_text(widget):
        return next(w.get_text() for w in walk(widget) if isinstance(w, Gtk.Label))
    settings.select("System")
    settings.searched("glas")
    shown = [c for c in settings.content.get_children() if c.get_visible() and hasattr(c, "words")]
    assert "Frostat glas" in [first_text(r) for r in shown], [first_text(r) for r in shown]
    assert all("glas" in r.words for r in shown)
    headings = [c.get_text() for c in settings.content.get_children() if c.get_visible() and getattr(c, "section", None)]
    assert headings == ["Fönster"], headings
    frame("installningar-sok")
    # One more letter shows other rows; none is built again (wpctl was asked twice for every letter).
    rows = settings.content.get_children()
    settings.searched("frostat")
    assert settings.content.get_children() == rows and not settings.nothing.get_visible()
    settings.searched("finns inte alls")
    assert settings.nothing.get_visible() and not any(c.get_visible() and hasattr(c, "words") for c in rows)
    settings.searched("vulkan grafik")  # The AI section's rows are found too, without starting Ollama.
    assert any(c.get_visible() and hasattr(c, "words") for c in settings.content.get_children()) or \
        settings.content.get_children()[-1].get_text() == "Ingen inställning heter så."
    settings.searched("")
    assert settings.current == "System"
    # Sök's Färgtema line: Inställningar opens at the heading, in Skrivbord, where the palettes are
    # one list beside the palette in light and in dark, following the row under the pointer.
    assert settings.open_named("färgtema") and settings.current == "Skrivbord"
    order = [c.inner for c in settings.content.get_children() if getattr(c, "inner", None)]
    assert order[:4] == ["Utseende", "Färgtema", "Bakgrund", "Läsläge"], order
    for part in (settings.theme_preview, settings.theme_preview_dark):
        assert part.image.get_pixbuf().get_width() == settingspage.PREVIEW[0] and part.get_parent().get_visible()
    rows = [w for w in walk(settings.content) if isinstance(w, Gtk.Button) and w.get_style_context().has_class("theme-row")]
    assert len(rows) == len(palette.PALETTES) == len(palette.THEMES) + 1, len(rows)
    # In a window this wide the pictures stand beside the long list, not under it.
    wait(lambda: settings.theme_preview.get_allocated_width() > 1, "previews drawn")
    beside = settings.theme_preview.translate_coordinates(rows[0], 0, 0)
    assert beside and beside[0] >= rows[0].get_allocated_width() and beside[1] < 2 * rows[0].get_allocated_height(), \
        (beside, win.get_size())
    assert not [w for w in walk(settings.content) if isinstance(w, Gtk.Label) and w.get_text() == "Utseende och retro"]
    # A palette that is always dark says so, on its row and under its one picture.
    settings.show_theme("kvallsvila")
    assert settings.theme_name.get_text().startswith("Kvällsvila")
    assert not settings.theme_preview.get_parent().get_visible() and settings.theme_preview_dark.caption.get_text() == "Alltid mörkt"
    assert "alltid mörkt" in settings.theme_mood.get_text()
    settings.show_theme(ui.P["theme"])
    # A palette for a feeling says so on its row, and is chosen there like any other.
    lugn = next(row for row in rows if "Lugn" in row.get_accessible().get_name())
    assert any(isinstance(w, Gtk.Label) and "stress" in w.get_text().casefold() for w in walk(lugn)), "no feeling on the row"
    def rebuilt(old):
        """A new colour theme in the windows that are open: the same window, tab and section, the
        same place in it, and the theme in use marked in the list."""
        def marked():
            return [w.get_accessible().get_name() for w in walk(settings.content) if isinstance(w, Gtk.Button)
                    and w.get_style_context().has_class("theme-row") and w.get_style_context().has_class("current")]
        name = palette.THEMES.get(ui.P["theme"], {}).get("name", "KLART")
        wait(lambda: len(marked()) == 1 and name in marked()[0], f"{name} marked in the list")
        assert old in app.get_windows() and old.current() is settings and settings.current == "Skrivbord"
        return old, settings
    assert app.use_pack("tema")
    lugn.clicked()
    wait(lambda: ui.P["theme"] == "lugn", "a feeling picks a palette")
    win, settings = rebuilt(win)
    assert ui.wallpaper().name.startswith("dimma-"), "the picture follows the theme"
    assert settings.wallpaper_kinds.get_active_id() == "theme" and not cards(), "and there is nothing to choose among"
    chosen = [w for w in walk(settings.content) if isinstance(w, Gtk.Button)
              and w.get_style_context().has_class("theme-row") and w.get_style_context().has_class("current")]
    assert len(chosen) == 1 and "Lugn" in chosen[0].get_accessible().get_name()
    assert app.change(theme="kvallsvila")
    win, settings = rebuilt(win)
    assert ui.wallpaper().name.startswith("glod-")
    frame("wallpaper-kvallsvila")
    assert any(w.get_text().startswith("Kvällsvila är alltid mörkt") for w in walk(settings.content) if isinstance(w, Gtk.Label))
    assert app.change(theme="") and app.use_wallpaper("")
    win, settings = rebuilt(win)
    # Chosen from the keyboard, far down the page: the page and the keyboard stay where they were.
    def row_of(name):
        return next(w for w in walk(settings.content) if isinstance(w, Gtk.Button) and w.get_style_context().has_class("theme-row")
                    and name in w.get_accessible().get_name())
    adjustment = settings.sw.get_vadjustment()
    row_of("Skog").grab_focus()
    adjustment.set_value(180)
    row_of("Skog").clicked()
    win, settings = rebuilt(win)
    until = time.monotonic() + 0.3
    wait(lambda: time.monotonic() > until, "the page laid out")
    assert adjustment.get_value() == 180, f"the page moved from 180 to {adjustment.get_value()}"
    assert win.get_focus() is row_of("Skog"), win.get_focus()
    warm = next(w for w in walk(settings.content) if isinstance(w, Gtk.ComboBoxText)
                and w.get_accessible().get_name() == "Varmare färger")
    adjustment.set_value(adjustment.get_upper())
    low = adjustment.get_value()
    warm.set_active_id("off")
    wait(lambda: warm.get_parent() is None, "Läsläge without its rows")
    until = time.monotonic() + 0.3
    wait(lambda: time.monotonic() > until, "the page laid out")
    assert adjustment.get_value() > low / 2, f"a choice moved the page from {low} to {adjustment.get_value()}"
    assert app.change(theme="", warm="auto")
    win, settings = rebuilt(win)
    adjustment.set_value(0)
    print("PASS Färgtema: light and dark first, one list with both previews, a feeling picks openly")
    assert not settings.open_named("finns inte") and settings.current == "Skrivbord"
    # Sök's Datorns hälsa: its section and heading are named, so only that section is built.
    built, build = [], type(settings).build
    with patch.object(type(settings), "build", lambda page, title: (built.append(title), build(page, title))):
        assert settings.open_named("system", "datorns halsa") and settings.current == "System"
    assert built == ["System"], built
    # What belongs to a window is in Fönster, and the keys only in Kortkommandon.
    settings.select("Fönster")
    order = [c.inner for c in settings.content.get_children() if getattr(c, "inner", None)]
    assert order == ["Alt + Tab", "Fönstrens yta", "Anteckningar och AI", "Kortkommandon"], order
    settings.select("Skrivbord")
    settings.select("System")
    # Changed from the standard: a quiet dot and Återställ on the same line.
    assert app.change(app_theme=False)
    settings.select("Skrivbord")
    row = next(c for c in settings.content.get_children() if getattr(c, "changed", None) == "app_theme")
    assert any(isinstance(w, Gtk.Label) and w.get_style_context().has_class("changed") for w in walk(row))
    frame("installningar-andrat")
    next(b for b in walk(row) if isinstance(b, Gtk.Button) and b.get_label() == "Återställ").clicked()
    wait(lambda: ui.P["app_theme"] is True, "Återställ")
    wait(lambda: not any(getattr(c, "changed", None) == "app_theme" for c in settings.content.get_children()), "the dot goes")
    print("PASS Inställningar: Sök in every section, changed values marked with Återställ")
    # The language is the computer's: first in System, not among the desktop's looks.
    def language_choices():
        return [w for w in walk(settings.content) if isinstance(w, Gtk.ComboBoxText)
                and w.get_accessible().get_name() == "Språk"]
    settings.select("Skrivbord")
    assert not language_choices(), "the language is still under Skrivbord"
    settings.select("System")
    assert len(language_choices()) == 1, "no language under System"
    print("PASS Språk under System")
    open_windows, tab = app.get_windows(), win.tabs.get_current_page()
    assert app.change(language="en")
    wait(lambda: any(w.get_title() and "Explorer" in w.get_title() for w in app.get_windows()), "English windows")
    assert app.get_windows() == open_windows, "a new language opened a new window"
    assert win.tabs.get_current_page() == tab and win.current().current == "System", "the language is chosen in System"
    assert win.plus.get_tooltip_text().startswith("New tab")
    english = next(w for w in app.get_windows() if isinstance(w, explorer.Explorer))
    english.page("apps")
    assert english.current().links["all"].get_accessible().get_name() == "All programs"
    english.page("files", HOME)
    assert english.current().links[HOME].get_accessible().get_name() == "Home"
    frame("english")
    assert app.change(language="sv")
    wait(lambda: any(w.get_title() and "Utforskaren" in w.get_title() for w in app.get_windows()), "Swedish windows")
    print("PASS English and back, in the same windows with their tabs")
    # Kortkommandon: at the foot of every side panel, a tab beside the others, every section in it.
    import shortcuts
    swedish = next(w for w in app.get_windows() if isinstance(w, explorer.Explorer))
    swedish.page("files", HOME)
    foot = [b for b in walk(swedish.current().sidebar) if isinstance(b, Gtk.Button)
            and b.get_accessible().get_name() == "Kortkommandon"]
    assert len(foot) == 1, "Kortkommandon at the foot of the side panel"
    tabs = swedish.tabs.get_n_pages()
    shared = any(p.kind in explorer.SHARED for p in swedish.tabs.get_children())
    foot[0].clicked()
    keys = swedish.current()
    assert keys.kind == "keys" and swedish.tabs.get_n_pages() == tabs + (0 if shared else 1), \
        "a tab in the same window: the shared one, or a new one"
    assert list(keys.links) == [title for title, _rows in shortcuts.sections()]

    def caps():
        return [w.get_text() for w in walk(keys) if isinstance(w, Gtk.Label) and w.get_style_context().has_class("keycap")]
    assert "Super + F1" in caps() and "Super + Mellanslag" in caps() and len(caps()) < 20, caps()
    side = [b.get_accessible().get_name() for b in walk(keys.sidebar) if isinstance(b, Gtk.Button)]
    assert side[:2] == ["Hem", "Skrivbordet"] and "Terminal" in side, side
    frame("kortkommandon")
    for title, rows in shortcuts.sections():  # One section at a time, and none too long to take in.
        keys.links[title].clicked()
        assert sorted(caps()) == sorted(key for key, _what in rows) and len(rows) <= 20, (title, caps())
    keys.finder.type("flik")
    wait(lambda: "Ctrl + Shift + T" in caps() and "Ctrl + T" in caps(), "what is typed is found in every program")
    assert "Super + F1" not in caps()
    frame("kortkommandon-sok")
    keys.search.set_text("finns inte")
    wait(lambda: not caps(), "nothing by that name")
    keys.links["Terminal"].clicked()
    assert "Ctrl + klick" in caps() and not keys.search.get_text()
    assert swedish.page("keys") is keys, "Super + F1 again shows the same tab"
    swedish.close_page(keys)
    print("PASS Kortkommandon: side panel foot, own tab, one section at a time, a search in all of them")
    # klart-spela's message: heading, the command in its own row that copies, and Installera.
    import gamemessage
    import retro
    with patch.object(gamemessage, "installable", return_value=True):
        note = gamemessage.GameMessage(retro.Missing("VICE spelar spelen.", "Commodore 64 behöver VICE",
                                                     "sudo apt install vice", "vice"))
    # What it is in one sentence, Installera, and a quiet Inte nu beside it (KLART LUFT, next level).
    assert note.install_button is not None and note.install_button.get_label() == "Installera"
    assert note.code_hint is None and note.close_button.get_visible() and note.close_button.get_label() == "Inte nu"
    assert note.lead.get_text().startswith("VICE spelar spelen.")
    assert note.install_button.has_focus() or note.install_button.has_default()
    # No title row of its own (the heading says what is missing): only ×, no Minimera or Maximera.
    bar = note.get_titlebar()
    assert isinstance(bar, Gtk.HeaderBar) and bar.get_style_context().has_class("quiet"), bar
    assert bar.get_decoration_layout() == ":close" and bar.get_show_close_button()
    assert not [w for w in walk(bar) if isinstance(w, Gtk.Label) and w.get_text()], "no title text"
    assert note.get_title() == "Spel", "the title stays for Alt + Tab"
    note.destroy()
    with patch.object(gamemessage, "installable", return_value=False):
        note = gamemessage.GameMessage(retro.Missing("VICE spelar spelen.", "Commodore 64 behöver VICE",
                                                     "sudo apt install vice", "vice"))
    assert note.install_button is None and note.code_hint.get_text() == "Kopiera"
    note.use_code()
    assert note.code_hint.get_text() == "Kopierat"
    note.destroy()
    with patch.object(gamemessage, "installable", return_value=False):
        note = gamemessage.GameMessage(retro.Missing("Lägg filerna här.", "Commodore 64 behöver ROM-filer",
                                                     "~/.local/share/vice/C64", folder=HOME / "c64roms"))
    assert note.install_button is None and note.code_hint.get_text() == "Öppna mappen"
    note.destroy()
    print("PASS game message with its own command row and Installera")
    # Radera för alltid: no title row and no window buttons at all; Avbryt and Esc close it.
    import widgets
    seen = {}

    def answer(dialog):
        bar = dialog.get_titlebar()
        seen.update(quiet=isinstance(bar, Gtk.HeaderBar) and bar.get_style_context().has_class("quiet"),
                    close=bar.get_show_close_button(), title=dialog.get_title())
        return Gtk.ResponseType.CANCEL
    with patch.object(Gtk.Dialog, "run", answer):
        assert widgets.confirm(None, "Radera x för alltid?", "Det går inte att ångra.", "Radera för alltid") is False
    assert seen == {"quiet": True, "close": False, "title": "Radera för alltid"}, seen
    print("PASS Radera för alltid without a title row or window buttons")
    # Papperskorg is one of the places: the same side panel as a folder, with Papperskorg marked.
    swedish = next(w for w in app.get_windows() if isinstance(w, explorer.Explorer))  # Rebuilt above.
    bin_page = swedish.page("trash")
    until = time.monotonic() + 0.4
    wait(lambda: time.monotonic() > until, "trash page")
    rows = [w for w in walk(bin_page.sidebar) if isinstance(w, Gtk.Button)]
    names = [w.get_accessible().get_name() for w in rows]
    assert names[:2] == ["Hem", "Dokument"] and "Inställningar" in names, names
    marked = [w.get_accessible().get_name() for w in rows if w.get_style_context().has_class("current")]
    assert marked == ["Papperskorg"], marked
    assert bin_page.sidebar.get_visible() and not bin_page.home_button.get_visible()
    # Enter Återställ · Delete Radera för alltid only while something is marked for them.
    chosen = bin_page.tree.get_selection().count_selected_rows()
    assert bin_page.marked.get_visible() == (chosen > 0), (chosen, bin_page.marked.get_visible())
    kept = bin_page.items
    bin_page.loaded([])
    assert not bin_page.marked.get_visible() and bin_page.stack.get_visible_child_name() == "empty"
    bin_page.loaded(kept)
    pictures = next(w for w in rows if w.get_accessible().get_name() == "Bilder")
    pictures.clicked()
    import widgets
    target = dict(widgets.places())["Bilder"]  # The folder on disk, whatever it is called there.
    wait(lambda: swedish.current().kind == "files" and swedish.current().history.path == target, "Bilder from the trash")
    print("PASS Papperskorg with the folders' side panel, and a place opens in the folder tab")
    # The desktop: KLART draws the background, and a right-click on it opens the desktop's menu.
    ran = []

    def rss(pid="self"):
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) // 1024
        return 0
    before = rss()
    desktop = ui.Backdrop(ran.append)
    assert desktop.screens, "no background surface"
    surface = next(iter(desktop.screens.values()))
    until = time.monotonic() + 0.3
    wait(lambda: time.monotonic() > until and surface.get_mapped(), "the background was not shown")
    assert not desktop.click(surface, Mock(button=Gdk.BUTTON_PRIMARY)), "a left click on the desktop opened something"
    found = subprocess.run(["pgrep", "-x", "swaybg"], capture_output=True, text=True).stdout.split()
    print(f"METRIC background: KLART {rss() - before} MiB more in the desktop, swaybg {rss(found[0]) if found else 0} MiB",
          flush=True)
    menu = desktop.menu(surface)
    labels = [item.get_label() for item in menu.get_children() if isinstance(item, Gtk.MenuItem) and item.get_label()]
    import backdrop
    assert labels == [title for title, _c in (e for e in backdrop.MENU if e)], labels
    frame("skrivbordsmeny")
    assert menu.get_visible(), "the desktop's menu did not open"
    settings_item = next(item for item in menu.get_children() if item.get_label() == "Inställningar")
    settings_item.activate()
    assert ran == [("klart", "settings")], ran
    menu.destroy()
    for surface in desktop.screens.values():
        surface.destroy()
    print("PASS right-click on the desktop: Sök, Program, Inställningar and the rest, and nothing on a left click")
    for window in list(app.get_windows()):
        window.destroy()
    assert not errors, errors
    print("PASS independent tabs, navigation, copy, conflict, rename, mkdir, search, settings, style and apps")


with messages(side_effect=lambda _, text, *args: errors.append(text)):
    check()
app.release()
