"""Virtuoso geometry in, a Virtuoso plan out (`cktimg.cadence`).

Oracles: Virtuoso's orients as its documentation defines them, written here by hand (R90 a
quarter turn counter-clockwise, y up; MY x -> -x; MX y -> -y; MYR90 and MXR90 mirror first),
applied to the pin centres the test itself supplies and compared with the drawing's own
`terminals`; `verify`, which reads the plan's nets back from its geometry and is checked
against nets written by hand and against seeded damage (a wire moved, a label renamed).
"""
import unittest
from collections import namedtuple
from cktimg import place, cadence
from cktimg.custom import TURNS

Dev = namedtuple("Dev", "cls polarity terminals roles tags")
ROT = {"R0": lambda x, y: (x, y), "R90": lambda x, y: (-y, x), "R180": lambda x, y: (-x, -y), "R270": lambda x, y: (y, -x)}
VIRTUOSO = dict(ROT, MY=lambda x, y: ROT["R0"](-x, y), MX=lambda x, y: ROT["R0"](x, -y),
                MYR90=lambda x, y: ROT["R90"](-x, y), MXR90=lambda x, y: ROT["R90"](x, -y))
MOS = ("drain", "gate", "source", "bulk")
DEVICES = {"nfet": Dev("nmos", "n", ("d", "g", "s", "b"), MOS, ()), "pfet": Dev("pmos", "p", ("d", "g", "s", "b"), MOS, ()),
           "sw": Dev("switch", "", ("a", "b", "ck", "ckb"), ("a", "b", "clock", "clock_b"), ())}
# a PDK transistor: drain on top, gate left, source below, body right, a box widened by its labels
FET = {"pins": [{"name": "D", "x": 0.125, "y": 0.375}, {"name": "G", "x": -0.375, "y": 0},
                {"name": "S", "x": 0.125, "y": -0.375}, {"name": "B", "x": 0.25, "y": 0, "hidden": True}], "box": [-0.375, -0.375, 1.25, 0.4375]}
RES = {"pins": [{"name": "PLUS", "x": 0, "y": 0.375}, {"name": "MINUS", "x": 0, "y": -0.375}], "box": [-0.125, -0.375, 0.1875, 0.375]}
SWS = {"pins": [{"name": "a", "x": -0.5, "y": 0}, {"name": "b", "x": 0.5, "y": 0}, {"name": "ck", "x": -0.25, "y": 0.25, "hidden": True},
                {"name": "ckb", "x": 0.25, "y": 0.25, "hidden": True}], "box": [-0.5, -0.125, 0.5, 0.25]}
DECK = """* a switched CMOS stage
M1 out in 0 vdd nfet
M2 out in vdd vss pfet
R1 vdd n1 1k
X1 n1 out phi phib sw
R2 out 0 1k
"""


def tables():
    cell = lambda c: ["lib", c, "symbol"]
    return cadence.symbols_from(masters={"nfet": dict(FET, cell=cell("nfet")), "pfet": dict(FET, cell=cell("pfet")),
                                         "sw": dict(SWS, cell=cell("sw"))}, classes={"res": dict(RES, cell=cell("res"))})


class Orient(unittest.TestCase):
    def test_every_turn_is_the_virtuoso_orient_that_puts_a_pin_where_cktimg_does(self):
        for (rot, mirror), m in TURNS:
            name = cadence.orient(rot, "x" if mirror else "none")
            for x, y in ((3, 1), (-2, 5)):
                kx, ky = m[0][0] * x + m[0][1] * y, m[1][0] * x + m[1][1] * y     # cktImg, y down
                self.assertEqual(VIRTUOSO[name](x, -y), (kx, -ky), (rot, mirror, name))


class Symbols(unittest.TestCase):
    def test_the_pitch_keeps_every_pin_on_the_grid(self):
        t = tables()
        self.assertEqual(t["pitch"], 0.125)
        self.assertEqual(t["unit"], 4)
        self.assertEqual({p["name"]: (p["x"], p["y"]) for p in t["masters"]["nfet"]["pins"]},
                         {"D": (1, -3), "G": (-3, 0), "S": (1, 3), "B": (2, 0)})
        self.assertEqual(t["masters"]["nfet"]["box"], [-3, -3, 2, 3])         # the wired pins' box: G left, D top, S bottom

    def test_the_gf22_mos_symbol_is_used(self):
        """The real cmos22fdsoi lvtnfet_b symbol: G at the origin, D/B/S in a column 0.25 to its right,
        a bBox that holds the parameter labels and so the pins."""
        nfet = {"pins": [{"name": "D", "x": 0.25, "y": 0.1875}, {"name": "G", "x": 0.0, "y": 0.0},
                         {"name": "S", "x": 0.25, "y": -0.1875}, {"name": "B", "x": 0.25, "y": 0.0, "hidden": True}],
                "box": [-0.55625, -0.8625, 0.83125, 0.3]}
        t = cadence.symbols_from(masters={"nch": nfet})
        self.assertEqual(t["masters"]["nch"]["box"], [0, -3, 5, 3])
        placement, report = place(".model nch nmos\nM1 out in 0 0 nch\n", symbols=t)
        self.assertEqual(placement["devices"][0]["symbol_from"], "master")
        self.assertTrue(report["legal"])

    def test_a_short_symbol_gets_a_finer_pitch(self):
        tiny = {"pins": [{"name": "a", "x": 0, "y": 0.25}, {"name": "b", "x": 0, "y": -0.25}], "box": [-0.125, -0.25, 0.125, 0.25]}
        self.assertEqual(cadence.symbols_from(classes={"res": tiny})["pitch"], 0.125)
        self.assertEqual(cadence.symbols_from(classes={"res": tiny}, target=60)["pitch"], 0.0625)

    def test_a_pin_off_the_grid_is_refused_by_name(self):
        bad = {"pins": [{"name": "PLUS", "x": 0, "y": 0.4}, {"name": "MINUS", "x": 0, "y": -0.375}], "box": [0, 0, 1, 1]}
        with self.assertRaisesRegex(ValueError, "res.*PLUS.*off the 0.0625 grid"):
            cadence.symbols_from(classes={"res": bad})


class Plan(unittest.TestCase):
    def setUp(self):
        self.t = tables()
        self.p, self.rep = place(DECK, "net vdd : supply\nnet vss : ground\nnet phi phib : clock", devices=DEVICES, symbols=self.t)
        self.plan = cadence.export(self.p, self.t)

    def test_legal_and_every_device_uses_the_virtuoso_symbol(self):
        self.assertTrue(self.rep["legal"], self.rep["findings"])
        self.assertEqual({i["name"]: i["cell"] for i in self.plan["instances"]}, {"M1": "nfet", "M2": "pfet", "R1": "res", "X1": "sw", "R2": "res"})

    def test_each_pin_is_the_supplied_one_under_the_virtuoso_orient(self):
        given = {"nfet": FET, "pfet": FET, "res": RES, "sw": SWS}
        for i in self.plan["instances"]:
            for p in given[i["cell"]]["pins"]:
                x, y = VIRTUOSO[i["orient"]](p["x"], p["y"])
                self.assertEqual(i["pins"][p["name"]], [i["origin"][0] + x, i["origin"][1] + y], (i["name"], p["name"]))

    def test_the_pins_are_the_drawings_terminals(self):
        s = self.t["pitch"] / 10
        for d, i in zip(self.p["devices"], self.plan["instances"]):
            names = d["symbol"]["names"]
            for k, (x, y) in d["terminals"].items():
                self.assertEqual(i["pins"][names[k]], [x * s, -y * s], (d["name"], k))

    def test_the_plan_reads_back_as_the_netlist(self):
        self.assertEqual(cadence.verify(self.plan), [])
        nets = {(i["name"], t): n for i in self.plan["instances"] for t, n in i["nets"].items()}
        self.assertEqual(nets[("M2", "B")], "vss")
        self.assertEqual(nets[("X1", "ck")], "phi")
        bare = {(l["net"], tuple(l["at"])) for l in self.plan["labels"] if l["kind"] == "bare"}
        pins = {i["name"]: i["pins"] for i in self.plan["instances"]}
        self.assertIn(("vdd", tuple(pins["M1"]["B"])), bare)
        self.assertIn(("phib", tuple(pins["X1"]["ckb"])), bare)
        self.assertTrue(all(len(w["points"]) == 2 for w in self.plan["wires"]))

    def test_seeded_damage_is_found(self):
        moved = dict(self.plan, wires=[dict(w, points=[[w["points"][0][0] + 0.0625, w["points"][0][1]], w["points"][1]])
                                       if k == 0 else w for k, w in enumerate(self.plan["wires"])])
        self.assertTrue(cadence.verify(moved))
        l0 = next(l for l in self.plan["labels"] if l["kind"] == "bare")
        renamed = dict(self.plan, labels=[dict(l, net="out") if l is l0 else l for l in self.plan["labels"]])
        self.assertTrue(any("joined" in f for f in cadence.verify(renamed)))

    def test_a_device_with_cktimgs_own_symbol_cannot_be_exported(self):
        p, rep = place(DECK + "C1 out 0 1p\n", devices=DEVICES, symbols=self.t)
        with self.assertRaisesRegex(ValueError, "C1"):
            cadence.export(p, self.t)


if __name__ == "__main__":
    unittest.main()
