"""Undan: where the windows go, in which order, and back again. No screen."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import aside  # noqa: E402
import wayfire  # noqa: E402

SCREEN = (0, 0, 1920, 1080)


def shown(place, screen=SCREEN):
    """How much of its width is on the screen."""
    x, _y, width, _height = place
    return max(0, min(x + width, screen[0] + screen[2]) - max(x, screen[0]))


class Layout(unittest.TestCase):
    def test_the_middle_and_its_two_neighbours(self):
        places = aside.layout(SCREEN, "abcde", "c")
        x, y, width, height = places["c"]
        self.assertEqual((x, x + width), (345, 1574))  # In the middle, with as much air on both sides.
        self.assertEqual({name: shown(place) for name, place in places.items()},
                         {"a": 0, "b": 207, "c": width, "d": 207, "e": 0})
        self.assertEqual({place[1:] for place in places.values()}, {(y, width, height)})  # Only moved, never resized.
        self.assertLess(places["a"][0] + width, 0)
        self.assertGreater(places["e"][0], 1920)

    def test_the_neighbours_never_touch_the_middle(self):
        for screen in ((0, 0, 1024, 600), (0, 0, 1280, 720), (1920, 0, 2560, 1440), (0, 0, 3840, 2160)):
            places = aside.layout(screen, "abc", "b")
            left, width = places["b"][0], places["b"][2]
            self.assertLessEqual(places["a"][0] + places["a"][2], left)
            self.assertGreaterEqual(places["c"][0], left + width)
            self.assertGreaterEqual(places["b"][1] + places["b"][3], screen[3] * .9)

    def test_a_small_screen_is_all_middle(self):
        self.assertEqual(aside.middle((0, 0, 700, 500))[2], 700)
        self.assertEqual(aside.edge((0, 0, 700, 500)), 0)

    def test_two_side_by_side(self):
        places = aside.layout(SCREEN, "abcd", "b", "c")
        self.assertEqual([shown(places[name]) for name in "ad"], [0, 0])
        self.assertEqual(places["b"][2], places["c"][2])
        self.assertEqual(places["c"][0] - places["b"][0] - places["b"][2], 16)
        self.assertEqual(aside.layout(SCREEN, "abcd", "c", "b")["b"], places["b"])  # Each on its own side.


class Order(unittest.TestCase):
    def setUp(self):
        self.line = aside.Line()
        self.line.see("abc", "a")

    def test_using_a_window_does_not_move_it_in_the_line(self):
        self.line.see("cab", "c")
        self.line.see("bca", "b")
        self.assertEqual((self.line.order, self.line.front, self.line.neighbours()), (["a", "b", "c"], "b", ("a", "c")))

    def test_a_new_one_comes_after_the_one_it_was_opened_from(self):
        self.line.see("nabc", "n")
        self.assertEqual(self.line.order, ["a", "n", "b", "c"])

    def test_one_that_closes_leaves_the_line(self):
        self.line.see("abc", "b")
        self.line.see("ac", "c")
        self.assertEqual((self.line.order, self.line.front), (["a", "c"], "c"))
        self.line.see("", None)
        self.assertEqual((self.line.order, self.line.front, self.line.step(1)), ([], None, None))

    def test_steps_stop_at_the_ends(self):
        self.assertEqual([self.line.step(1), self.line.step(1), self.line.step(1), self.line.step(-1)], ["b", "c", None, "b"])

    def test_compare_and_go_on(self):
        self.assertEqual(self.line.compare(1), "b")
        self.line.see("abc", "b")  # A click in the one beside keeps both there.
        self.assertEqual((self.line.front, self.line.beside, self.line.neighbours()), ("a", "b", (None, None)))
        self.assertIsNone(self.line.compare(1))
        self.line.compare(1)
        self.line.see("abc", "c")
        self.assertEqual((self.line.front, self.line.beside), ("c", None))


class Fake:
    """A Wayfire with three windows that remembers where they are."""

    def __init__(self):
        self.places = {1: (100, 100, 600, 400), 2: (300, 200, 800, 500), 3: (50, 50, 400, 300)}
        self.used, self.moves = [3, 2, 1], 0
        self.more = {}

    def views(self):
        return [{"id": n, "title": f"Fönster {n}", "app-id": "x", "parent": -1, "output-id": 1, **self.more.get(n, {}),
                 "geometry": dict(zip(("x", "y", "width", "height"), self.places[n]))} for n in self.used]

    def screens(self):
        return {1: SCREEN}

    def place(self, window, place):
        self.moves += 1
        self.places[window] = tuple(place)

    def focus(self, window):
        self.used.remove(window)
        self.used.insert(0, window)


class Moves(unittest.TestCase):
    def setUp(self):
        self.wayfire, self.names, self.later = Fake(), [], []
        self.before = dict(self.wayfire.places)
        self.glide = False
        self.aside = aside.Aside(self.wayfire, lambda left, right, _screen: self.names.append((left, right)),
                                 lambda _ms, call: self.later.append(call), lambda: self.glide)

    def test_in_place_at_once_and_still_when_nothing_changes(self):
        self.assertTrue(self.aside.look())
        self.assertEqual(self.names[-1], ("Fönster 2", None))
        self.assertEqual(shown(self.wayfire.places[2]), 207)
        moves = self.wayfire.moves
        self.assertFalse(self.aside.look())
        self.assertEqual(self.wayfire.moves, moves)

    def test_a_step_brings_the_neighbour_in(self):
        self.aside.look()
        middle = self.wayfire.places[3]
        self.aside.go(-1)
        self.assertEqual((self.wayfire.places[2], self.wayfire.used[0], self.names[-1]), (middle, 2, ("Fönster 1", "Fönster 3")))
        self.aside.go(-1)
        self.aside.go(-1)  # The end of the line.
        self.assertEqual((self.wayfire.used[0], self.names[-1]), (1, (None, "Fönster 2")))

    def test_it_glides_when_things_may_move(self):
        self.aside.look()
        self.glide, start, end = True, self.wayfire.places[2][0], self.wayfire.places[3][0]
        self.aside.go(-1)
        seen = [self.wayfire.places[2][0]]
        while self.later:
            self.later.pop(0)()
            seen.append(self.wayfire.places[2][0])
        self.assertEqual((len(seen), seen[-1], seen), (aside.Aside.STEPS, end, sorted(seen)))
        self.assertLess(start, seen[0])

    def test_a_question_a_film_and_a_game_are_left_alone(self):
        self.wayfire.more = {3: {"parent": 2}, 1: {"fullscreen": True}}
        size = {"width": 640, "height": 480}
        self.assertFalse(aside.stands_aside({"max-size": size, "min-size": size}))
        self.assertTrue(aside.stands_aside({"max-size": {"width": 0, "height": 0}, "min-size": {"width": 0, "height": 0}}))
        self.aside.look()
        self.assertEqual((self.wayfire.places[3], self.wayfire.places[1]), (self.before[3], self.before[1]))
        self.assertNotEqual(self.wayfire.places[2], self.before[2])

    def test_turned_off_every_window_stands_where_it_did(self):
        self.aside.look()
        self.aside.go(-1)
        self.aside.back()
        self.assertEqual((self.wayfire.places, self.names[-1]), (self.before, (None, None)))

    def test_the_keys_only_when_it_is_chosen(self):
        plain, chosen = wayfire.config(), wayfire.config(aside=True)
        self.assertIn("slot_l = <super> KEY_LEFT", plain)
        self.assertNotIn("aside", plain)
        self.assertNotIn("slot_l", chosen)
        self.assertIn("binding_beside_right = <super> <shift> KEY_RIGHT", chosen)
