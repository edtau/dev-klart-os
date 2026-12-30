"""The settings tab. Every switch writes through Session.change, so all windows follow."""
from datetime import datetime
from pathlib import Path
import shutil
import subprocess

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, HERE, HOME, P, Column, HeaderSearch, add, box, button, label, launch, mark, message, scroll, side_panel, wallpaper
from gi.repository import Gtk, GLib, GdkPixbuf, Pango
import aisettings
import catalog
import healthsettings
import icons
import palette
import sound
import termopts
import daylight
import design
import lang
import findex
import wallpapers
from model import DEFAULTS, FOLDERS, SCALES, memory_snapshot, security_status

# The two previews in Färgtema, light above dark, beside the list in a window 900 wide.
PREVIEW = (220, 138)
SECTIONS = ("Skrivbord", "Fönster", "Filer", "Program", "AI", "Bildskärm", "Ljud", "Nätverk", "System")
SEARCH = "Sök"  # Not a section: every section's rows that match what is typed.


def version():
    """The installed klart-desktop, as KLART's own version text: 0.5.0~alpha20 -> 0.5 · Alfa 20,
    and a build from main with its number, 0.5.0~alpha20+b264 -> 0.5 · Alfa 20 · bygge 264, so an
    update shows."""
    import health
    import re
    raw = health._run(subprocess.run, ["dpkg-query", "-W", "-f=${Version}", "klart-desktop"]).strip()
    if not raw:
        try:
            raw = (HERE.parent / "packaging/VERSION").read_text().strip()
        except OSError:
            return "?"
    match = re.match(r"(\d+)\.(\d+)(?:\.\d+)?~alpha(\d+)(?:\+b(\d+))?", raw)
    if not match:
        return raw
    if match[4]:
        return T("{major}.{minor} · Alfa {n} · bygge {build}", major=match[1], minor=match[2], n=match[3], build=match[4])
    return T("{major}.{minor} · Alfa {n}", major=match[1], minor=match[2], n=match[3])


_PICTURES = {}


def gallery_picture(path):
    """The small picture of a built-in background. Made once per session: decoding the full-size
    pictures took most of the time Inställningar needed to open, every time it opened."""
    try:
        key = (str(path), path.stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _PICTURES:
        try:
            _PICTURES[key] = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 96, 54, True)
        except GLib.Error:
            _PICTURES[key] = None
    return _PICTURES[key]


class Settings(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win = win
        self.query, self.searching, self.subsection, self.chosen = "", False, "", "Skrivbord"
        # Ctrl + F: one field for every section. "glas" shows Frostat glas and Låt bakgrunden färga fönstren.
        # It sits in Utforskaren's combined header, behind its symbol until it is used (KLART LUFT 2.0).
        self.finder = HeaderSearch("Sök inställning", "Sök inställning")
        self.search = self.finder.entry
        self.search.connect("search-changed", lambda entry: self.searched(entry.get_text()))
        self.search.connect("stop-search", lambda entry: (entry.set_text(""), self.finder.close(),
                                                          self.sw.grab_focus()))
        # A narrow window has no side panel and no extra row either: Hem goes to the left of the
        # header and the sections take the middle, where the name stands when there is room.
        self.home_button = button("Hem", win.home, icon="home")
        self.home_button.set_no_show_all(True)
        self.sections = Gtk.ComboBoxText()
        self.sections.get_accessible().set_name(T("Inställningskategori"))
        self.place = Gtk.Stack(hhomogeneous=False)
        title = box(space=6)
        add(title, label("Inställningar", "title", limit=24))
        add(title, label("·  " + T("Utforskaren"), "app-name", limit=16, raw=True))
        self.place.add_named(title, "title")
        self.place.add_named(self.sections, "sections")
        self.header = (self.home_button, self.place, self.finder)
        body = add(self, box(), True)
        side = box(True, cls="side")
        self.sidebar = add(body, side_panel(side, win=win))
        add(side, button("Hem", win.home, side=True, icon="home"))
        add(side, Gtk.Separator())
        self.links = {}
        for title in SECTIONS:
            self.sections.append(title, T(title))
            self.links[title] = add(side, button(title, lambda name=title: self.select(name), side=True))
        self.sections.connect("changed", self.pick)
        self.connect("size-allocate", self.layout_controls)
        self.content = box(True, space=7)
        self.content.set_border_width(design.CONTENT)
        self.sw = add(body, scroll(Column(self.content), Gtk.PolicyType.AUTOMATIC), True)
        self.select("Skrivbord")
        self.fresh = True

    def shown(self):
        """The tab is in front. What it shows may have changed meanwhile, in another window or by the
        clock, so it is built again; but not the first time, when it was built a moment ago."""
        if not self.fresh:
            self.select(self.current)
        self.fresh = False

    def layout_controls(self, _, area):
        narrow = area.width < 540
        if self.sidebar.get_visible() == narrow or self.home_button.get_visible() != narrow:
            self.sidebar.set_visible(not narrow)
            self.home_button.set_visible(narrow)
            self.place.set_visible_child_name("sections" if narrow else "title")
            GLib.idle_add(self.queue_resize)

    def pick(self, combo):
        name = combo.get_active_id()
        if name and name != self.current:
            self.select(name)

    def row(self, title, widget, key=None):
        """One setting. With its preference key, a value changed from the standard gets a quiet dot
        and Återställ on the same line."""
        row = add(self.content, box(space=10, cls="setting"))
        text = add(row, label(title), True)
        text.set_line_wrap(True)
        text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        text.set_max_width_chars(34)
        widget.set_valign(Gtk.Align.CENTER)
        if key is not None and P[key] != DEFAULTS[key]:
            dot = add(row, label("●", "changed", raw=True))
            dot.set_tooltip_text(T("Ändrat från standard"))
            dot.get_accessible().set_name(T("Ändrat från standard"))
            reset = add(row, mark(button("Återställ", lambda: self.reset(key)), "reset"))
            reset.get_accessible().set_name(T("Återställ") + " " + T(title))
            row.changed = key
        add(row, widget)
        shown = widget.get_text() if isinstance(widget, Gtk.Label) else ""
        row.words = " ".join((T(title), shown, T(self.subsection) if self.subsection else "",
                              T(self.building))).casefold()
        return row

    def reset(self, key):
        if self.win.app.change(**{key: DEFAULTS[key]}):
            GLib.idle_add(self.select, self.current)

    def section(self, name):
        self.subsection = name
        heading = add(self.content, label(name, "section"))
        heading.inner = name  # The Swedish heading, for open_named in any language.

    def link_row(self, title, action):
        """A setting that opens something: the whole row is the button, with a quiet › at its end,
        instead of a row with an Öppna button (KLART LUGNT: as few buttons as can be)."""
        item = add(self.content, mark(Gtk.Button(), "link-row"))
        inner = box(space=10)
        text = add(inner, label(title), True)
        text.set_line_wrap(True)
        text.set_max_width_chars(34)
        add(inner, label("›", "chevron", raw=True))
        item.add(inner)
        item.get_accessible().set_name(T(title))
        item.connect("clicked", lambda *_: action())
        item.words = " ".join((T(title), T(self.subsection) if self.subsection else "",
                               T(self.building))).casefold()
        return item

    def sound_levels(self):
        """Volume and microphone right here, the commonest change, so the system tool is only for
        the details. Read once when the page opens; a slider sets the level a moment after it
        stops moving, so a drag is a few wpctl calls, not one per pixel. No PipeWire, no sliders."""
        found = False
        for device, name, off in ((sound.SINK, "Volym", "Ljud av"), (sound.SOURCE, "Mikrofon", "Mikrofon av")):
            now = sound.read(device)
            if now is None:
                continue
            found = True
            level = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, sound.STEP)
            level.set_value(now[0])
            level.set_draw_value(False)
            level.set_size_request(220, -1)
            level.get_accessible().set_name(T(name))
            level.connect("value-changed", lambda w, d=device: self.later_level(d, w.get_value()))
            self.row(name, level)
            muted = Gtk.Switch(active=now[1])
            muted.get_accessible().set_name(T(off))
            muted.connect("state-set", lambda _s, value, d=device: self.mute(d, value))
            self.row(off, muted)
        if not found:
            self.note("Ljudet kunde inte läsas här. Volymen ställs in i systemverktyget nedan.")

    def mute(self, device, value):
        sound.set_mute(device, value)
        return False  # The switch shows the new state either way; the next read tells the truth.

    def later_level(self, device, value):
        pending = getattr(self, "_levels", None)
        if pending is None:
            pending = self._levels = {}
        if device not in pending:
            GLib.timeout_add(120, self.apply_level, device)
        pending[device] = value

    def apply_level(self, device):
        sound.set_volume(device, round(self._levels.pop(device)))
        return False

    def app_row(self, name, command, *args):
        """A row that opens a program. One of Debian's raw system tools says so quietly, before the
        ›, so it is no surprise that it looks and speaks differently (catalog.SYSTEM_TOOLS)."""
        item = self.link_row(name, lambda: launch(self.win, command, *args))
        if catalog.system_tool((command, *args)):
            inner = item.get_child()
            tag = label(T("Systemverktyg"), "small", raw=True)
            inner.pack_start(tag, False, False, 0)
            inner.reorder_child(tag, len(inner.get_children()) - 2)
            item.words += " " + T("Systemverktyg").casefold()
        return item

    def theme_picker(self):
        """KLART LUFT 2.0: the palettes as one simple list to the left, and the one under the pointer
        or the keyboard to the right as it looks in light and in dark, so a palette can be looked at
        before it is chosen; a click or Enter chooses it. In a narrow window the previews go under
        the list."""
        picker = add(self.content, mark(Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False,
                                                     min_children_per_line=1, max_children_per_line=2,
                                                     column_spacing=2 * design.SPACE, row_spacing=design.VSPACE),
                                        "theme-picker"))
        # One list, every palette once (palette.PALETTES): no groups that overlap.
        listing = box(True)
        for key in palette.PALETTES:
            add(listing, self.theme_button(key))
        # The palette as it looks in light and in dark, so the choice of palette and the choice of
        # light or dark (Utseende, above) can be seen apart.
        shown = box(True, 6)
        shown.set_valign(Gtk.Align.START)
        # Light above dark, in a column beside the list (under it in a narrow window): the list is
        # long, so the pictures stay in view beside it in a window 900 wide.
        pair = add(shown, Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                      min_children_per_line=1, max_children_per_line=1,
                                      row_spacing=design.VSPACE // 2))
        self.theme_preview, self.theme_preview_dark = box(True, 4), box(True, 4)
        pair.set_halign(Gtk.Align.START)
        for part, side in ((self.theme_preview, "Ljust"), (self.theme_preview_dark, "Mörkt")):
            part.image = add(part, Gtk.Image(halign=Gtk.Align.START))
            part.caption = add(part, label(side, "small"))  # Under the picture's left edge.
            part.set_halign(Gtk.Align.START)
            pair.add(part)
            part.get_parent().set_can_focus(False)
        self.theme_name = add(shown, label("", "theme-name", raw=True))
        self.theme_mood = add(shown, label("", "small", raw=True))
        for child in (listing, shown):
            picker.add(child)
            child.get_parent().set_can_focus(False)
        self.show_theme(P["theme"])

    def show_theme(self, key):
        """The previews in light and dark, the name and what the theme is for. A theme that is
        always dark shows one picture and says so."""
        theme = palette.THEMES.get(key, {})
        always = palette.dark_only(key)
        for part, dark in ((self.theme_preview, False), (self.theme_preview_dark, True)):
            picture = icons.render_svg(palette.preview_large_svg(key, dark, *PREVIEW), PREVIEW)
            if picture is not None:
                part.image.set_from_pixbuf(picture)
            # The picture's place in the row, shown or not; show_all() on the page leaves it be.
            part.show_all()
            part.get_parent().set_no_show_all(True)
            part.get_parent().set_visible(dark or not always)
            part.caption.set_text(T("Alltid mörkt") if always else T("Mörkt" if dark else "Ljust"))
        self.theme_name.set_text(T(theme.get("name", "KLART")) + ("  ✓" if key == P["theme"] else ""))
        self.theme_mood.set_text(self.theme_tag(key))
        return False

    def theme_tag(self, key):
        """What a palette is for, and Alltid mörkt where light and dark is not the person's choice."""
        theme = palette.THEMES.get(key, {})
        return "  ·  ".join(filter(None, (T(theme.get("mood", "")) if theme.get("mood") else "",
                                           T("alltid mörkt") if palette.dark_only(key) else "")))

    def mood_choice(self):
        """Förslag efter hur du mår: a feeling picks one of the palettes in the list above, openly;
        it is the same choice as clicking it, and the list shows it chosen."""
        widget = Gtk.ComboBoxText()
        for cell in widget.get_cells():  # Narrow windows must not scroll sideways.
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            cell.set_property("width-chars", 16)
        widget.get_accessible().set_name(T("Efter hur du mår"))
        widget.append("", T("Välj en känsla …"))
        for key in palette.MOODS:
            widget.append(key, T(palette.THEMES[key]["mood"]) + "  →  " + T(palette.THEMES[key]["name"]))
        widget.set_active_id(P["theme"] if P["theme"] in palette.MOODS else "")
        widget.connect("changed", lambda w: w.get_active_id() and w.get_active_id() != P["theme"]
                       and self.win.app.change(theme=w.get_active_id()))
        self.row("Efter hur du mår", widget).words += " " + " ".join(
            T(palette.THEMES[k]["mood"]) for k in palette.MOODS).casefold()
        return widget

    def theme_button(self, key):
        """One theme in the list: its name, and what it is for in quieter type for the themes made
        for a feeling. The current one is tinted with a thin accent line, as in the side panels."""
        theme = palette.THEMES.get(key, {})
        name, mood = theme.get("name", "KLART"), self.theme_tag(key)
        pick = mark(Gtk.Button(), "theme-row")
        pick.get_accessible().set_name(" ".join(filter(None, (T("Färgtema"), T(name), mood))))
        inner = box(space=10)
        add(inner, label(T(name) + ("  ✓" if key == P["theme"] else ""), raw=True))
        if mood:
            add(inner, label(mood, "small", raw=True))
        pick.add(inner)
        if key == P["theme"]:
            mark(pick, "current")
        for signal in ("enter-notify-event", "focus-in-event"):
            pick.connect(signal, lambda *_a, k=key: self.show_theme(k))
        for signal in ("leave-notify-event", "focus-out-event"):
            pick.connect(signal, lambda *_a: self.show_theme(P["theme"]))
        pick.connect("clicked", lambda _b, k=key: k != P["theme"] and self.win.app.change(theme=k))
        return pick

    def toggle(self, text, key, note=None):
        """A switch for one setting, with what it does in a quiet line under it."""
        widget = Gtk.Switch(active=P[key])
        widget.get_accessible().set_name(T(text))
        widget.connect("state-set", lambda s, value: not self.win.app.change(**{key:value}))
        row = self.row(text, widget, key)
        if note:
            row.words += " " + T(note).casefold()
            self.note(note, 60).set_margin_top(-4)
        return widget

    def note(self, text, width=52, **fields):
        """A quiet line of explanation under a row or a heading."""
        shown = add(self.content, label(T(text, **fields), "small", raw=True))
        shown.set_line_wrap(True)
        shown.set_max_width_chars(width)
        return shown

    def choice(self, text, key, options):
        """A drop-down for one setting. options: (value, label) pairs."""
        widget = Gtk.ComboBoxText()
        widget.get_accessible().set_name(T(text))
        for value, title in options:
            widget.append(str(value), T(title))
        widget.set_active_id(str(P[key]))
        kind = type(P[key])
        widget.connect("changed", lambda w: self.win.app.change(**{key: kind(w.get_active_id())})
                       and GLib.idle_add(self.select, self.current))
        self.row(text, widget, key)
        return widget

    # ------------------------------------------------------------------ Sök
    def find(self):
        self.finder.open()

    def searched(self, text):
        self.query = text.strip()
        self.select(SEARCH if self.query else self.chosen)

    def build_search(self):
        """Every section's rows, then only those whose words match; the sections' names above."""
        add(self.content, label(T("Sökning: {query}", query=self.query), "title", raw=True))
        self.searching = True
        try:
            for title in SECTIONS:
                heading = add(self.content, label(title, "section"))
                heading.section = title
                self.building, self.subsection = title, ""
                self.build(title)
        finally:
            self.searching = False

    def filter_rows(self):
        words = self.query.casefold().split()
        heading, any_shown, found = None, False, 0
        for child in self.content.get_children()[1:]:
            if getattr(child, "section", None):
                if heading is not None:
                    heading.set_visible(any_shown)
                heading, any_shown = child, False
                continue
            shown = hasattr(child, "words") and all(word in child.words for word in words)
            child.set_visible(shown)
            any_shown |= shown
            found += shown
        if heading is not None:
            heading.set_visible(any_shown)
        if not found:
            add(self.content, label(T("Ingen inställning heter så."), "small", raw=True)).show()
        return found

    def open_named(self, name):
        """A section by name, also typed without å, ä and ö: "klart settings natverk". Or a heading
        inside one, scrolled to the top: "klart settings fargtema" (Sök: stress, sömn …)."""
        def plain(text):
            return text.casefold().translate(str.maketrans("åäö", "aao"))
        for title in self.links:
            if plain(title) == plain(name):
                self.select(title)
                return True
        before = self.chosen
        for title in SECTIONS:
            self.select(title)
            for child in self.content.get_children():
                if plain(getattr(child, "inner", None) or "\0") == plain(name):
                    GLib.idle_add(self.scroll_to, child, 20)
                    return True
        self.select(before)  # Nothing by that name: back where it was.
        return False

    def scroll_to(self, child, tries):
        """Once the page has its size: child at the top, with a little air above it."""
        place = child.translate_coordinates(self.content, 0, 0)
        if (place is None or child.get_allocated_height() <= 1) and tries:
            GLib.timeout_add(25, self.scroll_to, child, tries - 1)
            return False
        if place is not None:
            self.sw.get_vadjustment().set_value(max(0, place[1] - 12))
        return False

    def again(self, place=None, tries=20):
        """The same page built anew after a choice that changes other rows, at the same place in it."""
        adjustment = self.sw.get_vadjustment()
        if place is None:
            place = adjustment.get_value()
            self.select(self.current)
        if adjustment.get_upper() - adjustment.get_page_size() < place and tries:
            GLib.timeout_add(25, self.again, place, tries - 1)  # Until the page has its height.
        else:
            adjustment.set_value(place)
        return False

    def select(self, title):
        if title != SEARCH:
            self.chosen = title
            if self.search.get_text():
                self.query = ""
                self.search.set_text("")  # Runs searched(""), which selects title again.
                return
        self.current = title
        self.sections.set_active_id(title if title != SEARCH else None)
        for key, btn in self.links.items():
            mark(btn, "current", key == title)
        for w in self.content.get_children():
            w.destroy()
        if title == SEARCH:
            self.build_search()
        else:
            add(self.content, label(title, "title"))
            self.building, self.subsection = title, ""
            self.build(title)
        self.content.show_all()
        if title == SEARCH:
            self.filter_rows()
        self.sw.get_vadjustment().set_value(0)

    def build(self, title):
        """One section's rows. Sök builds them all, in order, to find among them."""
        section, app = self.section, self.app_row
        if title == "Skrivbord":
            # Three choices kept apart (KLART LUFT): light or dark first, then the palette, shown in
            # both, then the picture behind the windows and what the windows take from it.
            section("Utseende")
            self.choice("Ljust och mörkt", "appearance",
                        (("auto", "Efter klockan"), ("light", "Alltid ljust"), ("dark", "Alltid mörkt")))
            if palette.dark_only(P["theme"]):
                # Said where the choice is, never overridden in silence.
                self.note("{name} är alltid mörkt. Valet här gäller när du byter färgtema.",
                          name=T(palette.THEMES[P["theme"]]["name"]))
            clock = [(f"{h:02d}:{m:02d}", lang.clock(h, m)) for h in range(24) for m in (0, 30)]
            if P["appearance"] == "auto":
                self.choice("Ljust från", "light_from", clock)
                self.choice("Mörkt från", "dark_from", clock)
                when = add(self.content, label(daylight.describe(P, datetime.now()), "small"))
                when.set_line_wrap(True)
            section("Färgtema")
            self.theme_picker()
            self.mood_choice()
            self.note("Förslagen bygger på forskning om färg och känslor. Effekterna är små och kommer mest av "
                      "ljushet och färgstyrka, så välj det som känns bra. Systemets egna fönster byter tema "
                      "direkt, andra program när de startas om.")
            section("Bakgrund")
            self.wallpaper_choice()
            plain = self.toggle("Enfärgad bakgrund", "flat", "En lugn färg ur färgtemat i stället för en bild.")
            plain.connect("notify::state", lambda *_a: GLib.idle_add(self.again))  # The marks, and Fönstrens yta.
            # What the windows take from the picture: only from a picture, and the glass only where
            # Wayfire can blur behind the window.
            section("Fönstrens yta")
            tint = self.toggle("Låt bakgrunden färga fönstren", "tint",
                               "Fönstren får en svag ton av bildens färger. Texten behåller sin kontrast."
                               if not P["flat"] else "Gäller bara med en bild som bakgrund.")
            tint.set_sensitive(not P["flat"])
            self.toggle("Frostat glas", "glass", "Bilden syns suddigt bakom fönstren. Bara i Wayfire, och det "
                        "kostar lite mer grafik. Texten ligger alltid på en yta som håller kontrasten.")
            self.toggle("Genomskinlig terminal", "terminal_glass",
                        "Terminalen släpper igenom en aning av det som ligger bakom.")
            section("Läsläge")
            self.choice("Varmare färger", "warm", (("auto", "När det är mörkt"), ("on", "Alltid"), ("off", "Av")))
            if P["warm"] != "off":
                self.choice("Värme", "warm_k", ((5000, "Lätt"), (4500, "Lagom"), (4000, "Varm"), (3400, "Mycket varm")))
            note = add(self.content, label("Läsläget tonar skärmen gulare så att den blir lugnare för ögonen på "
                                           "kvällen. Systemets egna fönster byter mellan ljust och mörkt direkt, "
                                           "andra program när de startas om.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(52)
            section("Rörelse")
            self.toggle("Animationer", "motion")
            section("Alt + Tab")
            self.toggle("Visa bilder av fönstren", "thumbs")
            self.toggle("Visa fönstertitlar", "titles")
            private = P["private_apps"]
            for app in private:
                show = button("Visa bild", lambda a=app: self.private(a))
                show.get_accessible().set_name(T("Visa bild för") + " " + app)
                self.row(T("Aldrig bild: {app}", app=app), show)
            note = add(self.content, label("Bilderna finns bara i arbetsminnet och raderas när sessionen låses. "
                                          "Program på listan visar bara titel.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
        elif title == "Fönster":
            note = add(self.content, label("Fönstren öppnas i sin egen storlek. Alt + Tab visar bilder av alla "
                                          "fönster. Super och en siffra går direkt till ett fönster, numrerat "
                                          "i den ordning fönstren öppnades.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            section("Anteckningar och AI")
            self.toggle("Som egna program", "separate", "De startar då var för sig, en aning långsammare, och ett "
                        "fel i skrivbordet når dem aldrig.")
            import restore
            import xdg
            if not P["separate"] and restore.isolated(xdg.state()):
                self.note("Skrivbordet stannade av ett fel med något av dem öppet, så de öppnas som egna "
                          "program tills KLART uppdateras.", 60)
            section("Kortkommandon")
            for name, keys in (("Byt fönster", "Alt + Tab"), ("Bakåt", "Alt + Shift + Tab"),
                               ("Fönster 1–9", "Super + 1–9"), ("Minimera", "Super + M"),
                               ("Helskärm", "Super + F"), ("Fyll skärmen / återställ", "Super + ↑ / ↓"),
                               ("Halva skärmen", "Super + ← / →"), ("Stäng", "Alt + F4")):
                self.row(name, label(keys, "accent"))
        elif title == "Filer":
            self.toggle("Visa dolda filer", "hidden")
            self.toggle("Kompakta rader", "compact")
            self.row("Hemmapp", label(str(HOME), "small", 22))
            self.link_row("Papperskorg", lambda: self.win.link("trash"))
            section("Sök med Super + Mellanslag")
            self.toggle("Sök efter filnamn", "index_files")
            folders = P["index_folders"]
            for folder in folders:
                drop = button("Ta bort", lambda f=folder: self.drop_folder(f))
                drop.get_accessible().set_name(T("Ta bort") + " " + folder)
                self.row(folder, drop)
            if not folders:
                self.row("Söker i", label("Hela hemmappen", "small"))
            self.row("Fler mappar" if folders else "Bara vissa mappar",
                     button("Lägg till …" if folders else "Välj …", self.add_folder))
            # The index follows the folders by itself while the desktop runs: a status, no button.
            self.index_label = label("", "small")
            self.index_label.set_line_wrap(True)
            self.index_label.set_max_width_chars(44)
            self.index_label.set_xalign(1)
            self.row("Filindex", self.index_label)
            note = add(self.content, label("Bara filnamn sparas, aldrig innehåll. Dolda mappar, länkar, "
                                          "node_modules och __pycache__ hoppas över.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            self.index_status()
        elif title == "Program":
            self.toggle("Samma färger i andra program", "app_theme")
            note = add(self.content, label("Starta om programmet efter ett temabyte. "
                                          "Välj ljust eller mörkt läge under Skrivbord.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            # The programs themselves are in Program, sorted by what they are for: not listed twice.
            self.link_row("Alla program, i kategorier", lambda: self.win.link("apps"))
        elif title == "Bildskärm":
            # KLART's own rows through wlr-randr (screensettings.py); GDK's sizes where it cannot read.
            import screensettings
            own = not self.searching and screensettings.fill(self)
            display = self.get_display()
            for n in range(0 if own else display.get_n_monitors()):
                mon = display.get_monitor(n)
                geo = mon.get_geometry()
                # GDK says "Unknown" for a screen that does not tell its name: then simply Skärm.
                model = mon.get_model()
                self.row(model if model and model != "Unknown" else "Skärm", label(f"{geo.width} × {geo.height}"))
            if own and len(self.screens.outputs) > 1:
                return  # Each screen has its own scale above.
            scale = Gtk.ComboBoxText()
            for percent in SCALES:
                scale.append(str(percent), T("Automatisk") if not percent else f"{percent} %")
            scale.set_active_id(str(P["scale"]))
            scale.connect("changed", lambda combo: self.win.app.change(scale=int(combo.get_active_id())))
            scale.get_accessible().set_name(T("Skala"))
            self.row("Skala", scale)
            note = add(self.content, label("Automatisk räknar ut skalan från skärmens storlek. En inbyggd "
                                          "skärm får tätare bild än en fristående.", "small"))
            note.set_line_wrap(True)
            note.set_max_width_chars(46)
            if not own:
                app("Placering och upplösning", "wdisplays")
        elif title == "AI":
            aisettings.fill(self)
        elif title == "Ljud":
            self.sound_levels()
            app("In- och utgångar per program", "pavucontrol")
            app("Bluetooth-enheter", "blueman-manager")
        elif title == "Nätverk":
            if self.searching:  # Sök finds the page; the radio is asked only when it is open.
                self.link_row("Wi-Fi", lambda: self.select("Nätverk"))
            else:
                import wifisettings
                wifisettings.fill(self)
            section("Mer")
            app("VPN, fasta adresser och sparade nätverk", "nm-connection-editor")
            app("Bluetooth-enheter", "blueman-manager")
            app("Skrivare", "system-config-printer")
        else:
            # The language is the computer's, not the desktop's look: first in System. The row is in
            # the language in use, like everything else; the names in the list are each in its own
            # language (Svenska, English), and Sök finds the row by either word, so whoever cannot
            # read the language in use still finds the way back.
            language = Gtk.ComboBoxText()
            language.get_accessible().set_name(T("Språk"))
            for code, name in lang.LANGUAGES:
                language.append(code, name)
            language.set_active_id(P["language"])
            language.connect("changed", lambda w: w.get_active_id() != P["language"]
                             and self.win.app.change(language=w.get_active_id()))
            self.row("Språk", language).words += " språk language"
            healthsettings.fill(self)
            add(self.content, label("Om datorn", "section"))
            self.row("KLART OS", label(version(), raw=True))
            self.row("Grundsystem", label(GLib.get_os_info("PRETTY_NAME") or "Linux"))
            self.row("Ledigt i hemmappen", label(lang.gigabytes(shutil.disk_usage(HOME).free / 1e9), raw=True))
            # Read when the page opens: a look in /proc, nothing to press.
            self.row("Skrivbordets minne", label(self.measure(), raw=True))
            app("Diagnostik på begäran", termopts.terminal(), "top")
            if Path("/run/live/medium").is_dir():
                app("Installera KLART OS", "klart", "install")
            app("Hårdvarukontroll", termopts.terminal(), "--hold", "klart-hardware")
            # Debian's security updates install by themselves (52klart-auto-upgrades); said here, quietly.
            status = security_status("/var/lib/apt/periodic/unattended-upgrades-stamp", "/run/reboot-required",
                                     Path("/run/live/medium").is_dir())
            self.row("Säkerhetsuppdateringar", label("  ·  ".join(T(text, **fields) for text, fields in status), raw=True))
            app("Uppdateringsstatus", termopts.terminal(), "--hold", "/usr/sbin/klart-update", "status")
            app("Lås sessionen", "klart", "lock")
            app("Ström", "klart", "power")

    def private(self, app):
        if self.win.app.change(private_apps=[a for a in P["private_apps"] if a != app]):
            self.select("Skrivbord")

    def index_status(self):
        if self.current != "Filer" or self.index_label.get_parent() is None:
            return False
        watcher = self.win.app.indexer
        if not P["index_files"]:
            text = T("Filsökning är avstängd. Inget index sparas.")
        elif watcher is None:
            text = T("Indexet uppdateras medan skrivbordet körs.")
        elif watcher.error is not None:
            text = T("Indexet kunde inte uppdateras: {err}", err=watcher.error)
        elif watcher.count is None:
            text = T("Indexet byggs …")
        else:
            text = T("{n} filnamn i indexet", n=f"{watcher.count:,}".replace(",", " "))
            if watcher.count >= findex.LIMIT:
                text += ". " + T("Gränsen är nådd. Välj färre mappar.")
        self.index_label.set_text(text)
        return bool(watcher and watcher.running)

    def add_folder(self):
        if len(P["index_folders"]) >= FOLDERS:
            message(self.win, T("Högst {n} mappar kan väljas.", n=FOLDERS))
            return
        picker = Gtk.FileChooserDialog(title=T("Välj mapp för filsökning"), transient_for=self.win,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER, modal=True)
        picker.add_buttons(T("Avbryt"), Gtk.ResponseType.CANCEL, T("Välj"), Gtk.ResponseType.OK)
        picker.set_current_folder(str(HOME))
        folder = picker.get_filename() if picker.run() == Gtk.ResponseType.OK else None
        picker.destroy()
        if folder and folder.isprintable() and folder not in P["index_folders"]:
            if self.win.app.change(index_folders=[*P["index_folders"], folder]):
                self.select("Filer")

    def drop_folder(self, folder):
        if self.win.app.change(index_folders=[f for f in P["index_folders"] if f != folder]):
            self.select("Filer")

    def measure(self):
        """The desktop's memory now and at most, for the System section."""
        sample = memory_snapshot()
        if "VmRSS" in sample and "VmHWM" in sample:
            current, peak = (sample[k] / 1048576 for k in ("VmRSS", "VmHWM"))
            return T("{now} MiB · som mest {peak} MiB", now=f"{current:.0f}", peak=f"{peak:.0f}")
        return T("Mätvärden saknas.")

    def wallpaper_choice(self):
        """The packs that follow the day, one for each colour theme, then the pictures that stay the
        same. A card is the choice itself; a click changes the marks and leaves the page where it is."""
        self.cards = []
        self.pack_note = self.note("")
        follow = self.theme_pack = Gtk.Switch()
        follow.get_accessible().set_name(T("Följ färgtemat"))
        follow.connect("notify::active", self.follow_theme)
        self.row("Följ färgtemat", follow).words += " " + T("Bakgrund").casefold()
        self.note("Varje färgtema har en egen plats, och bilden byts när du byter färgtema.", 60).set_margin_top(-4)
        packs = self.gallery()
        for key, title, _theme in wallpapers.PACKS:
            self.card(packs, title, wallpapers.card(HERE, key), lambda k=key: self.pack(k),
                      lambda k=key: wallpapers.pack_in_use(P["pack"], P["theme"]) == k)
        self.note("Samma bild hela dygnet")
        still = self.gallery()
        for title, path in wallpapers.builtin(HERE):
            self.card(still, title, path, lambda p=path: self.background(str(p)),
                      lambda p=path: not P["pack"] and wallpaper().resolve() == p.resolve())
        # The own picture is the last card: no Välj bild or Återställ rows (Gryning is the original).
        self.own_card = self.card(still, "Egen bild …", None, self.choose, self.own_picture)
        for shown in (packs, still):
            shown.words = " ".join([T("Bakgrund"), *(title for _pick, _text, title, _on in self.cards)]).casefold()
        self.show_wallpaper()

    def gallery(self):
        """Five across, when the window is wide enough."""
        return add(self.content, mark(Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                                  max_children_per_line=5, column_spacing=8, row_spacing=8), "cards"))

    def card(self, parent, title, path, action, chosen):
        """One wallpaper: its small picture over its name."""
        pick = Gtk.Button()
        pick.get_accessible().set_name(T(title) if path is None else T("Bakgrund") + " " + T(title))
        pick.inner = box(True, 4)
        pick.picture = add(pick.inner, box())
        text = add(pick.inner, label("", "small", raw=True))
        pick.add(pick.inner)
        if path is not None:
            pick.set_tooltip_text(T(title))
            small = gallery_picture(path)
            if small is not None:
                add(pick.picture, Gtk.Image.new_from_pixbuf(small))
        pick.connect("clicked", lambda _b: action())
        parent.add(pick)
        self.cards.append((pick, text, T(title), chosen))
        return pick

    def own_picture(self):
        """The wallpaper is a picture of the person's own."""
        return bool(P["wallpaper"]) and not P["pack"] and wallpaper().resolve() not in {
            path.resolve() for _title, path in wallpapers.builtin(HERE)}

    def show_wallpaper(self):
        """Which wallpaper is in use, on the cards, the switch and the line above them."""
        for pick, text, title, chosen in self.cards:
            on = not P["flat"] and chosen()
            text.set_text(title + ("  ✓" if on else ""))
            mark(pick, "current", on)
        for child in self.own_card.picture.get_children():
            child.destroy()
        small = gallery_picture(wallpaper()) if self.own_picture() else None
        if small is not None:
            add(self.own_card.picture, Gtk.Image.new_from_pixbuf(small))
        else:
            plus = add(self.own_card.picture, label("+", "add-tile", raw=True))
            plus.set_size_request(96, 54)
            plus.set_xalign(.5)
        self.own_card.picture.show_all()
        self.theme_pack.set_active(P["pack"] == wallpapers.THEMED and not P["flat"])
        text = T("Följer dygnet: gryning, dag, kväll och natt, med samma klockslag som ljust och mörkt.")
        if P["pack"] and not P["flat"]:
            text += " " + daylight.describe_phase(P, datetime.now())
        self.pack_note.set_text(text)

    def pack(self, key):
        plain = P["flat"]
        self.win.app.use_pack(key)
        self.again() if plain else self.show_wallpaper()

    def follow_theme(self, switch, _property):
        """On: the colour theme's own pack, now and after every change of theme. Off: the pack in use stays."""
        if switch.get_active() != (P["pack"] == wallpapers.THEMED and not P["flat"]):
            self.pack(wallpapers.THEMED if switch.get_active() else wallpapers.pack_for(P["theme"]))

    def background(self, path):
        plain = P["flat"]
        self.win.app.use_wallpaper(path, self.win)
        self.again() if plain else self.show_wallpaper()

    def choose(self):
        picker = Gtk.FileChooserDialog(title=T("Välj bakgrund"), transient_for=self.win,
                                       action=Gtk.FileChooserAction.OPEN, modal=True)
        picker.add_buttons(T("Avbryt"), Gtk.ResponseType.CANCEL, T("Välj"), Gtk.ResponseType.OK)
        images = Gtk.FileFilter()
        images.set_name(T("Bilder"))
        for mime in ("image/png", "image/jpeg", "image/webp"):
            images.add_mime_type(mime)
        picker.add_filter(images)
        filename = picker.get_filename() if picker.run() == Gtk.ResponseType.OK else None
        picker.destroy()
        if filename:
            self.background(filename)
