"""Every fixture deck draws, and the drawing is legal, repeatable and name-independent.

Oracles: the gates (`gates.check`: nets read back from geometry equal the deck's nets, no
symbol overlap, no wire in a symbol), which share no code with the placer or the router;
byte equality of two runs; and a metamorphic relation: renaming a net changes no position.
"""
import glob, hashlib, json, os, re, unittest
from cktimg import draw, render_svg

DECKS = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "decks", "*.sp")))


def read(path):
    with open(path) as f:
        return f.read()


def drawn(deck):
    """What stands where in the drawing of a deck, as one hash."""
    schema = draw(deck).schema
    return hashlib.sha1(json.dumps([schema.get(k) for k in ("devices", "wires", "markers", "labels", "junctions", "ports")],
                                   sort_keys=True, default=str).encode()).hexdigest()


class Fixtures(unittest.TestCase):
    def test_there_are_fixtures(self):
        self.assertGreaterEqual(len(DECKS), 12)

    def test_each_drawing_is_legal(self):
        for path in DECKS:
            with self.subTest(deck=os.path.basename(path)):
                r = draw(read(path))
                self.assertEqual(r.findings, [])
                self.assertEqual(len(r.schema["devices"]), len(r.circuit.devs))

    def test_two_runs_give_the_same_bytes(self):
        for path in DECKS:
            with self.subTest(deck=os.path.basename(path)):
                text = read(path)
                a, b = draw(text), draw(text)
                self.assertEqual(render_svg(a.schema, a.circuit), render_svg(b.schema, b.circuit))

    def test_no_drawing_changes_that_no_new_statement_asks_to_change(self):
        """`drawn.json` was written at 515b449d: each deck with its statements, and with none."""
        with open(os.path.join(os.path.dirname(__file__), "drawn.json")) as f:
            before = json.load(f)
        for path in DECKS:
            text = read(path)
            for how, deck in (("with", text), ("without", re.sub(r"(?m)^\*@.*\n", "", text))):
                if "%s %s" % (os.path.basename(path), how) not in before:
                    continue                           # a deck added since
                with self.subTest(deck=os.path.basename(path), statements=how):
                    self.assertEqual(drawn(deck), before["%s %s" % (os.path.basename(path), how)])

    def test_renaming_an_inner_net_moves_nothing(self):
        text = read(os.path.join(os.path.dirname(__file__), "decks", "ota5.sp"))
        a = draw(text)
        b = draw(re.sub(r"\btail\b", "tail_node", text))
        place = lambda r: [(d["name"], d["x"], d["y"], sorted(d["terminals"].items())) for d in r.schema["devices"]]
        self.assertEqual(place(a), place(b))

    def test_a_part_that_hangs_from_the_image_of_a_stage_is_drawn(self):
        for load in ("C1 b 0 1p", "M3 b x 0 0 n", "M3 vdd x b 0 n"):
            with self.subTest(load=load):
                r = draw("M1 a in 0 0 n\nR1 vdd a 1k\nM2 b a 0 0 n\nR2 vdd b 1k\n%s\n" % load,
                         "stage one : m1 r1\nstage two : m2 r2\nmatch one two\n")
                self.assertEqual(r.findings, [])


if __name__ == "__main__":
    unittest.main()
