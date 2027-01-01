"""Prova datorn: what counts as well, what is ticked in the list, and that nothing of the person's comes along.
The windows themselves are tried by selftest_probe.py, and the glass on Wayfire by wayfire-probe.yml."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import display  # noqa: E402
import entries  # noqa: E402
import lang  # noqa: E402
import selftest  # noqa: E402
from selftest import ABSENT, NO, SKIPPED, YES, Result  # noqa: E402
import xdg  # noqa: E402

LIST = (ROOT / "live/config/includes.chroot/etc/skel/Dokument/KLART-testlista.md").read_text()
ROWS = [row[1] for row in map(selftest.ROW.match, LIST.splitlines()) if row]


def answer(text="", code=0):
    return lambda *_args, **_more: type("Done", (), {"stdout": text, "returncode": code})


class Base(TestCase):
    def setUp(self):
        lang.use("sv")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)


class Steps(Base):
    def test_every_step_is_done_by_something_and_answers_lines_there_are(self):
        does = set(re.findall(r"def do_(\w+)", (ROOT / "desktop/selftestapp.py").read_text()))
        for step in selftest.STEPS:
            self.assertTrue(step.key in does or step.asks, step.key)
            for begins in (*step.rows, *step.part):
                self.assertEqual(sum(row.startswith(begins) for row in ROWS), 1, begins)
        self.assertLessEqual(does, set(selftest.BY_KEY))
        self.assertEqual(len(selftest.BY_KEY), len(selftest.STEPS))
        for begins in selftest.BETA_BY_HAND:
            self.assertEqual(sum(row.startswith(begins) for row in ROWS), 1, begins)

    def test_every_step_is_said_in_english_too(self):
        english = lang.texts("en")
        for step in selftest.STEPS:
            for text in filter(None, (step.group, step.title, step.asks, step.does)):
                self.assertIn(text, english)
        said = selftest.computer({})
        for text in (*selftest.by_hand(LIST, {}), *(name for name in said if name != "KLART" and "ISO" not in name)):
            self.assertIn(text, english)  # The report's own words; the list itself is only in Swedish.

    def test_the_list_says_what_a_line_was_answered_with(self):
        results = {"paneler": Result(YES, "184 px"), "strom": Result(YES), "grafik": Result(NO, "Labwc körs."),
                   "ljud": Result(YES), "volym": Result(SKIPPED), "wifi": Result(ABSENT, "Datorn har inget Wi-Fi.")}
        text = selftest.filled(LIST, results, {"Processor": "AMD FX-8350"})
        self.assertIn("- [x] Sidopanelerna är lika breda i Utforskaren, Inställningar och Program → 184 px\n", text)
        self.assertRegex(text, r"- \[ \] Ström …: .* → Delvis provat: Ström visar sina val\n")  # Not all of what the line says.
        self.assertRegex(text, r"- \[ \] Wayfire, inte Labwc: .* → \*\*Gick inte:\*\* Labwc körs\.\n")
        self.assertRegex(text, r"- \[ \] Ljud spelas, och volymtangenterna fungerar →\n")  # One of two answers.
        self.assertRegex(text, r"- \[ \] Wi-Fi ansluter .* → Datorn har inget Wi-Fi\.\n")
        self.assertIn("- Processor: AMD FX-8350\n", text)
        self.assertIn("- Grafikkortet ritar skrivbordet: Labwc körs.\n", text.partition("## Fynd")[2])
        self.assertEqual(text.count("- [x]"), 1)
        self.assertEqual(len(text.splitlines()), len(LIST.splitlines()))

    def test_a_list_from_an_older_klart_gets_the_new_lines(self):
        # Eddie's own list came with his installation: six of eleven lines before beta were missing in his report.
        old = "\n".join(line for line in LIST.splitlines() if not line.startswith(("- [ ] Boken", "- [ ] Dra en fil", "- [ ] Släckning")))
        old = old.replace("- [ ] Flikar: Ctrl + T, Ctrl + W, och de står i rubrikraden. Dra en flik till en annan plats →",
                          "- [x] Flikar: Ctrl + T, Ctrl + W, och de står i rubrikraden. Dra en flik till en annan plats → bra")
        old = old.replace("- [ ] Ett USB-minne syns i sidopanelen och går att mata ut →", "- [ ] Ett USB-minne syns i sidopanelen och går att mata ut → syns men går inte att mata ut")
        old = old.rstrip()[:-1] + "- Musen hoppade\n- [ ] Min egen rad → hej\n"
        text = selftest.together(LIST, old)
        self.assertEqual(len(selftest.by_hand(text, {})), len(selftest.BETA_BY_HAND))
        for line in ("Dra en annan plats → bra".replace("Dra en", "Dra en flik till en"), "→ syns men går inte att mata ut", "- Musen hoppade", "- [ ] Dra en fil till en mapp"):
            self.assertIn(line, text)
        self.assertEqual(selftest.together(LIST, ""), LIST)
        self.assertEqual(selftest.together("", old), old)

    def test_what_a_person_has_ticked_stays(self):
        line = next(line for line in LIST.splitlines() if line.startswith("- [ ] Sidopanelerna"))
        ticked = line.replace("[ ]", "[x]") + " ser bra ut"
        text = LIST.replace(line, ticked)
        self.assertIn(ticked, selftest.filled(text, {"paneler": Result(YES, "184 px")}))
        self.assertIn("**Gick inte:** 184 px · 190 px", selftest.filled(text, {"paneler": Result(NO, "184 px · 190 px")}))

    def test_what_is_left_for_a_beta(self):
        left = selftest.by_hand(LIST, {})
        self.assertEqual(len(left), len(selftest.BETA_BY_HAND))
        self.assertTrue(all(row in ROWS for row in left))


class Computer(Base):
    def test_graphics_by_what_wayfire_says(self):
        log = "II - GL vendor: AMD\nII 01-01-27 - [render/gles2] GL renderer: AMD Radeon RX 560 Series (radeonsi, polaris11, LLVM 19)\n"
        self.assertEqual(selftest.graphics("wayfire", log), (YES, "AMD Radeon RX 560 Series"))
        self.assertEqual(selftest.graphics("wayfire", "GL renderer: llvmpipe (LLVM 19.1, 256 bits)")[0], NO)
        self.assertEqual(selftest.graphics("labwc", log)[0], NO)
        self.assertEqual(selftest.graphics("wayfire", ""), (YES, "Wayfire"))

    def test_the_start_without_the_computers_own_program(self):
        text = "Startup finished in 12.301s (firmware) + 4.2s (loader) + 3.1s (kernel) + 850ms (initrd) + 1min 2.05s (userspace) = 1min 22s"
        state, said = selftest.startup(text)
        self.assertEqual((state, said), (NO, "66 s från kärnan till skrivbordet, och 17 s innan dess i datorns eget program"))
        self.assertEqual(selftest.startup("Startup finished in 3.1s (kernel) + 9.9s (userspace) = 13s")[0], YES)
        self.assertEqual(selftest.startup("")[0], ABSENT)

    def test_a_computer_at_work_is_not_at_rest(self):
        looks = [{("1", "systemd"): 5, ("7", "firefox-esr"): 100}, {("1", "systemd"): 6, ("7", "firefox-esr"): 400, ("9", "ny"): 20}]
        state, said = selftest.at_rest(0, lambda _s: (2972, 23.2), lambda: looks.pop(0))
        self.assertEqual((state, said), (SKIPPED, "2972 MiB använt, processorn 23,2 % · firefox-esr arbetade, så datorn vilade inte"))
        self.assertEqual(selftest.at_rest(0, lambda _s: (492, 1.3), lambda: {}), (YES, "492 MiB använt, processorn 1,3 %"))

    def test_no_answer_is_not_the_same_as_no_failures(self):
        self.assertEqual(selftest.services({"failed": []}, answer())[0], YES)
        self.assertEqual(selftest.services({"failed": ["cups.service"]}, answer()), (NO, "Utskrifter (cups)"))
        self.assertEqual(selftest.services({"failed": []}, answer(code=1))[0], ABSENT)

    def test_the_screen_without_its_serial_number(self):
        screen = ('DP-1 "Dell Inc. DELL U2414H SERIE123 (DP-1)"\n  Physical size: 527x296 mm\n  Enabled: yes\n  Modes:\n'
                  "    1920x1080 px, 60.000000 Hz (preferred{})\n    1280x720 px, 60.000000 Hz{}\n  Scale: 1.250000\n")
        self.assertEqual(selftest.screen(display.parse_wlr_randr(screen.format(", current", ""))), (YES, "1920 × 1080 · 125 %"))
        state, said = selftest.screen(display.parse_wlr_randr(screen.format("", " (current)")))
        self.assertEqual((state, "1920 × 1080" in said, "SERIE" in said), (NO, True, False))
        self.assertEqual(selftest.screen([])[0], ABSENT)

    def test_the_network_without_its_name(self):
        on, wifi = selftest.network(answer("ethernet:unavailable\nwifi:connected\nloopback:connected (externally)\n"))
        self.assertEqual((on, wifi), ((YES, "Wi-Fi"), (YES, "")))
        on, wifi = selftest.network(answer("ethernet:connected\nwifi:disconnected\n"))
        self.assertEqual((on, wifi[0]), ((YES, "kabel"), SKIPPED))
        self.assertEqual(selftest.network(answer("ethernet:connected\n"))[1][0], ABSENT)
        self.assertEqual(selftest.network(answer(""))[0][0], NO)

    def test_what_is_written_about_the_computer(self):
        dmi = self.folder / "class/dmi/id"
        dmi.mkdir(parents=True)
        for name, word in (("sys_vendor", "To be filled by O.E.M."), ("product_name", "To be filled by O.E.M."), ("board_vendor", "ASUSTeK"),
                           ("board_name", "M5A97 R2.0"), ("product_serial", "HEMLIG")):
            (dmi / name).write_text(word + "\n")
        said = selftest.computer({"cpu": "AMD FX-8350", "cores": 8, "ram_gb": 15.6, "gpus": ["AMD"]}, self.folder, self.folder / "finns-inte")
        self.assertEqual((said["Dator och modell"], said["Minne"]), ("ASUSTeK M5A97 R2.0", "15,6 GB"))
        self.assertNotIn("HEMLIG", json.dumps(said))


class Glass(Base):
    STRIPES = [0 if n // 60 % 2 else 255 for n in range(600)]

    def through(self, share, blur):
        """The stripes behind a pane that is this see-through and this blurred."""
        row = self.STRIPES
        if blur:
            row = [sum(row[max(0, n - blur):n + blur + 1]) / len(row[max(0, n - blur):n + blur + 1]) for n in range(len(row))]
        return [235 * (1 - share) + share * light for light in row]

    def test_what_the_stripes_look_like_through_the_window(self):
        self.assertEqual(selftest.glass_says(self.through(.06, 9), True, "wayfire")[0], YES)
        self.assertEqual(selftest.glass_says(self.through(.06, 0), True, "wayfire"), (NO, "Det som ligger bakom är skarpt, inte suddigt."))
        self.assertEqual(selftest.glass_says(self.through(0, 0), True, "wayfire"), (NO, "Fönstret är inte genomskinligt."))
        self.assertEqual(selftest.glass_says(self.STRIPES, True, "wayfire")[0], SKIPPED)
        self.assertEqual(selftest.glass_says([], True, "labwc")[0], ABSENT)
        self.assertEqual(selftest.glass_says([], False, "wayfire")[0], SKIPPED)


class Sound(Base):
    def test_the_tones_are_heard_on_a_recording_and_silence_is_not(self):
        path = selftest.tones(self.folder / "toner.wav")
        self.assertAlmostEqual(selftest.loudest(path), 9000 / 32768, places=2)
        import wave
        with wave.open(str(self.folder / "tyst.wav"), "wb") as out:
            out.setnchannels(2), out.setsampwidth(2), out.setframerate(48000)
            out.writeframes(bytes(4000))
        self.assertEqual((selftest.loudest(self.folder / "tyst.wav"), selftest.loudest(self.folder / "finns-inte.wav")), (0, 0))


class Home(Base):
    def test_only_the_look_comes_along(self):
        mine = {"theme": "skog", "dark": True, "wallpaper": "/home/eddie/Bilder/familjen.jpg", "index_folders": ["/home/eddie/Hemligt"],
                "private_apps": ["keepassxc"], "language": "sv"}
        home = selftest.make_home(self.folder / "hem", mine, [ROOT / "desktop/gryning.png"])
        kept = json.loads((home / ".config/klart/preferences.json").read_text())
        self.assertEqual(kept, {"theme": "skog", "dark": True, "language": "sv"})
        everything = "".join(path.read_text(errors="replace") for path in home.rglob("*") if path.is_file() and path.suffix != ".png")
        self.assertNotIn("eddie", everything)
        self.assertTrue((home / "Bilder/Gryning.png").is_file())
        env = xdg.another_home(home, {"HOME": "/home/eddie", "XDG_CONFIG_HOME": "/home/eddie/.config", "WAYLAND_DISPLAY": "wayland-1"})
        self.assertEqual((env["WAYLAND_DISPLAY"], "eddie" in json.dumps({k: v for k, v in env.items()})), ("wayland-1", False))

    def test_sok_is_tried_with_the_words_people_use(self):
        import findex
        from search import Search, load_files
        home = selftest.make_home(self.folder / "hem", {}, [])
        index = self.folder / "index"
        findex.write(index, findex.scan([home])[0])
        good = Search(entries.items([("org.klart.Terminal.desktop", "Terminal", "", "", "klart-terminal")]), load_files(index, home))
        self.assertEqual(selftest.searching(good)[0], YES, selftest.searching(good))
        state, said = selftest.searching(Search(entries.items([])))
        self.assertEqual(state, NO)
        self.assertIn("”arsredov” gav", said)


class Report(Base):
    def test_the_report_has_the_list_and_the_pictures(self):
        try:
            import selftestpdf
            from gi.repository import GdkPixbuf
        except (ImportError, ValueError):
            self.skipTest("no cairo or GTK here")
        picture = self.folder / "bild.jpg"
        GdkPixbuf.Pixbuf.new_from_file(str(ROOT / "desktop/gryning.png")).scale_simple(800, 450, GdkPixbuf.InterpType.BILINEAR).savev(
            str(picture), "jpeg", ["quality"], ["80"])
        results = {"hem": Result(YES, "56 ms", [(str(picture), "Hem")] * 7), "text": Result(NO, "Suddig text")}
        pdf, listed = selftestpdf.write(results, {"cpu": "AMD FX-8350"}, self.folder / "KLART prov")
        data = pdf.read_bytes()
        self.assertTrue(data.startswith(b"%PDF") and data.rstrip().endswith(b"%%EOF"))
        self.assertGreaterEqual(data.count(b"/DCTDecode"), 1)  # The JPEG files themselves.
        self.assertIn("**Gick inte:** Suddig text", listed.read_text())
        again, _listed = selftestpdf.write(results, {}, self.folder / "KLART prov")
        self.assertNotEqual(again, pdf)  # Nothing is written over.


if __name__ == "__main__":
    unittest.main()
