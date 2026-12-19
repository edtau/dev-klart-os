from pathlib import Path
from unittest import TestCase
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import matning  # noqa: E402

MEMINFO = "MemTotal:        3584000 kB\nMemFree:          900000 kB\nMemAvailable:    2560000 kB\nBuffers: 1 kB\n"


class Measurements(TestCase):
    def test_percentile_and_timing(self):
        values = list(range(1, 101))
        self.assertEqual(matning.percentile(values, .95), 95)
        self.assertEqual(matning.percentile([7], .95), 7)
        ticks = iter(x / 1000 for x in range(0, 2000, 2))  # every call 2 ms apart
        calls = []
        med, p95, result = matning.timed(lambda: calls.append(1) or "ok", clock=lambda: next(ticks))
        self.assertEqual((len(calls), result), (35, "ok"))
        self.assertAlmostEqual(med, 2.0)
        self.assertAlmostEqual(p95, 2.0)

    def test_memory_and_cpu(self):
        self.assertAlmostEqual(matning.used_mib(MEMINFO), 1000.0)
        before = matning.cpu_times("cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 1 1 1")
        after = matning.cpu_times("cpu  110 0 110 1780 0 0 0 0 0 0\n")
        self.assertEqual(before, (200, 1000))
        self.assertAlmostEqual(matning.cpu_percent(before, after), 2.0)
        self.assertEqual(matning.cpu_percent(before, before), 0.0)
        reads = iter(["cpu  100 0 100 800 0 0 0 0\n", "cpu  110 0 110 1780 0 0 0 0\n", MEMINFO])
        slept = []
        memory, cpu = matning.idle(5, read=lambda p: next(reads), sleep=slept.append)
        self.assertEqual((round(memory), round(cpu, 1), slept), (1000, 2.0, [5]))

    def test_report_and_file(self):
        text = matning.report((4.21, 6.9, (120, 40)), 812.4, 0.731, "Startup finished in 9s", 60)
        self.assertIn("METRIC sok_median_ms 4.2\n", text)
        self.assertIn("METRIC sok_p95_ms 6.9\n", text)
        self.assertIn("METRIC tomgang_minne_mib 812\n", text)
        self.assertIn("METRIC tomgang_cpu_procent 0.73\n", text)
        self.assertIn("METRIC start Startup finished in 9s\n", text)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a/matning.txt"
            matning.write(path, text)
            self.assertEqual(path.read_text(), text)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_startup_without_systemd(self):
        def missing(*a, **k):
            raise OSError("no")
        self.assertEqual(matning.startup(run=missing), "")

    def test_tool_measures_the_real_search_list(self):
        tool = (ROOT / "packaging/klart-matning").read_text()
        self.assertIn('launcher["search_entries"]()', tool)
        launcher = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn("entries, apps = search_entries()", launcher)
