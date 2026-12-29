"""Datorns hälsa: facts from a pretend /proc and /sys, the suggestions they give, and a report
that names no person, file, network or disk."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import health  # noqa: E402
import lang  # noqa: E402

GiB = 1024 ** 3


def fake_run(outputs):
    def run(argv, **_):
        key = " ".join(argv[:3])
        for prefix, text in outputs.items():
            if key.startswith(prefix):
                return subprocess.CompletedProcess(argv, 0, text, "")
        return subprocess.CompletedProcess(argv, 1, "", "")
    return run


OUTPUTS = {
    "dpkg-query -W -f=${Version}": "0.5.0~alpha20",
    "systemd-analyze time": "Startup finished in 7.6s (kernel) + 1min 5.1s (userspace) = 1min 12.7s\n",
    "systemd-analyze blame --no-pager": "25.0s dev-disk-by\\x2duuid-bf717b17\\x2dd81d\\x2d4421\\x2d8c87\\x2de7c4f6518842.swap\n"
                                        "9.1s NetworkManager-wait-online.service\n3.2s apt-daily.service\n",
    "systemctl --failed --no-legend": "cups.service loaded failed failed CUPS Scheduler\n",
    "systemd-analyze critical-chain --no-pager": (
        "graphical.target @4.508s\n└─multi-user.target @4.508s\n  └─NetworkManager.service @3.9s +441ms\n"
        "    └─dbus.service @3.8s +60ms\n      └─basic.target @3.7s\n        └─sysinit.target @3.6s\n"
        "          └─apparmor.service @1.3s +2.225s\n            └─local-fs.target @1.2s\n"
        "              └─dev-disk-by\\x2duuid-bf717b17\\x2dd81d\\x2d4421\\x2d8c87\\x2de7c4f6518842.swap @1.1s +1min 2.1s\n"),
    "ps -eo rss=,comm=,args=": "3654000 llama-server /usr/lib/ollama/llama-server --model /home/eddie/.ollama/blob\n"
                               "812000 firefox /usr/lib/firefox-esr/firefox-esr\n"
                               "104000 python3 python3 -B /usr/share/klart/ui.py desktop\n"
                               "79000 python3 python3 /usr/share/klart/aiwindow.py /home/eddie/Rapport-till-Anna.pdf\n"
                               "1500000 ollama /usr/bin/ollama serve\n",
}


class Machine:
    def __init__(self, ram_kb=4_000_000, available_kb=300_000, swap_kb=2_000_000, swap_free_kb=500_000, temp=91000,
                 battery=(30_000_000, 60_000_000)):
        self.dir = tempfile.TemporaryDirectory()
        base = Path(self.dir.name)
        self.proc, self.sys, self.home = base / "proc", base / "sys", base / "eddie-home"
        self.proc.mkdir()
        (self.proc / "meminfo").write_text(f"MemTotal: {ram_kb} kB\nMemAvailable: {available_kb} kB\n"
                                           f"SwapTotal: {swap_kb} kB\nSwapFree: {swap_free_kb} kB\n")
        (self.proc / "cpuinfo").write_text("model name\t: Intel(R) Core(TM) i5-3320M CPU\nflags\t: fpu sse2\n"
                                           "processor\t: 0\nprocessor\t: 1\n")
        (self.proc / "uptime").write_text("7200.0 100.0\n")
        zone = self.sys / "class/thermal/thermal_zone0"
        zone.mkdir(parents=True)
        (zone / "temp").write_text(f"{temp}\n")
        if battery:
            bat = self.sys / "class/power_supply/BAT0"
            bat.mkdir(parents=True)
            (bat / "energy_full").write_text(f"{battery[0]}\n")
            (bat / "energy_full_design").write_text(f"{battery[1]}\n")
        thumbs = self.home / ".cache/thumbnails/large"
        thumbs.mkdir(parents=True)
        (thumbs / "semester-i-visby.png").write_bytes(b"x" * 1000)
        trash = self.home / ".local/share/Trash"
        (trash / "files").mkdir(parents=True)
        (trash / "info").mkdir()
        (trash / "files" / "brev-till-anna.odt").write_bytes(b"x" * 100)
        (trash / "info" / "brev-till-anna.odt.trashinfo").write_text(
            "[Trash Info]\nPath=/home/eddie/brev-till-anna.odt\nDeletionDate=2026-12-01T10:00:00\n")

    def facts(self, **prefs):
        env = {"XDG_CURRENT_DESKTOP": "wayfire"}
        return health.collect(self.proc, self.sys, self.home, fake_run(OUTPUTS),
                              {"glass": True, "index_files": True, "ai_text": "", "ai_code": "", **prefs}, env, live=False)

    def close(self):
        self.dir.cleanup()


class Collect(unittest.TestCase):
    def setUp(self):
        lang.use("sv")
        self.machine = Machine()

    def tearDown(self):
        self.machine.close()

    def test_reads_memory_start_up_failures_heat_and_battery(self):
        f = self.machine.facts()
        self.assertEqual(f["klart"], "0.5.0~alpha20")
        self.assertEqual(f["boot_s"], 72.7)
        self.assertEqual(f["failed"], ["cups.service"])
        self.assertEqual(f["failed_user"], [])
        self.assertEqual(f["temp_c"], 91)
        self.assertEqual(f["battery_pct"], 50)
        self.assertAlmostEqual(f["available_gb"], 0.3, places=1)
        self.assertEqual(f["top_memory"], ["AI-modellen (llama-server) 3568 MiB", "firefox 792 MiB",
                                           "KLART skrivbordet (python3) 101 MiB", "AI-fönstret (python3) 77 MiB",
                                           "Ollama (ollama) 1464 MiB"])
        # Only what holds up the start, longest first, without disk names.
        self.assertEqual(f["delay"][0][1], 62.1)  # The swap on a missing disk, as in the report this came from.
        self.assertEqual(f["delay"][1:], [("apparmor.service", 2.2), ("NetworkManager.service", 0.4)])
        self.assertNotIn("bf717b17", str(f["delay"]))

    def test_how_and_when_the_computer_got_klart(self):
        with tempfile.TemporaryDirectory() as logs:
            logs = Path(logs)
            self.assertIsNone(health._installed(logs))
            (logs / "installer").mkdir()
            os.utime(logs / "installer", (0, 3 * 86400))
            self.assertEqual(health._installed(logs, now=5 * 86400 + 10), ("Debian", 2))
            (logs / "klart-install.log").write_text("")
            self.assertEqual(health._installed(logs)[0], "KLART")
        f = self.machine.facts()
        f["installed"] = ("KLART", 0)
        text = health.report(f, [])
        self.assertIn("Installerad med KLART:s installation i dag", text)
        self.assertIn("Fördröjer starten: ", text)
        self.assertIn("apparmor.service 2,2 s", text)
        self.assertIn("AI på grafikkortet: tillåtet", text)
        self.assertNotIn("Rapport-till-Anna", text)  # A file the AI window has open is never named.

    def test_the_graphics_card_and_the_last_measure_in_the_report(self):
        import accel
        machine = self.machine
        card = machine.sys / "devices/pci/0"
        card.mkdir(parents=True)
        (card / "vendor").write_text("0x10de\n")
        (card / "device").write_text("0x1c03\n")
        drivers = machine.sys / "drivers/nouveau"
        drivers.mkdir(parents=True)
        os.symlink(drivers, card / "driver")
        (machine.sys / "class/drm/card0").mkdir(parents=True)
        os.symlink(card, machine.sys / "class/drm/card0/device")
        accel.save_summary("processor 6,0 token/s · grafik 4,1 token/s · processorn väljs",
                           {"XDG_CACHE_HOME": str(machine.home / ".cache")})
        f = health.collect(machine.proc, machine.sys, machine.home, fake_run(OUTPUTS),
                           {"glass": True, "ai_gpu": "off"}, {"XDG_CACHE_HOME": str(machine.home / ".cache")}, live=False)
        self.assertTrue(f["gpus"][0].startswith("NVIDIA") and "Vulkan" in f["gpus"][0], f["gpus"])
        text = health.report(f, [])
        self.assertIn("AI på grafikkortet: av · senaste Mät: processor 6,0 token/s · grafik 4,1 token/s · processorn väljs",
                      text)

    def test_disk_names_never_reach_the_facts(self):
        f = self.machine.facts()
        self.assertNotIn("bf717b17", " ".join(f["slowest"]))
        self.assertIn("…", f["slowest"][0])

    def test_a_command_that_is_missing_or_hangs_leaves_a_gap(self):
        def broken(argv, **_):
            raise subprocess.TimeoutExpired(argv, 5)
        f = health.collect(self.machine.proc, self.machine.sys, self.machine.home, broken, {}, {}, live=True)
        self.assertIsNone(f["boot_s"])
        self.assertEqual(f["failed"], [])
        self.assertEqual(f["klart"], "?")


class Findings(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def facts(self, **over):
        base = dict(home_free_gb=80.0, home_total_gb=250.0, ram_gb=8.0, glass=True, desktop="wayfire",
                    available_gb=4.0, swap_gb=2.0, swap_used_gb=0.0, failed=[], boot_s=30.0, temp_c=55,
                    battery_pct=None, reboot_needed=False, updates_days=1, live=False, trash_mb=0,
                    thumbnails_mb=10, models_gb=0.0, ai_text="", ai_code="",
                    ai_fits=("qwen3.5:2b", "qwen2.5-coder:1.5b"))
        return {**base, **over}

    def keys(self, **over):
        return [f.key for f in health.findings(self.facts(**over))]

    def test_a_healthy_computer_gets_nothing(self):
        self.assertEqual(self.keys(), [])

    def test_a_full_disk_offers_the_trash_and_names_the_models(self):
        found = {f.key: f for f in health.findings(self.facts(home_free_gb=3.0, trash_mb=900, models_gb=6.0))}
        self.assertTrue(found["disk"].important)
        self.assertEqual(found["trash"].action, "empty_trash")
        self.assertEqual(found["models"].action, "")  # Removing a model is the person's choice in Inställningar → AI.

    def test_glass_off_only_on_small_wayfire_computers(self):
        self.assertIn("glass", self.keys(ram_gb=3.8))
        self.assertNotIn("glass", self.keys(ram_gb=3.8, desktop="labwc"))
        self.assertNotIn("glass", self.keys(ram_gb=3.8, glass=False))
        self.assertNotIn("glass", self.keys(ram_gb=16.0))

    def test_a_model_too_large_for_the_computer(self):
        self.assertIn("ai_model", self.keys(ai_text="qwen3.5:9b"))
        self.assertNotIn("ai_model", self.keys(ai_text="qwen3.5:0.8b"))

    def test_memory_failures_boot_heat_battery_and_updates(self):
        keys = self.keys(available_gb=0.2, failed=["cups.service"], boot_s=95.0, temp_c=90, battery_pct=41,
                         updates_days=12)
        for key in ("memory", "failed", "boot", "heat", "battery", "updates"):
            self.assertIn(key, keys)
        self.assertNotIn("updates", self.keys(updates_days=12, live=True))  # The live system does not update.

    def test_a_service_that_did_not_start_says_what_it_does(self):
        """cups.service is Utskrifter (cups): the work it does, with its unit name for whoever
        searches. An unknown one stays as it is. Visa logg shows systemctl's word on it."""
        self.assertEqual(health.service_name("cups.service"), "Utskrifter (cups)")
        self.assertEqual(health.service_name("my-own.service"), "my-own.service")
        found = health.findings(self.facts(failed=["cups.service", "x-own.service"], failed_user=["x-own.service"]))
        failed = next(f for f in found if f.key == "failed")
        self.assertEqual(failed.text, "Det här startade inte: Utskrifter (cups), x-own.service")
        self.assertEqual((failed.action, failed.units), ("service_log", (["cups.service"], ["x-own.service"])))
        self.assertEqual(health.status_command(failed.units, "klart-terminal"),
                         ["klart-terminal", "--hold", "systemctl", "status", "--no-pager", "--full", "--lines", "40",
                          "cups.service"])
        self.assertEqual(health.status_command(([], ["x-own.service"]), "klart-terminal")[:5],
                         ["klart-terminal", "--hold", "systemctl", "--user", "status"])
        lang.use("en")
        try:
            self.assertEqual(health.service_name("cups.service"), "Printing (cups)")
            english = next(f for f in health.findings(self.facts(failed=["bluetooth.service"])) if f.key == "failed")
            self.assertEqual(english.text, "This did not start: Bluetooth (bluetooth)")
        finally:
            lang.use("sv")
        settings = (ROOT / "desktop/healthsettings.py").read_text()
        self.assertIn("launch(win, *health.status_command(item.units, termopts.terminal()))", settings)

    def test_a_pending_restart_comes_before_old_updates(self):
        found = health.findings(self.facts(reboot_needed=True, updates_days=30))
        self.assertEqual([(f.key, f.action) for f in found], [("reboot", "restart")])

    def test_every_action_has_a_button_and_every_text_english(self):
        found = health.findings(self.facts(home_free_gb=1.0, trash_mb=500, thumbnails_mb=900, ram_gb=4.0,
                                           ai_code="qwen2.5-coder:14b", reboot_needed=True, available_gb=0.1,
                                           failed=["x.service"], boot_s=80, temp_c=99, battery_pct=10, models_gb=5,
                                           restarts=[("12:30", 139)]))
        self.assertEqual({f.action for f in found if f.action}, set(health.ACTIONS))
        lang.use("en")
        try:
            english = health.findings(self.facts(home_free_gb=1.0, trash_mb=500, temp_c=99))
            self.assertTrue(all(not any(c in f.text for c in "åäö") for f in english), [f.text for f in english])
        finally:
            lang.use("sv")


class Report(unittest.TestCase):
    def test_no_names_of_people_files_or_disks(self):
        lang.use("sv")
        machine = Machine()
        try:
            f = machine.facts()
            text = health.report(f, health.findings(f))
        finally:
            machine.close()
        for private in ("eddie", "visby", "anna", "bf717b17", os.uname().nodename):
            self.assertNotIn(private, text.lower())
        self.assertIn("KLART OS 0.5.0~alpha20", text)
        self.assertIn("cups.service", text)
        self.assertIn("[knapp: Stäng av glaset]", text)  # The AI can say which button does it.
        self.assertIn("4,1 GB", text)  # Swedish decimals.

    def test_the_claude_prompt_carries_the_report_and_the_way_back(self):
        prompt = health.claude_prompt("RAPPORT\n")
        self.assertIn("edtau/dev-klart-os", prompt)
        self.assertIn("klart-update", prompt)
        self.assertIn("fråga innan", prompt)
        self.assertIn("<hälsorapport>\nRAPPORT\n</hälsorapport>", prompt)


class Actions(unittest.TestCase):
    def test_clearing_previews_keeps_the_folder_and_frees_the_space(self):
        machine = Machine()
        try:
            freed = health.clear_thumbnails({}, machine.home)
            self.assertEqual(freed, 1000)
            self.assertEqual(list((machine.home / ".cache/thumbnails").iterdir()), [])
        finally:
            machine.close()

    def test_previews_through_a_link_are_left_alone(self):
        with tempfile.TemporaryDirectory() as base:
            keep = Path(base) / "keep"
            keep.mkdir()
            (keep / "photo.jpg").write_text("x")
            (Path(base) / ".cache").mkdir()
            (Path(base) / ".cache/thumbnails").symlink_to(keep)
            health.clear_thumbnails({}, base)
            self.assertTrue((keep / "photo.jpg").exists())

    def test_emptying_the_trash_and_saving_the_report_privately(self):
        machine = Machine()
        try:
            self.assertEqual(health.empty_trash({}, machine.home), 1)
            self.assertEqual(list((machine.home / ".local/share/Trash/files").iterdir()), [])
            path = health.save_report("rapport\n", {}, machine.home)
            self.assertEqual(path, machine.home / ".cache/klart/halsorapport.txt")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        finally:
            machine.close()


if __name__ == "__main__":
    unittest.main()


class RoundButton(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.home = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def found(self, *keys):
        kinds = {"trash": ("empty_trash", True), "heat": ("", True), "battery": ("", False),
                 "thumbnails": ("clear_thumbnails", False)}
        return [health.Finding(k, kinds[k][1], k, kinds[k][0]) for k in keys]

    def keys(self, items):
        return [item.key for item in items]

    def test_lights_for_what_klart_can_do_or_what_matters(self):
        shown = health.to_show(self.found("trash", "heat", "battery", "thumbnails"), {}, self.home)
        self.assertEqual(self.keys(shown), ["trash", "heat", "thumbnails"])  # Old battery alone: no light.

    def test_hidden_stays_dark_until_it_goes_away_and_comes_back(self):
        health.hide(self.found("trash", "heat"), {}, self.home)
        self.assertEqual(health.to_show(self.found("trash", "heat"), {}, self.home), [])
        self.assertEqual(self.keys(health.to_show(self.found("trash", "heat", "thumbnails"), {}, self.home)),
                         ["thumbnails"])  # Something new lights it again.
        self.assertEqual(health.to_show(self.found("heat"), {}, self.home), [])  # The trash was emptied: forgotten.
        self.assertEqual(self.keys(health.to_show(self.found("trash", "heat"), {}, self.home)), ["trash"])

    def test_a_broken_state_file_means_nothing_hidden(self):
        path = health.hidden_path({}, self.home)
        path.parent.mkdir(parents=True)
        path.write_text("{inte json")
        self.assertEqual(self.keys(health.to_show(self.found("trash"), {}, self.home)), ["trash"])
