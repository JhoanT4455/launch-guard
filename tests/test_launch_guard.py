import contextlib
import io
import unittest
from pathlib import Path

from launch_guard import Limits, collisions, harm, health, main, split

EXAMPLES = Path(__file__).parent.parent / "examples"
BASE = {"name": "one", "page": "product", "element": "buy box", "audience": "all", "start": "2027-01-04", "end": "2027-01-18"}
GOOD = {"visitors": 5000, "add_to_cart": 400, "checkouts": 200, "js_errors": 10, "lcp_ms": 2100}


def levels(findings):
    return {f.check: f.level for f in findings}


class Collisions(unittest.TestCase):
    def check(self, **change):
        return collisions([BASE, {**BASE, "name": "two", **change}])[0].level

    def test_same_element_stops(self):
        self.assertEqual(self.check(), "STOP")

    def test_same_page_warns(self):
        self.assertEqual(self.check(element="gallery"), "WARN")

    def test_these_do_not_collide(self):
        for change in ({"page": "cart"}, {"start": "2027-01-19", "end": "2027-02-01"}):
            with self.subTest(change):
                self.assertEqual(self.check(**change), "OK")

    def test_last_day_still_counts(self):
        self.assertEqual(self.check(start="2027-01-18", end="2027-02-01"), "STOP")

    def test_different_audiences_do_not_collide_but_all_includes_everyone(self):
        phone, desktop = {**BASE, "audience": "phone"}, {**BASE, "name": "two", "audience": "desktop"}
        self.assertEqual(collisions([phone, desktop])[0].level, "OK")
        self.assertEqual(self.check(audience="phone"), "STOP")

    def test_exclusion_group_solves_it(self):
        a, b = {**BASE, "exclusion_group": "g1"}, {**BASE, "name": "two", "exclusion_group": "g1"}
        self.assertEqual(collisions([a, b])[0].level, "OK")


class Health(unittest.TestCase):
    def test_equal_versions_pass(self):
        self.assertEqual(set(levels(health(GOOD, GOOD)).values()), {"OK"})

    def test_split(self):
        self.assertEqual(split(5000, 5100).level, "OK")
        self.assertEqual(split(5000, 5600).level, "STOP")
        self.assertEqual(split(5000, 0).level, "STOP")

    def test_empty_version_does_not_crash(self):
        self.assertEqual(levels(health(GOOD, {**GOOD, "visitors": 0})), {"split": "STOP"})

    def test_each_problem_is_found_alone(self):
        cases = {"add to cart": ({"add_to_cart": 300}, "STOP"), "checkout": ({"checkouts": 130}, "STOP"),
                 "script errors": ({"js_errors": 90}, "STOP"), "speed": ({"lcp_ms": 2600}, "WARN")}
        for check, (change, level) in cases.items():
            with self.subTest(check):
                result = levels(health(GOOD, {**GOOD, **change}))
                self.assertEqual(result.pop(check), level)
                self.assertEqual(set(result.values()), {"OK"})

    def test_a_better_version_is_not_called_a_winner(self):
        finding = harm("add to cart", (400, 5000), (600, 5000))
        self.assertEqual(finding.level, "OK")
        self.assertNotIn("win", finding.detail)

    def test_few_visitors_means_wait(self):
        self.assertEqual(harm("x", (5, 100), (0, 100)).level, "WAIT")
        self.assertEqual(harm("x", (5, 100), (0, 100), Limits(min_visitors=50)).level, "OK")

    def test_broken_tracking_is_a_warning(self):
        self.assertEqual(harm("x", (0, 900), (0, 900)).level, "WARN")


class CommandLine(unittest.TestCase):
    def test_exit_codes(self):
        for command, code in (("before", 1), ("after", 1)):
            with self.subTest(command), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([command, str(EXAMPLES / f"{command}.json")]), code)


if __name__ == "__main__":
    unittest.main()
