"""Run inside a test display. Use temporary preferences and the store's actual kit."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]


def probe(base):
    os.environ.update(XDG_CONFIG_HOME=str(base / "config"), SDL_AUDIODRIVER="dummy")
    share = base / "usr/share/klart"
    builder = runpy.run_path(str(root / "scripts/desktop-deb"))
    builder["build_flow"](share / "flow")
    sys.path[:0] = [str(share / "flow"), str(root / "desktop")]
    import gui
    import widgets
    import catalog
    import model
    from gi.repository import Gtk
    helper = runpy.run_path(str(root / "packaging/klart-program"))
    assert helper["main"](["install", "flow"], catalog, root=base, share=share) == 0

    def wait(check):
        end = time.monotonic() + 6
        while time.monotonic() < end:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            if check():
                return
            time.sleep(.025)
        raise AssertionError("Flow did not reach the expected state")

    def frame(name):
        """A picture of the screen for review (gui.yml prints evidence/*.png), when grim is here."""
        until = time.monotonic() + .5
        wait(lambda: time.monotonic() > until)
        if os.environ.get("WAYLAND_DISPLAY"):
            subprocess.run(["grim", str(root / "evidence" / (name + ".png"))], check=False)

    app = gui.App(application_id="se.klart.FlowProbe")
    assert app.register() and not app.get_is_remote()
    window = gui.Window(app)
    wait(lambda: window.plot.get_pixbuf() is not None)
    assert window.side.get_visible()
    assert window.side.get_allocated_width() == gui.design.SIDEBAR
    assert window.get_style_context().has_class("combined-header")
    frame("flow")
    # One control at a time: the volume in view, the music's sliders behind Finjustera.
    assert not window.details.get_reveal_child() and not window.tuning
    assert window.knobs["volume"].get_mapped() and not window.knobs["tempo"].get_mapped()
    window.tune.clicked()
    wait(lambda: window.details.get_child_revealed() and window.knobs["tempo"].get_mapped())
    frame("flow-finjustera")
    window.store()
    assert json.loads(gui.STATE.read_text())["finjustera"] is True, "Finjustera remembers it was open"
    previous = window.plot.get_pixbuf().get_pixels()
    model.Preferences(widgets.PREFS.path).change(dark=True, theme="skog")
    wait(lambda: widgets.P["dark"] and window.plot.get_pixbuf().get_pixels() != previous)
    frame("flow-morkt")
    window.resize(440, 620)
    wait(lambda: window.picker.get_visible() and not window.side.get_visible())
    frame("flow-smalt")
    window.picker.set_active(1)
    assert window.mix.mode == 1
    window.text.set_text("Mörk bas i två timmar, 128 BPM")
    window.request()
    assert window.player.limit == 7200 and window.mix.tempo == 128
    window.like.clicked()
    assert window.mix in window.saved
    window.play.clicked()
    wait(lambda: window.player.seconds > .2)
    window.play.clicked()
    assert not window.player.playing
    wait(lambda: window.tick == 0)  # The clock stops with the music: nothing wakes Flow while quiet.
    from unittest.mock import Mock, patch
    with patch.object(gui.shutil, "disk_usage", return_value=Mock(free=1000)):
        assert window.start_export(base / "full.wav", 60) is False and not window.busy
    assert not (base / "full.wav").exists()
    song = base / "test.wav"
    window.start_export(song, 2)
    wait(lambda: not window.busy)
    assert song.stat().st_size == 384044
    window.destroy()
    assert helper["main"](["remove", "flow"], catalog, root=base, share=share) == 0
    assert gui.STATE.is_file() and song.exists()
    print("PASS KLART Flow · store, theme change, narrow window, playback, export and removal")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        probe(Path(tmp))
