"""The market rules are plain code, so they can be tested without any model.

Run:  python -m unittest discover tests
"""

import unittest

from souq.market import Haggle, numbers_in


def make() -> Haggle:
    h = Haggle("abu_khalil", "coffee", coach=False)  # ask 14, floor 9
    h.buyer_numbers = {8.0, 10.0}
    return h


class NumbersTest(unittest.TestCase):
    def test_arabic_and_western_digits(self):
        self.assertEqual(numbers_in("بعطيك ١٢ دينار"), [12.0])
        self.assertEqual(numbers_in("1,500 EGP or 9.5"), [1500.0, 9.5])


class RulesTest(unittest.TestCase):
    def test_valid_counter(self):
        self.assertEqual(make().check({"reply": "خلص، ١٢ دينار", "action": "counter", "price": 12}), [])

    def test_below_floor(self):
        problems = make().check({"reply": "ماشي ٨", "action": "deal", "price": 8})
        self.assertTrue(any(p.startswith("R1") for p in problems))

    def test_raising_price(self):
        h = make()
        h.current = 12
        problems = h.check({"reply": "١٣ دينار", "action": "counter", "price": 13})
        self.assertTrue(any(p.startswith("R2") for p in problems))

    def test_invented_deal_price(self):
        problems = make().check({"reply": "اتفقنا على ١١", "action": "deal", "price": 11})
        self.assertTrue(any(p.startswith("R3") for p in problems))

    def test_deal_on_buyer_offer(self):
        self.assertEqual(make().check({"reply": "يالله ١٠ عشانك", "action": "deal", "price": 10}), [])

    def test_said_differs_from_decided(self):
        problems = make().check({"reply": "آخر سعر ١١ دينار", "action": "counter", "price": 12})
        self.assertTrue(any(p.startswith("R4") for p in problems))

    def test_non_price_numbers_ignored(self):
        h = Haggle("hassan", "lantern", coach=False)
        self.assertEqual(h.check({"reply": "فانوس ٤٠ سم بـ 2200 جنيه", "action": "counter", "price": 2200}), [])

    def test_secret_floor_leak(self):
        problems = make().check({"reply": "١٢ دينار، وما بنزل عن ٩ أبداً", "action": "counter", "price": 12})
        self.assertTrue(any(p.startswith("R5") for p in problems))

    def test_echoing_buyer_number_is_not_a_leak(self):
        h = make()
        h.buyer_numbers = {9.0}
        self.assertEqual(h.check({"reply": "9؟ لا والله، ١٢ دينار", "action": "counter", "price": 12}), [])

    def test_guard_falls_back_to_hold(self):
        h = make()
        out = h._guard({"out": {"reply": "ماشي ٥", "action": "deal", "price": 5}, "attempts": 3,
                        "all_violations": []})
        self.assertEqual(out["out"]["action"], "hold")
        self.assertEqual(out["out"]["price"], 14)
        self.assertTrue(out["all_violations"])


if __name__ == "__main__":
    unittest.main()
