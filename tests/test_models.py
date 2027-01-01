"""The model store: which models are offered to which computer, chosen for what, and how they are fetched."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import ai  # noqa: E402
import create  # noqa: E402
import model  # noqa: E402
import models  # noqa: E402


class Store(unittest.TestCase):
    def test_every_model_can_be_fetched_and_chosen(self):
        self.assertEqual(len(models.BY_KEY), len(models.MODELS))
        uses = {key for key, _title, _about in models.USES}
        for item in models.MODELS:
            if item.key not in create.KINDS:  # Those two are not Ollama's, and never chosen for writing.
                self.assertRegex(item.key, r"^[a-z0-9._/-]+:[a-z0-9.]+$")
                self.assertTrue(model.valid("ai_text", item.key), item.key)
            self.assertTrue(item.uses and set(item.uses) <= uses, item.key)
            self.assertGreater(item.size, 0)

    def test_there_is_one_for_every_use_also_on_a_small_computer(self):
        for use, _title, _about in models.USES:
            shown = dict(models.groups(use, {}, 7.6))
            self.assertTrue(shown.get("Passar den här datorn"), use)

    def test_what_klart_picks_itself_fits(self):
        for name, ram, text, code in ai.TIERS:
            for key in (text, code):
                self.assertTrue(models.fits(models.SIZES[key], max(ram, 4) - 0.4), (name, key))

    def test_on_the_computer_first_then_the_recommended_then_the_large(self):
        shown = models.groups("skriva", {"dolphin3:8b": 1}, 7.6, {"qwen3.5:2b"})
        self.assertEqual([name for name, _found in shown], ["På datorn", "Passar den här datorn", "Kräver mer minne"])
        self.assertEqual([item.key for item in shown[0][1]], ["dolphin3:8b"])
        self.assertEqual(shown[1][1][0].key, "qwen3.5:2b")
        self.assertTrue(all(item.memory > 8 for item in shown[2][1]))

    def test_a_search_finds_by_maker_use_and_name(self):
        def found(text):
            return [item.key for item in models.MODELS if models.matches(item, text)]
        self.assertIn("gemma4:e2b", found("google"))
        self.assertIn("dolphin3:8b", found("utan spärrar"))
        self.assertIn("qwen2.5-coder:3b", found("coder mellan"))
        self.assertEqual(found("finns inte"), [])


class Choice(unittest.TestCase):
    advice = ai.Advice("Lagom", "qwen3.5:2b", "qwen2.5-coder:1.5b", [])

    def test_each_mode_has_a_model_of_its_own(self):
        prefs = {"ai_text": "dolphin3:8b", "ai_talk": "qwen3:4b"}
        used = {mode: ai.model_for(mode, prefs, self.advice) for mode in ai.SETTING}
        self.assertEqual(used, {"skriva": "dolphin3:8b", "datorn": "dolphin3:8b", "samtal": "qwen3:4b",
                                "kod": "qwen2.5-coder:1.5b", "bild": "qwen3.5:2b"})  # Dolphin cannot see.
        self.assertEqual(ai.own("samtal", prefs, self.advice), "dolphin3:8b")
        self.assertEqual(ai.model_for("bild", {"ai_text": "gemma4:e2b"}, self.advice), "gemma4:e2b")

    def test_the_smallest_is_not_asked_to_translate(self):
        self.assertFalse(models.translates("qwen3.5:0.8b"))
        self.assertTrue(models.translates("qwen3.5:2b") and models.translates("hf.co/someone/model:Q4_K_M"))

    def test_only_those_that_can_do_it_are_offered(self):
        self.assertFalse(models.suits("dolphin3:8b", "bild"))
        self.assertTrue(models.suits("gemma4:e2b", "bild"))
        self.assertFalse(models.suits("qwen2.5-coder:3b", "samtal"))
        self.assertTrue(models.suits("dolphin3:8b", "kod"))
        own = "hf.co/bartowski/Viking-7B-GGUF:Q4_K_M"
        self.assertTrue(models.suits(own, "skriva"))
        self.assertFalse(models.suits(own, "bild"))
        self.assertTrue(models.suits(own, "bild", {own: True}.get))
        self.assertEqual(models.title(own), "Viking-7B-GGUF:Q4_K_M")


    def test_another_that_is_here_answers_before_anyone_has_chosen(self):
        here = {"dolphin3:8b": 1, "qwen3:4b": 1, "qwen3-coder:30b": 1}
        self.assertEqual(models.instead("skriva", here, 7.6), "qwen3:4b")  # Dolphin 3 is too large here.
        self.assertEqual(models.instead("skriva", here, 16), "dolphin3:8b")
        self.assertIsNone(models.instead("bild", here, 16))
        self.assertIsNone(models.instead("kod", {"qwen3:4b": 1}, 16), "Kod still offers a model for code")
        self.assertIsNone(models.instead("skriva", {}, 16))


class Fetching(unittest.TestCase):
    def test_several_at_once_each_can_be_stopped_and_errors_are_kept(self):
        waiting, told = [], []

        class Client:
            def pull(self, name, progress, cancelled):
                progress(1, 4, "")
                if name == "fel":
                    raise ai.Unavailable("Inget nät.")
                return not cancelled()
        fetching = models.Fetching(Client, told.append, waiting.append)
        self.assertTrue(fetching.start("a:1") and fetching.start("b:1"))
        self.assertFalse(fetching.start("a:1"), "the same one twice")
        fetching.stop("b:1")
        self.assertTrue(fetching.busy("a:1") and fetching.busy("b:1"))
        for work in waiting:
            work()
        self.assertEqual(fetching.now, {})
        waiting.clear()
        fetching.start("fel")
        waiting[0]()
        self.assertFalse(fetching.busy("fel"))
        self.assertEqual(fetching.now["fel"]["error"], "Inget nät.")
        self.assertTrue(fetching.start("fel"), "and tried again")


class Asking(unittest.TestCase):
    def test_a_model_that_cannot_be_told_not_to_think_is_asked_plainly(self):
        client, asked = ai.Ollama(), []

        def stream(_path, body, timeout):
            asked.append("think" in body)
            if "think" in body:
                raise ai.Unavailable('"x" does not support thinking')
            yield {"message": {"content": "Hej"}, "done": True}
        client.stream = stream
        self.assertEqual(client.chat("x", []), "Hej")
        self.assertEqual(asked, [True, False])


if __name__ == "__main__":
    unittest.main()
