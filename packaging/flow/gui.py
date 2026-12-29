"""KLART Flow. Shared LUFT window, palette, typography and preferences."""
from dataclasses import asdict, replace
import json
import math
import os
import shutil
from pathlib import Path
import sys
import tempfile
import threading

from widgets import (T, CombinedHeader, Notice, Sheet, SidePanel, add, box, button, colors, follow,
                     glass, label, mark, run_async, scroll, use_style)
from gi.repository import Gdk, GLib, Gtk
import design
import icons
import widgets
import lang
import xdg
from core import (DESC, KEYS, LIMITS, MODES, Mix, Player, interpret, learn, new_seed, preset, render, rules,
                  wav_bytes)

STATE = xdg.config() / "klart-flow/mix.json"
ROOM = 100 * 1000 ** 2  # Left free on the disk after a WAV file, for everything else.


def size_words(count):
    """3,2 GB or 46 MB, as KLART writes sizes elsewhere."""
    if count >= 1000 ** 3:
        return lang.gigabytes(count / 1000 ** 3)
    return f"{max(1, round(count / 1000 ** 2))} MB"
GLib.set_prgname("klart-flow")


def contour(mix, width):
    """Quiet, static variation signature. No refresh timer while listening."""
    height = design.ROW * 2
    accent = colors()["accent"]
    angle = mix.seed % 57 * .032
    lines = []
    for line in range(24):
        y = line / 23
        points = []
        for i in range(161):
            x = i / 160
            a = .46 * math.sin(12*x - 1.6*y + angle) + .38 * math.sin(21*x + 4*y - angle)
            a += .135 * math.sin(29*x - 3*y + angle)
            offset = math.sin(math.pi*x)**1.15 * (.35*a + .29*(y-.5))
            v = .52 + offset * (.7 + mix.energy*.0035)
            points.append(f"{x*width:.1f},{height*v:.1f}")
        lines.append(f'<polyline opacity="{.68-.45*y:.2f}" points="{" ".join(points)}"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'fill="none" stroke="{accent}" stroke-width="1">{"".join(lines)}</svg>')
    return icons.render_svg(svg, (width, height))


class Motif(Gtk.Image):
    def do_get_preferred_width(self):
        return 1, 1

    def do_get_preferred_width_for_height(self, height):
        return 1, 1


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="KLART Flow")
        glass(self)
        self.set_default_size(850, 640)
        self.set_size_request(395, 320)
        self.mix, self.saved, self.prefs, self.tuning = preset(), [], {}, False
        self.read_state()
        self.player = Player(self.mix)
        self.busy = self.updating = self.closed = False
        self.revision = self.delay = self.repaint = 0

        page = box(True)
        Sheet(self, page, design.READ)
        self.export = button("Spara WAV", self.save_wav, icon="download")
        self.library = mark(button("Favoriter", self.favorites), "flat")
        add(page, CombinedHeader(self, start=[self.library], end=[self.export]))
        body = add(page, box(), True)
        self.side = add(body, SidePanel("side"))
        self.picker = Gtk.ComboBoxText()
        self.picker.get_accessible().set_name(T("Musikläge"))
        self.links = []
        for i, name in enumerate(MODES):
            self.links.append(add(self.side, button(name, lambda i=i: self.select(i), side=True)))
            self.picker.append_text(T(name))
        self.picker.connect("changed", lambda c: self.select(c.get_active()))
        sheet = box(True, design.VSPACE, cls="flow")
        sheet.set_border_width(design.CONTENT)
        add(body, scroll(sheet, Gtk.PolicyType.EXTERNAL), True)
        line = add(sheet, box(space=design.VSPACE))
        self.heading = add(line, label("", "title"), True)
        add(line, self.picker, True)
        self.clock = add(line, label("00:00", "small"))
        self.timer = add(line, Gtk.ComboBoxText())
        self.timer.get_accessible().set_name(T("Speltid"))
        self.durations = [0, 15, 25, 45, 60, 90, 120]
        for n in self.durations:
            self.timer.append(str(n), f"{n} min" if n else T("Utan slut"))
        self.timer.set_active(0)
        self.timer.connect("changed", self.duration)
        self.description = add(sheet, label("", "small", limit=42))
        # The motif must never set the minimum width of a tiled window.
        self.plot = add(sheet, Motif(), True)
        self.plot.set_size_request(-1, design.ROW * 2)
        self.plot.connect("size-allocate", self.resized)
        self.plot_width = 0
        self.transport = add(sheet, box(space=design.VSPACE))
        self.play = add(self.transport, mark(button("Spela", self.toggle), "primary"))
        self.play.set_size_request(design.TARGET * 3, -1)
        add(self.transport, mark(button("Ny mix", self.shuffle), "flat"))
        self.like = add(self.transport, mark(button("Spara favorit", self.favorite), "flat"))
        # One control at a time (KLART LUFT): the mode, Spela and the volume are in view; the five
        # sliders of the music, the text box and Grundvärden wait behind Finjustera, which
        # remembers whether it was open.
        self.tune = add(self.transport, mark(Gtk.ToggleButton(label=T("Finjustera")), "flat"))
        self.tune.get_accessible().set_name(T("Finjustera"))
        self.tune.connect("toggled", lambda b: self.fine_tune(b.get_active()))
        loudness = add(sheet, Gtk.Grid(column_spacing=design.SPACE, row_spacing=2))
        self.details = add(sheet, Gtk.Revealer(transition_duration=150 if widgets.P["motion"] else 0))
        fine = box(True, design.VSPACE)
        self.details.add(fine)
        grid = add(fine, Gtk.Grid(column_spacing=design.SPACE, row_spacing=2))
        self.knobs, self.values = {}, {}
        for i, (name, key, limits) in enumerate(zip(
                ("Tempo", "Energi", "Puls", "Ljus klang", "Bas", "Volym"), (*KEYS, "volume"),
                (*LIMITS, (0, 100)))):
            place, row = (loudness, 0) if key == "volume" else (grid, i)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, *limits, 1)
            scale.set_draw_value(False)
            scale.set_hexpand(True)
            scale.set_size_request(design.TARGET * 3, design.TARGET)
            scale.get_accessible().set_name(T(name))
            scale.connect("value-changed", self.adjust, key)
            self.knobs[key] = scale
            value = self.values[key] = label("", "small")
            value.set_xalign(1)
            value.set_width_chars(8)
            name_label = label(name)
            name_label.set_width_chars(10)  # The two grids line up: Volym under Bas.
            name_label.set_xalign(0)
            place.attach(name_label, 0, row, 1, 1)
            place.attach(scale, 1, row, 1, 1)
            place.attach(value, 2, row, 1, 1)
        self.knobs["volume"].set_value(48)
        self.prompt = add(fine, box(space=design.VSPACE))
        self.text = add(self.prompt, Gtk.Entry(), True)
        self.text.set_width_chars(8)
        self.text.set_max_length(600)
        self.text.set_placeholder_text(T("Beskriv musiken, t.ex. mörk bas i 45 min"))
        self.text.get_accessible().set_name(T("Beskriv musiken"))
        self.text.connect("activate", lambda *_: self.request())
        self.send = add(self.prompt, button("Använd", self.request))
        options = add(fine, box(space=design.VSPACE))
        self.ai = add(options, Gtk.CheckButton.new_with_label(T("Använd lokal AI")), True)
        self.ai.set_tooltip_text(T("Använd Ollama i stället för lokala nyckelord."))
        add(options, mark(button("Grundvärden", self.defaults), "flat"))
        self.info = Notice(page)
        self.connect("size-allocate", self.layout)
        self.connect("key-press-event", self.key)
        self.connect("delete-event", self.closing)
        self.connect("destroy", self.shutdown)
        self.apply(self.mix)
        self.show_all()
        self.fine_tune(self.tuning)
        self.play.grab_focus()
        # The clock only runs while Flow plays: nothing wakes the program while it is quiet.
        self.tick = 0
        self.update_time()

    def layout(self, _, area):
        narrow = area.width < 660
        if self.side.get_visible() == narrow:
            GLib.idle_add(self.queue_resize)
        self.side.set_visible(not narrow)
        self.heading.set_visible(not narrow)
        self.picker.set_visible(narrow)

    def resized(self, _, area):
        # Keep the contour centred when maximised.
        width = min(area.width, design.SIDEBAR * 3)
        if width != self.plot_width:
            self.plot_width = width
            self.redraw()

    def redraw(self):
        if not self.repaint:
            self.repaint = GLib.timeout_add(60, self.paint)

    def paint(self):
        self.repaint = 0
        if not self.closed and self.plot_width > 1:
            image = contour(self.mix, self.plot_width)
            if image is not None:
                self.plot.set_from_pixbuf(image)
        return False

    def notice(self, text):
        if self.closed:
            return
        if self.delay:
            GLib.source_remove(self.delay)
        self.info.set_text(text)
        self.info.set_tooltip_text(text)
        self.delay = GLib.timeout_add_seconds(6, self.clear_notice)

    def clear_notice(self):
        self.delay = 0
        if not self.closed:
            self.info.set_text("")
        return False

    def read_state(self):
        try:
            state = json.loads(STATE.read_text())
            mix = Mix(**state["mix"])
            saved = [Mix(**x) for x in state["saved"]][:40]
            for k, v in state["prefs"].items():
                Mix(int(k), 1, *v)
            self.mix, self.saved, self.prefs = mix, saved, state["prefs"]
            self.tuning = state.get("finjustera") is True
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass

    def fine_tune(self, open_now):
        """Finjustera: the music's sliders, the text box and Grundvärden, shown or put away."""
        self.tuning = open_now
        self.details.set_reveal_child(open_now)
        if self.tune.get_active() != open_now:
            self.tune.set_active(open_now)

    def store(self):
        try:
            STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            data = {"mix": asdict(self.mix), "saved": [asdict(x) for x in self.saved], "prefs": self.prefs,
                    "finjustera": self.tuning}
            with tempfile.NamedTemporaryFile(mode="w", dir=STATE.parent, delete=False) as f:
                json.dump(data, f)
            os.replace(f.name, STATE)
        except OSError as err:
            self.notice(str(err))

    def apply(self, mix):
        self.revision += 1
        self.updating = True
        self.mix = self.player.mix = mix
        self.heading.set_text(T(MODES[mix.mode]))
        self.description.set_text(T(DESC[mix.mode]))
        for i, b in enumerate(self.links):
            mark(b, "current", i == mix.mode)
        self.picker.set_active(mix.mode)
        for key in KEYS:
            self.knobs[key].set_value(getattr(mix, key))
            self.number(key, getattr(mix, key))
        self.updating = False
        self.heart()
        self.redraw()

    def select(self, index):
        if not self.updating and index >= 0 and index != self.mix.mode:
            self.apply(preset(index, prefs=self.prefs))

    def number(self, key, value):
        self.values[key].set_text(f"{value} BPM" if key == "tempo" else f"{value} %")

    def adjust(self, scale, key):
        if self.updating:
            return
        value = round(scale.get_value())
        self.number(key, value)
        if key == "volume":
            self.player.volume = value / 100
            return
        self.revision += 1
        self.mix = self.player.mix = replace(self.mix, **{key: value})
        self.heart()
        if key == "energy":
            self.redraw()

    def defaults(self):
        self.prefs.pop(str(self.mix.mode), None)
        self.apply(preset(self.mix.mode, self.mix.seed))
        self.store()
        self.notice(T("Lägets grundvärden har återställts."))

    def shuffle(self):
        self.apply(replace(self.mix, seed=new_seed()))

    def heart(self):
        text = T("Ta bort favorit") if self.mix in self.saved else T("Spara favorit")
        self.like.set_label(text)
        self.like.get_accessible().set_name(text)

    def favorite(self):
        if self.mix in self.saved:
            self.saved.remove(self.mix)
            self.notice(T("Favoriten togs bort."))
        elif len(self.saved) >= 40:
            self.notice(T("Du har 40 favoriter. Ta bort en för att spara fler."))
            return
        else:
            self.saved.insert(0, self.mix)
            learn(self.prefs, self.mix)
            self.notice(T("Mixen är sparad. Nästa gång anpassas läget efter dina favoriter."))
        self.heart()
        self.store()

    def favorites(self):
        if not self.saved:
            self.notice(T("Välj Spara favorit för att lägga en mix här."))
            return
        menu = Gtk.Menu()
        menu.attach_to_widget(self.library, None)
        for i, m in enumerate(self.saved, 1):
            item = Gtk.MenuItem.new_with_label(f"{i}.  {T(MODES[m.mode])} · {m.tempo} BPM · {m.seed:08X}")
            item.connect("activate", lambda _, m=m: self.recall(m))
            menu.append(item)
        menu.show_all()
        menu.connect("deactivate", lambda *_: GLib.idle_add(menu.destroy))
        menu.popup_at_widget(self.library, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def recall(self, mix):
        self.apply(mix)
        self.player.reset()

    def duration(self, combo):
        self.revision += 1
        self.player.limit = int(combo.get_active_id()) * 60
        if self.player.finished or (self.player.limit and self.player.seconds >= self.player.limit):
            self.player.reset()

    def toggle(self):
        if self.player.finished:
            self.player.reset()
        self.player.playing = not self.player.playing
        self.update_time()
        if self.player.playing and not self.tick:
            self.tick = GLib.timeout_add(250, self.tick_once)

    def tick_once(self):
        self.update_time()
        if self.player.playing:
            return True
        self.tick = 0
        return False

    def update_time(self):
        t = int(self.player.seconds)
        self.clock.set_text(f"{t//60:02}:{t%60:02}")
        text = T("Pausa") if self.player.playing else T("Spela")
        if self.play.get_label() != text:
            self.play.set_label(text)
            self.play.get_accessible().set_name(text)
        if self.player.error:
            self.notice(T("Ljudfel · {error}", error=self.player.error))
            self.player.error = ""
        if self.player.finished and not getattr(self, "finished", False):
            self.notice(T("Passet är klart."))
        self.finished = self.player.finished

    def key(self, _, event):
        if event.keyval == Gdk.KEY_space and not isinstance(self.get_focus(), (Gtk.Entry, Gtk.Button, Gtk.ComboBox)):
            self.toggle()
            return True
        return False

    def request(self):
        text = self.text.get_text().strip()
        if not text or not self.send.get_sensitive():
            self.text.grab_focus()
            return
        rev, mix = self.revision, self.mix

        def answer(result):
            if self.closed:
                return
            self.send.set_sensitive(True)
            if rev != self.revision or self.text.get_text().strip() != text:
                self.notice(T("Mixen har ändrats. Dina ändringar är kvar."))
                return
            choice, minutes, source = result
            self.apply(choice)
            if minutes:
                if minutes not in self.durations:
                    self.durations.append(minutes)
                    self.timer.append(str(minutes), f"{minutes} min")
                self.timer.set_active_id(str(minutes))
                self.player.reset()
            self.notice(f"{source} · {T(MODES[choice.mode])} · {choice.tempo} BPM")

        if not self.ai.get_active():
            answer((*rules(text, mix), T("Lokala nyckelord")))
            return
        self.send.set_sensitive(False)
        self.notice(T("Väntar på Ollama …"))

        def worker():
            try:
                result = interpret(text)
            except Exception:
                result = (*rules(text, mix), T("Ollama svarade inte som väntat. Lokala nyckelord"))
            GLib.idle_add(answer, result)
        threading.Thread(target=worker, daemon=True).start()

    def save_wav(self):
        dlg = Gtk.FileChooserDialog(title=T("Spara WAV"), transient_for=self, modal=True,
                                    action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons(T("Avbryt"), Gtk.ResponseType.CANCEL, T("Spara"), Gtk.ResponseType.ACCEPT)
        dlg.set_current_name(f"Flow-{T(MODES[self.mix.mode])}.wav")
        dlg.set_do_overwrite_confirmation(True)
        extra = box(space=design.SPACE)
        add(extra, label("Längd i minuter"))
        minutes = add(extra, Gtk.SpinButton.new_with_range(1, 240, 1))
        minutes.set_value(int(self.timer.get_active_id()) or 5)
        minutes.get_accessible().set_name(T("Längd i minuter"))
        # What the file will take on the disk, before it is made: 240 minutes is close to 3 GB.
        size = add(extra, label("", "small"))

        def sized(*_):
            size.set_text(T("omkring {size}", size=size_words(wav_bytes(minutes.get_value_as_int() * 60))))
        minutes.connect("value-changed", sized)
        sized()
        extra.show_all()
        dlg.set_extra_widget(extra)
        accepted = dlg.run() == Gtk.ResponseType.ACCEPT
        name, duration = dlg.get_filename(), minutes.get_value_as_int()
        dlg.destroy()
        if not accepted or not name:
            return
        path = Path(name)
        if path.suffix.lower() != ".wav":
            path = Path(name + ".wav")
            if path.exists():
                self.notice(T("Filen finns redan. Välj ett nytt namn."))
                return
        self.start_export(path, duration * 60)

    def start_export(self, path, seconds):
        need = wav_bytes(seconds)
        try:
            free = shutil.disk_usage(path.parent).free
        except OSError:
            free = None
        if free is not None and free < need + ROOM:
            self.notice(T("Det finns inte plats för WAV-filen: den behöver {need}, {free} är ledigt.",
                          need=size_words(need), free=size_words(free)))
            return False
        self.busy = True
        self.export.set_sensitive(False)
        mix = self.mix

        def work():
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                temp = Path(f.name)
            try:
                render(mix, seconds, temp, lambda p: GLib.idle_add(self.notice, f"WAV · {p:.0%}"))
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
            return T("Sparade {name}", name=path.name)

        def finish(msg):
            self.busy = False
            self.export.set_sensitive(True)
            self.notice(str(msg))
        run_async(work, finish, finish)
        return True

    def closing(self, *_):
        if self.busy:
            self.notice(T("Vänta tills WAV-filen är klar."))
        return self.busy

    def shutdown(self, *_):
        self.store()
        self.closed = True
        if self.tick:
            GLib.source_remove(self.tick)
            self.tick = 0
        self.player.close()


class App(Gtk.Application):
    def do_startup(self):
        Gtk.Application.do_startup(self)
        use_style()
        follow(lambda: [w.redraw() for w in self.get_windows() if isinstance(w, Window)])

    def do_activate(self):
        window = self.get_active_window() or Window(self)
        window.present()


def main():
    return App(application_id="se.klart.Flow").run(sys.argv)
