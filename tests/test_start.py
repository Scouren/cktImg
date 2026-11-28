"""`start=`: a previous placement given back, so kept devices stay where they stand.

Oracles: the previous placement itself (the test reads each kept device's position and
orientation from it and requires the same in the new drawing, exactly); the gates
(`r.findings`, which share no code with the placer); the deck the test edits by hand (which
devices are new, which are gone); and the rule that no read-back carries a coordinate.
"""
import json, os, re, unittest
from cktimg import draw, place

with open(os.path.join(os.path.dirname(__file__), "decks", "ota5.sp")) as _f:
    DECK = _f.read()
ADD = DECK.replace(".ends", "Rl vout vss 10k\nCl vout vss 1p\nX9 vout vss p q mystery\n.ends")


def kept(r, start, names):
    """{name: (x, y, orient)} of `names` in drawing r and in the previous placement."""
    now = {d["name"]: (d["x"], d["y"], d["orient"]) for d in r.schema["devices"]}
    then = {d["name"]: (d["x"], d["y"], d["orient"]) for d in start["devices"]}
    return {n: now[n] for n in names}, {n: then[n] for n in names}


class AddOnly(unittest.TestCase):
    def setUp(self):
        self.first = draw(DECK)
        self.start = json.loads(json.dumps(self.first.schema))      # as a program keeps it: plain data
        self.old = [d["name"] for d in self.start["devices"]]

    def test_new_two_pin_parts_and_blocks_leave_every_kept_device_where_it_stood(self):
        r = draw(ADD, start=self.start)
        a, b = kept(r, self.start, self.old)
        self.assertEqual(a, b)
        self.assertEqual(r.findings, [])
        self.assertEqual({d["name"] for d in r.schema["devices"]} - set(self.old), {"Rl", "Cl", "X9"})
        self.assertEqual((r.start["mode"], r.start["moved"]), ("added", []))

    def test_the_same_deck_again_is_the_same_drawing(self):
        r = draw(DECK, start=self.start)
        a, b = kept(r, self.start, self.old)
        self.assertEqual(a, b)
        self.assertEqual(r.findings, [])
        self.assertEqual(r.start["mode"], "added")

    def test_a_removed_two_pin_part_is_fine(self):
        r = draw(DECK.replace("Iref vdd vb 10u\n", "Iref vdd vb 10u\nRq vb vss 1k\n"))   # a start that has Rq
        start = json.loads(json.dumps(r.schema))
        r2 = draw(DECK, start=start)
        self.assertEqual(r2.start["mode"], "added")
        a, b = kept(r2, start, self.old)
        self.assertEqual(a, b)

    def test_place_takes_it_and_reports_it(self):
        p, rep = place(ADD, start=self.start)
        json.dumps(rep)
        self.assertEqual((rep["start"], rep["moved"]), ("added", []))
        self.assertIn("start:", rep["read_back"])


class Reseeded(unittest.TestCase):
    def setUp(self):
        self.start = json.loads(json.dumps(draw(DECK).schema))

    def test_a_new_transistor_draws_afresh_with_the_kept_gate_sides(self):
        deck = DECK.replace(".ends", "M9 vout vb vss vss nch\n.ends")
        r = draw(deck, start=self.start)
        self.assertEqual(r.findings, [])
        self.assertEqual(r.start["mode"], "reseeded")
        then = {d["name"]: d["orient"] for d in self.start["devices"] if d["orient"].get("upright") and "gate" in d["orient"]}
        now = {d["name"]: d["orient"] for d in r.schema["devices"]}
        for name, o in then.items():
            if now[name].get("upright") and "gate" in now[name]:
                self.assertEqual(now[name]["gate"], o["gate"], name)

    def test_a_removed_transistor_draws_afresh_and_says_who_moved(self):
        r = draw(DECK.replace("M8 vb vb vss vss nch\n", ""), start=self.start)
        self.assertEqual(r.findings, [])
        self.assertEqual(r.start["mode"], "reseeded")
        moved = set(r.start["moved"])
        now = {d["name"]: (d["x"], d["y"], d["orient"]) for d in r.schema["devices"]}
        for d in self.start["devices"]:
            if d["name"] in now:
                self.assertEqual(d["name"] in moved, now[d["name"]] != (d["x"], d["y"], d["orient"]), d["name"])

    def test_a_changed_master_draws_afresh(self):
        s = json.loads(json.dumps(self.start))
        next(d for d in s["devices"] if d["name"] == "M1")["master"] = "other"
        r = draw(DECK, start=s)
        self.assertEqual(r.start["mode"], "reseeded")
        self.assertEqual(r.findings, [])

    def test_the_read_back_names_the_moved_devices_and_no_coordinate(self):
        _, rep = place(DECK.replace("M8 vb vb vss vss nch\n", ""), start=self.start)
        line = next(l for l in rep["read_back"].splitlines() if l.strip().startswith("start:"))
        for name in rep["moved"]:
            self.assertIn(name, line)
        self.assertNotRegex(rep["read_back"], r"\d+\s*,\s*\d+")


class Bad(unittest.TestCase):
    def test_a_start_that_is_not_a_placement_raises(self):
        for bad in ([], {"devices": 3}, {"nope": 1}, "x"):
            with self.assertRaises(ValueError):
                draw(DECK, start=bad)

    def test_no_start_no_change(self):
        self.assertIsNone(draw(DECK).start["mode"])


if __name__ == "__main__":
    unittest.main()
