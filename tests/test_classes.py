"""Switches, op-amps and blocks the caller knows by terminal role; captions; `mirror`.

Oracles: the nets each test writes by hand (which node each role is on); the gates (`findings`,
read from geometry); the SVG's own text elements (what a reader sees written); for an op-amp,
the textbook figure's facts (the inverting input above the other, the outputs right of the
inputs, the supply above the triangle and the ground below it); for `mirror`, the figure of a
fully differential path: each part of the - half straight under its twin of the + half, both
an equal distance from one level line. No expected value is taken from a run of the code.
"""
import re, unittest
from collections import namedtuple
from cktimg import draw, place, render_svg, read_back

Dev = namedtuple("Dev", "cls polarity terminals roles tags")
SW = Dev("switch", "", ("a", "b", "ck", "ckb", "vdd", "vss"), ("a", "b", "clock", "clock_b", "supply", "ground"), ())
FD = Dev("opamp", "", ("ip", "im", "op", "om", "cm", "vdd", "vss"), ("inp", "inn", "outp", "outn", "cmfb", "supply", "ground"), ())
DECK = """* a sampling switch into a fully differential amplifier
.subckt sw a b ck ckb vdd vss
.ends
.subckt amp ip im op om cm vdd vss
.ends
X1 in x phi phib vdd 0 sw
C1 x m 1p
X2 p m op om vcm vdd 0 amp
R1 p 0 1k
C2 op 0 1p
C3 om 0 1p
"""


def texts(svg):
    return re.findall(r"<text[^>]*>([^<]*)</text>", svg)


class Switch(unittest.TestCase):
    def setUp(self):
        self.r = draw(DECK, "net vdd : supply\nflow in -> x1 -> c1 -> x2", devices={"sw": SW, "amp": FD})
        self.d = next(d for d in self.r.schema["devices"] if d["name"] == "X1")

    def test_a_switch_is_its_channel_and_the_rest_is_named(self):
        self.assertEqual(self.d["type"], "ideal-switch")
        self.assertEqual(self.d["nets"], {"1": "in", "2": "x"})
        self.assertEqual(self.d["clock"], ["phi"])
        self.assertEqual(self.r.findings, [])

    def test_its_label_is_its_clock_and_a_caption_replaces_it(self):
        self.assertIn("phi", texts(render_svg(self.r.schema, self.r.circuit)))
        r = draw(DECK, "", devices={"sw": SW, "amp": FD}, captions={"X1": "φs", "C1": ["1 pF"]})
        t = texts(render_svg(r.schema, r.circuit))
        self.assertIn("φs", t)
        self.assertIn("1 pF", t)
        self.assertNotIn("phi", t)

    def test_with_a_callers_symbol_the_clock_and_rails_come_back_where_its_pins_are(self):
        pins = [{"name": n, "x": x, "y": y} for n, x, y in
                (("a", -20, 0), ("b", 20, 0), ("ck", -10, -20), ("ckb", 10, -20), ("vdd", 0, -20), ("vss", 0, 20))]
        sym = {"unit": 40, "masters": {"sw": {"pins": pins, "box": [-20, -10, 20, 10]}}}
        p, rep = place(DECK, "", devices={"sw": SW, "amp": FD}, symbols=sym)
        d = next(d for d in p["devices"] if d["name"] == "X1")
        self.assertEqual(d["symbol_from"], "master")
        self.assertEqual({d["symbol"]["names"][k]: n for k, n in d["nets"].items()},
                         {"a": "in", "b": "x", "ck": "phi", "ckb": "phib", "vdd": "vdd", "vss": "0"})
        self.assertTrue(rep["legal"], rep["findings"])


class OpAmp(unittest.TestCase):
    def setUp(self):
        self.r = draw(DECK, "net vdd : supply\nnet vcm : bias", devices={"sw": SW, "amp": FD})
        self.d = next(d for d in self.r.schema["devices"] if d["name"] == "X2")

    def test_fully_differential_by_roles(self):
        t = self.d["terminals"]
        self.assertEqual(self.d["type"], "opamp")
        self.assertEqual(self.d["nets"], {"ip": "p", "im": "m", "op": "op", "om": "om", "cm": "vcm", "vdd": "vdd", "vss": "0"})
        self.assertLess(t["im"][1], t["ip"][1])                     # the inverting input on top
        self.assertLess(t["op"][1], t["om"][1])                     # the output in phase with it beside it
        self.assertLess(max(t["ip"][0], t["im"][0]), min(t["op"][0], t["om"][0]))
        self.assertLess(t["vdd"][1], min(t["ip"][1], t["im"][1]))
        self.assertGreater(t["vss"][1], max(t["ip"][1], t["im"][1]))
        self.assertEqual(self.r.findings, [])

    def test_signs_are_written(self):
        t = texts(render_svg(self.r.schema, self.r.circuit))
        self.assertGreaterEqual(t.count("+"), 2)
        self.assertGreaterEqual(t.count("−"), 2)

    def test_two_outputs_are_found_without_roles(self):
        r = draw(".subckt fd inp inn outp outn vdd vss\n.ends\nX1 a b c d vdd 0 fd\nR1 a 0 1k\nR2 b 0 1k\nR3 c 0 1k\nR4 d 0 1k\n")
        self.assertEqual(r.schema["devices"][0]["type"], "opamp")
        t = r.schema["devices"][0]["terminals"]
        self.assertLess(t["outp"][1], t["outn"][1])

    def test_a_block_by_roles(self):
        blk = Dev("block", "", ("a", "b", "y"), ("right", "left", "bottom"), ())
        r = draw(".subckt cell a b y\n.ends\nX1 p q r cell\nR1 p 0 1k\nR2 q 0 1k\nR3 r 0 1k\n", devices={"cell": blk})
        t = r.schema["devices"][0]["terminals"]
        self.assertGreater(t["a"][0], t["b"][0])
        self.assertGreater(t["y"][1], max(t["a"][1], t["b"][1]))
        self.assertEqual(r.findings, [])


MIRROR = """* a differential sampler: + half above the amplifier, - half its mirror image below
.subckt amp ip im op om
.ends
R1 vip ap 50
X1 ap xp phi phib vdd 0 sw
C1 xp m 1p
R2 vin an 50
X2 an xn phi phib vdd 0 sw
C2 xn p 1p
X9 p m op om amp
X3 op outp phh phhb vdd 0 sw
C3 outp 0 1p
X4 om outn phh phhb vdd 0 sw
C4 outn 0 1p
"""
HALF = "net phi phib phh phhb : clock\nstage up : r1 x1 c1 x3 c3\nstage down : r2 x2 c2 x4 c4\n"


class Mirror(unittest.TestCase):
    def test_the_lower_half_is_the_image_of_the_upper_one(self):
        amp = Dev("opamp", "", ("ip", "im", "op", "om"), ("inp", "inn", "outp", "outn"), ())
        r = draw(MIRROR, HALF + "mirror up down\nflow vip -> r1 -> x1 -> c1 -> x9 -> x3 -> outp", devices={"sw": SW, "amp": amp})
        self.assertEqual(r.findings, [])
        at = {d["name"]: (d["x"], d["y"]) for d in r.schema["devices"]}
        mids = set()
        for u, w in (("R1", "R2"), ("X1", "X2"), ("C1", "C2"), ("X3", "X4"), ("C3", "C4")):
            self.assertEqual(at[u][0], at[w][0], (u, w))
            self.assertLess(at[u][1], at[w][1], (u, w))
            if u != "C3":                                  # a load hangs from its wire: the same way in both halves
                mids.add(at[u][1] + at[w][1])
        self.assertEqual(len(mids), 1, mids)
        x9 = next(d for d in r.schema["devices"] if d["name"] == "X9")
        self.assertEqual({2 * x9["y"]}, mids)               # about the amplifier's middle
        self.assertNotIn("[NOT SHOWN]", "\n".join(l for l in read_back(r).splitlines() if l.lstrip().startswith("M5") and "C4" not in l))

    def test_a_mirror_of_unequal_stages_is_refused(self):
        r = draw(MIRROR, HALF.replace("x4 c4", "x4") + "mirror up down", devices={"sw": SW})
        self.assertTrue(any("mirror up down: refused" in n for n in r.notes), r.notes)
        self.assertEqual(r.findings, [])


if __name__ == "__main__":
    unittest.main()
