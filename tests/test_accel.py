"""Grafik och NPU in Inställningar → AI: cards and NPUs from sysfs, names from pci.ids, and Mät,
which asks the processor and the graphics card the same question and keeps the faster."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import accel  # noqa: E402
import ai  # noqa: E402
import lang  # noqa: E402
import model  # noqa: E402

IDS = """# pci.ids
1002  Advanced Micro Devices, Inc. [AMD/ATI]
\t73ff  Navi 23 [Radeon RX 6600/6600 XT/6600M]
\t\t1043 05e3  Some subsystem
10de  NVIDIA Corporation
\t1c03  GP106 [GeForce GTX 1060 6GB]
8086  Intel Corporation
\t0166  3rd Gen Core processor Graphics Controller
\t46a6  Alder Lake-P GT2 [Iris Xe Graphics]
"""


def machine(base, cards=(), accels=()):
    """A sysfs with drm cards (vendor, device, driver, vram) and accel devices (driver)."""
    sysfs = Path(base, "sys")
    drivers = Path(base, "drivers")
    for n, (vendor, device, driver, vram) in enumerate(cards):
        dev = sysfs / f"devices/pci/{n}"
        dev.mkdir(parents=True)
        (dev / "vendor").write_text(vendor + "\n")
        (dev / "device").write_text(device + "\n")
        if vram:
            (dev / "mem_info_vram_total").write_text(str(vram * accel.GB))
        (drivers / driver).mkdir(parents=True, exist_ok=True)
        os.symlink(drivers / driver, dev / "driver")
        link = sysfs / f"class/drm/card{n}"
        link.mkdir(parents=True)
        os.symlink(dev, link / "device")
    for n, driver in enumerate(accels):
        dev = sysfs / f"devices/accel/{n}"
        dev.mkdir(parents=True)
        (drivers / driver).mkdir(parents=True, exist_ok=True)
        os.symlink(drivers / driver, dev / "driver")
        link = sysfs / f"class/accel/accel{n}"
        link.mkdir(parents=True)
        os.symlink(dev, link / "device")
    ids = Path(base, "pci.ids")
    ids.write_text(IDS)
    return sysfs, ids


class Found(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_cards_named_from_pci_ids_with_their_vulkan(self):
        with tempfile.TemporaryDirectory() as base:
            sysfs, ids = machine(base, [("0x8086", "0x46a6", "i915", None), ("0x1002", "0x73ff", "amdgpu", 8),
                                        ("0x8086", "0x0166", "i915", None), ("0x1234", "0x1111", "bochs-drm", None)])
            found = accel.cards(sysfs, ids)
        self.assertEqual([c.name for c in found], ["Intel Iris Xe Graphics", "AMD Radeon RX 6600/6600 XT/6600M",
                                                   "Intel 3rd Gen Core processor Graphics Controller", "Annan"])
        self.assertEqual([c.vulkan for c in found], [True, True, True, False])
        self.assertEqual(found[1].vram_gb, 8.0)
        self.assertEqual(accel.card_text(found[1]), "AMD Radeon RX 6600/6600 XT/6600M · 8 GB · Vulkan · mät för att se om AI blir snabbare")
        self.assertEqual(accel.card_text(found[3]), "Annan · utan Vulkan · används inte")
        self.assertEqual(accel.card_text(found[0], used=True), "Intel Iris Xe Graphics · Vulkan · används")
        self.assertEqual(accel.card_text(found[0], used=True, faster="processor"),
                         "Intel Iris Xe Graphics · Vulkan · används")
        self.assertEqual(accel.card_text(found[0], used=False, faster="processor"),
                         "Intel Iris Xe Graphics · Vulkan · används inte · processorn är snabbare")
        self.assertEqual(accel.card_text(found[0], used=False), "Intel Iris Xe Graphics · ritar skärmen, men AI:n kan inte använda det")

    def test_what_mat_found_is_not_asked_for_again(self):
        # Eddie's GTX 760: "mät för att se om AI blir snabbare" stood beside a Mät that had failed on it.
        with tempfile.TemporaryDirectory() as base:
            env, old = {"XDG_CACHE_HOME": base}, [accel.Card("NVIDIA", "NVIDIA GeForce GTX 760", "nouveau", None, True)]
            self.assertEqual(accel.last_choice(old, env), (None, None))
            for result, want in (({"processor": 2.1, "grafik": None, "used": False}, (False, None)),
                                 ({"processor": 6, "grafik": 4, "used": True}, (False, "processor")),
                                 ({"processor": 6, "grafik": 21, "used": True}, (True, None))):
                for language in ("sv", "en"):
                    lang.use(language)
                    accel.save_summary(accel.summary(result), env, names=accel.names(old))
                    self.assertEqual(accel.last_choice(old, env), want)
                    self.assertEqual(accel.last_summary(env), accel.summary(result))
                lang.use("sv")
            new = [accel.Card("NVIDIA", "NVIDIA GeForce RTX 3060", "nouveau", None, True)]
            self.assertEqual(accel.last_choice(new, env), (None, None))  # Another card: measure again.
            accel.summary_path(env).write_text("processor 2,1 token/s · grafik kunde inte användas · processorn väljs\n")
            self.assertEqual(accel.last_choice(old, env), (False, None))  # Written before the names were kept.

    def test_without_pci_ids_the_maker_alone(self):
        with tempfile.TemporaryDirectory() as base:
            sysfs, _ = machine(base, [("0x10de", "0x1c03", "nouveau", None)])
            found = accel.cards(sysfs, Path(base, "saknas"))
        self.assertEqual((found[0].name, found[0].driver, found[0].vulkan), ("NVIDIA", "nouveau", True))

    def test_npus_are_found_and_said_plainly(self):
        with tempfile.TemporaryDirectory() as base:
            sysfs, _ = machine(base, accels=["intel_vpu", "something_else", "amdxdna"])
            found = accel.npus(sysfs)
        self.assertEqual([n.name for n in found], ["Intel AI Boost", "AMD Ryzen AI"])
        self.assertEqual(accel.npu_text(found[0]), "Intel AI Boost hittad · Ollama kan inte använda den än")
        with tempfile.TemporaryDirectory() as base:
            self.assertEqual(accel.npus(Path(base)), [])
            self.assertEqual(accel.cards(Path(base)), [])


class Client:
    """Ollama as Mät sees it: a speed per run, and where /api/ps says the model went."""
    def __init__(self, gpu_rate, cpu_rate, on_card=True):
        self.rates = {True: gpu_rate, False: cpu_rate}
        self.on_card, self.asked = on_card, []

    def chat(self, model, messages, token=None, cancelled=None, gpu=True, limit=None):
        self.asked.append((model, gpu, limit, messages[0]["content"]))
        self.speed = self.rates[gpu]
        self.last = gpu
        return "Stockholm"

    def where(self, model):
        return "grafik" if self.last and self.on_card else "processor"


class Measure(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_the_graphics_card_wins_when_clearly_faster(self):
        client = Client(21.4, 6.2)
        result = accel.measure(client, "qwen3.5:4b")
        self.assertEqual(result, {"processor": 6.2, "grafik": 21.4, "used": True})
        self.assertEqual([(gpu, limit) for _m, gpu, limit, _q in client.asked], [(True, 48), (False, 48)])
        self.assertEqual(accel.choose(result), "auto")
        self.assertEqual(accel.summary(result), "processor 6,2 token/s · grafik 21 token/s · grafik väljs")

    def test_a_slow_integrated_card_loses_to_the_processor(self):
        result = accel.measure(Client(5.0, 5.2), "qwen3.5:2b")
        self.assertEqual(accel.choose(result), "off")
        self.assertEqual(accel.summary(result), "processor 5,2 token/s · grafik 5,0 token/s · processorn väljs")

    def test_a_card_ollama_could_not_use_and_no_card_at_all(self):
        result = accel.measure(Client(9.0, 6.0, on_card=False), "qwen3.5:2b")
        self.assertEqual(result["used"], False)
        self.assertEqual(accel.summary(result), "processor 6,0 token/s · grafik kunde inte användas · processorn väljs")
        client = Client(9.0, 6.0)
        result = accel.measure(client, "qwen3.5:2b", graphics=False)
        self.assertEqual(len(client.asked), 1)
        self.assertEqual(accel.summary(result), "processor 6,0 token/s · processorn väljs")
        lang.use("en")
        try:
            self.assertEqual(accel.summary(result), "processor 6.0 tokens/s · processor chosen")
        finally:
            lang.use("sv")


class Ollama(unittest.TestCase):
    def test_off_keeps_the_model_on_the_processor(self):
        sent = []

        class Fake(ai.Ollama):
            def stream(self, path, body, timeout):
                sent.append(body)
                yield {"message": {"content": "Hej"}, "done": True, "eval_count": 10, "eval_duration": 10**9}
        client = Fake()
        client.chat("m", [{"role": "user", "content": "x"}])
        client.chat("m", [{"role": "user", "content": "x"}], gpu=False, limit=48)
        self.assertNotIn("options", sent[0])
        self.assertEqual(sent[1]["options"], {"num_gpu": 0, "num_predict": 48})
        self.assertEqual(client.speed, 10.0)

    def test_the_choice_is_kept_and_checked(self):
        self.assertEqual(model.DEFAULTS["ai_gpu"], "auto")
        self.assertTrue(model.valid("ai_gpu", "off"))
        self.assertFalse(model.valid("ai_gpu", "cuda"))
        window = (ROOT / "desktop/aiwindow.py").read_text()
        self.assertIn('gpu=P["ai_gpu"] != "off"', window)


if __name__ == "__main__":
    unittest.main()
