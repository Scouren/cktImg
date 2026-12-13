"""A caller's device knowledge (`devices=`) and symbols (`symbols=`), and `place`.

Oracles: nets written by hand in each test (what the deck says each pin is on); the gates
(`gates.check`, which read the nets back from geometry and share no code with the placer);
for a caller's symbol, the documented frame (CONTROLS.md section 5: mirror about the
vertical axis first, then quarter turns clockwise, y down) applied here to the pin offsets
the test itself supplied, compared with the pins the drawing reports and with where the
wires end; and the SVG's own text elements for badges. No expected value is taken from a
run of the code under test.
"""
import contextlib, io, json, os, re, unittest
from collections import namedtuple
from cktimg import draw, place, render_svg

Dev = namedtuple("Dev", "cls polarity terminals roles tags")
ROLES = ("drain", "gate", "source", "bulk")
DEVICES = {
    "sky130_fd_pr__nfet_01v8": Dev("nmos", "n", ("d", "g", "s", "b"), ROLES, frozenset()),
    "sky130_fd_pr__pfet_01v8_lvt": Dev("pmos", "p", ("d", "g", "s", "b"), ROLES, frozenset({"lvt", "foo"})),
}
DECK = """* inverter with a load and a cell
.subckt ota_cell in out vdd gnd
.ends
X1 out in vdd vdd sky130_fd_pr__pfet_01v8_lvt L=0.15 W=1
X2 out in 0 0 sky130_fd_pr__nfet_01v8 L=0.15 W=1
R1 out 0 10k
X3 out outb vdd 0 ota_cell
C1 outb 0 1p
"""
FET = {"pins": [{"name": "D", "x": 30, "y": -30}, {"name": "G", "x": -30, "y": 0},
                {"name": "S", "x": 30, "y": 30}, {"name": "B", "x": 0, "y": 0, "hidden": True}],
       "box": [-30, -30, 30, 30]}
SYMBOLS = {"unit": 40, "classes": {
    "nmos": FET, "pmos": FET,
    "res": {"pins": [{"name": "p", "x": 0, "y": -30}, {"name": "n", "x": 0, "y": 30}], "box": [-10, -30, 10, 30]}},
    "masters": {"ota_cell": {"pins": [{"name": n, "x": x, "y": y} for n, x, y in
                                      (("in", -50, 0), ("out", 50, 0), ("vdd", 0, -30), ("gnd", 0, 30))],
                             "box": [-50, -30, 50, 30]}}}


def turn(rotation, mirror, x, y):
    """The documented frame: mirror about the vertical axis, then quarter turns clockwise (y down)."""
    if mirror != "none":
        x = -x
    for _ in range(rotation // 90):
        x, y = -y, x
    return x, y


class Devices(unittest.TestCase):
    def test_a_pdk_master_is_a_transistor_with_the_nets_the_deck_wrote(self):
        r = draw(DECK, devices=DEVICES)
        by = {d["name"]: d for d in r.schema["devices"]}
        self.assertEqual(by["X1"]["type"], "pmos")
        self.assertEqual(by["X1"]["nets"], {"D": "out", "G": "in", "S": "vdd", "B": "vdd"})
        self.assertEqual(by["X2"]["type"], "nmos")
        self.assertEqual(by["X2"]["nets"], {"D": "out", "G": "in", "S": "0", "B": "0"})
        self.assertEqual({v.name: v.kind for v in r.circuit.devs}, {"X1": "t", "X2": "t", "R1": "r", "X3": "blk", "C1": "c"})
        self.assertEqual(r.findings, [])

    def test_with_no_devices_the_same_deck_has_blocks(self):
        self.assertEqual({v.kind for v in draw(DECK).circuit.devs if v.name in ("X1", "X2")}, {"blk"})

    def test_roles_not_order_say_which_pin_is_which(self):
        shuffled = {"sky130_fd_pr__nfet_01v8": Dev("nmos", "n", ("g", "s", "d", "b"), ("gate", "source", "drain", "bulk"), frozenset())}
        r = draw("X2 g s d 0 sky130_fd_pr__nfet_01v8\nR1 d 0 1k\n", devices=shuffled)
        self.assertEqual(r.schema["devices"][0]["nets"], {"G": "g", "S": "s", "D": "d", "B": "0"})

    def test_a_master_the_map_does_not_know_stays_a_block(self):
        r = draw("X9 a b c d some_other_cell\nR1 a b 1k\n", devices=DEVICES)
        self.assertEqual(r.circuit.by["X9"].kind, "blk")

    def test_a_polarity_the_map_gives_beats_the_name(self):
        odd = {"cellx": Dev("mos", "p", ("d", "g", "s", "b"), ROLES, frozenset())}
        r = draw("X1 d g s b cellx\nR1 d 0 1k\n", devices=odd)
        self.assertEqual(r.schema["devices"][0]["type"], "pmos")

    def test_two_pin_classes(self):
        res = {"rpoly": Dev("res", "", ("pos", "neg"), ("", ""), frozenset())}
        r = draw("X1 a b rpoly\nX2 b c rpoly\nC1 c 0 1p\n", devices=res)
        self.assertEqual({v.kind for v in r.circuit.devs if v.name in ("X1", "X2")}, {"r"})
        self.assertEqual(r.findings, [])


class Symbols(unittest.TestCase):
    def setUp(self):
        self.r = draw(DECK, devices=DEVICES, symbols=SYMBOLS)
        self.by = {d["name"]: d for d in self.r.schema["devices"]}

    def supplied(self, name):
        cls = {"X1": "pmos", "X2": "nmos", "R1": "res"}.get(name)
        sym = SYMBOLS["classes"][cls] if cls else SYMBOLS["masters"]["ota_cell"]
        return {p["name"].lower(): (p["x"], p["y"]) for p in sym["pins"]}

    def test_legal(self):
        self.assertEqual(self.r.findings, [])

    def test_every_pin_is_the_callers_pin_under_the_reported_turn(self):
        want = {"X1": {"D": "d", "G": "g", "S": "s"}, "X2": {"D": "d", "G": "g", "S": "s"},
                "R1": {"1": "p", "2": "n"}, "X3": {"IN": "in", "OUT": "out", "VDD": "vdd", "GND": "gnd"}}
        for name, keys in want.items():
            d = self.by[name]
            for key, sym_pin in keys.items():
                k = next(t for t in d["terminals"] if t.upper() == key)
                dx, dy = turn(d["rotation"], d["mirror"], *self.supplied(name)[sym_pin])
                self.assertEqual(d["terminals"][k], [d["x"] + dx, d["y"] + dy], (name, key))

    def test_every_wired_pin_has_a_wire_end_or_a_name_on_it(self):
        ends = {}
        for w in self.r.schema["wires"]:
            for a, b in w["segments"]:
                ends.setdefault(w["net"], set()).update((tuple(a), tuple(b)))
        named = {(m["net"], tuple(m["at"])) for m in self.r.schema["markers"]}
        for d in self.r.schema["devices"]:
            for k, at in d["terminals"].items():
                net = d["nets"].get(k)
                if net is None or k == "B" and "G" in d["terminals"]:
                    continue
                self.assertTrue(tuple(at) in ends.get(net, ()) or any(n == net and abs(p[0] - at[0]) + abs(p[1] - at[1]) <= 20 for n, p in named)
                                or any(abs(l["at"][0] - at[0]) + abs(l["at"][1] - at[1]) <= 30 for l in self.r.schema["labels"] if l["net"] == net),
                                (d["name"], k, at))

    def test_the_first_of_master_class_builtin_that_fits_is_used(self):
        self.assertEqual({n: d["symbol_from"] for n, d in self.by.items()},
                         {"X1": "class", "X2": "class", "R1": "class", "X3": "master", "C1": "builtin"})
        sym = {"unit": 40, "masters": {"sky130_fd_pr__nfet_01v8": {"pins": [
            {"name": "D", "x": 10, "y": -20}, {"name": "G", "x": -20, "y": 0}, {"name": "S", "x": 10, "y": 20}], "box": [-10, -20, 10, 20]}},
            "classes": SYMBOLS["classes"]}
        r = draw(DECK, devices=DEVICES, symbols=sym)
        self.assertEqual({d["name"]: d["symbol_from"] for d in r.schema["devices"]}["X2"], "master")

    def test_a_symbol_that_cannot_be_honoured_is_said_and_the_next_one_is_used(self):
        bad = {"unit": 40, "classes": {"res": {"pins": [{"name": "p", "x": 0, "y": -15}, {"name": "n", "x": 0, "y": 15}], "box": [-5, -15, 5, 15]}}}
        r = draw(DECK, devices=DEVICES, symbols=bad)
        self.assertEqual({d["name"]: d["symbol_from"] for d in r.schema["devices"]}["R1"], "builtin")
        self.assertTrue(any("R1" in n and "grid" in n for n in r.notes), r.notes)
        self.assertEqual(r.findings, [])

    def test_a_scaled_unit_lands_on_the_grid_or_is_refused(self):
        sixty = {"unit": 60, "classes": {"res": {"pins": [{"name": "p", "x": 0, "y": -30}, {"name": "n", "x": 0, "y": 30}], "box": [-15, -30, 15, 30]}}}
        r = draw(DECK, devices=DEVICES, symbols=sixty)
        d = next(d for d in r.schema["devices"] if d["name"] == "R1")
        self.assertEqual(d["symbol_from"], "class")
        a, b = d["terminals"].values()
        self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 40)       # the caller's 60 is 40 px
        self.assertEqual(r.schema["symbol_unit"], 60)

    def test_a_pin_inside_the_box_is_refused(self):
        inside = {"unit": 40, "classes": {"res": {"pins": [{"name": "p", "x": 0, "y": -10}, {"name": "n", "x": 0, "y": 10}], "box": [-20, -30, 20, 30]}}}
        r = draw(DECK, devices=DEVICES, symbols=inside)
        self.assertTrue(any("R1" in n and "inside" in n for n in r.notes), r.notes)

    def test_bad_symbol_data_raises(self):
        for bad in ({"unit": 0}, {"unit": 40, "classes": {"res": {"pins": [], "box": [0, 0, 1]}}}, {"unit": 40, "classes": []}):
            with self.assertRaises(ValueError):
                draw(DECK, symbols=bad)


class Badges(unittest.TestCase):
    def texts(self, svg):
        return re.findall(r'<text[^>]*class="badge"[^>]*>([^<]*)</text>', svg)

    def test_only_a_vocabulary_tag_gets_a_badge(self):
        r = draw(DECK, devices=DEVICES)
        self.assertEqual(self.texts(render_svg(r.schema, r.circuit)), ["lvt"])

    def test_the_tags_are_in_the_placement_data(self):
        r = draw(DECK, devices=DEVICES)
        self.assertEqual({d["name"]: d["tags"] for d in r.schema["devices"]}, {"X1": ["foo", "lvt"], "X2": [], "R1": [], "X3": [], "C1": []})

    def test_no_devices_no_badge(self):
        r = draw(DECK)
        self.assertEqual(self.texts(render_svg(r.schema, r.circuit)), [])


class BlockCaptions(unittest.TestCase):
    def test_a_controlled_source_is_written_with_its_caption_inside_its_box(self):
        r = draw("E1 out 0 inp inn 0.5\n", captions={"E1": "x0.5"})
        svg = render_svg(r.schema, r.circuit)
        self.assertEqual(re.findall(r">(E1|x0\.5)<", svg), ["E1", "x0.5"])   # the name, then the gain under it


class Place(unittest.TestCase):
    def test_placement_and_report_are_plain_data(self):
        p, rep = place(DECK, "", devices=DEVICES, symbols=SYMBOLS)
        json.dumps([p, rep])
        self.assertEqual([d["name"] for d in p["devices"]], ["X1", "X2", "R1", "X3", "C1"])
        self.assertEqual(rep["findings"], [])
        self.assertTrue(rep["legal"])
        self.assertIn("outcome:", rep["read_back"])
        for key in ("outcome", "notes"):
            self.assertIn(key, rep)

    def test_place_is_draw(self):
        p, rep = place(DECK, devices=DEVICES, symbols=SYMBOLS)
        r = draw(DECK, devices=DEVICES, symbols=SYMBOLS)
        self.assertEqual(p, json.loads(json.dumps(r.schema)))

    def test_no_coordinate_in_what_the_statements_or_read_back_say(self):
        _, rep = place(DECK, devices=DEVICES, symbols=SYMBOLS)
        self.assertNotRegex(rep["read_back"], r"\d+\s*,\s*\d+")


class Manual(unittest.TestCase):
    """CONTROLS.md section 5: the program it shows runs, and prints what it says it prints."""

    def block_after(self, marker):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "CONTROLS.md")) as f:
            text = f.read()
        lines = text[text.index(marker):].splitlines()[1:]
        start = next(i for i, l in enumerate(lines) if l.startswith("    "))
        end = next(i for i in range(start, len(lines)) if lines[i].strip() and not lines[i].startswith("    "))
        return "\n".join(l[4:] for l in lines[start:end]).strip() + "\n"

    def test_the_example_prints_what_the_manual_says(self):
        ns, out = {}, io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(self.block_after("as data."), "CONTROLS.md", "exec"), ns)
        self.assertEqual(out.getvalue(), self.block_after("prints:"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(self.block_after("raises ValueError.\n"), "CONTROLS.md", "exec"), ns)
        self.assertEqual(out.getvalue(), self.block_after("prints:\n\n    added"))

    def test_every_key_the_manual_names_is_in_the_placement(self):
        p, rep = place(DECK, devices=DEVICES, symbols=SYMBOLS)
        for key in ("devices", "wires", "markers", "labels", "junctions", "symbol_unit"):
            self.assertIn(key, p)
        for key in ("name", "type", "nets", "x", "y", "terminals", "tags", "symbol_from", "rotation", "mirror"):
            self.assertIn(key, p["devices"][0])
        self.assertEqual(p["devices"][0]["symbol"]["names"], {"D": "D", "G": "G", "S": "S", "B": "B"})
        self.assertEqual(sorted(rep), ["findings", "legal", "moved", "notes", "outcome", "read_back", "start"])


class GrownBox(unittest.TestCase):
    def test_a_pin_the_grown_box_encloses_refuses_the_symbol_and_does_not_crash(self):
        # sky130's nfet_20v0_iso: `sub` is on the given box's edge, inside the box grown to G.
        pins = [{"name": n, "x": x, "y": y} for n, x, y in
                (("D", 20, -30), ("G", -20, 0), ("S", 20, 30), ("B", 20, 0), ("sub", -10, 20))]
        sym = {"unit": 40, "instances": {"X1": {"pins": pins, "box": [-10, -30, 20, 30]}}}
        placement, report = place("X1 a b c d e zz\n", "", symbols=sym)
        self.assertEqual(placement["devices"][0]["symbol_from"], "box")
        self.assertTrue(any("pin sub inside its box" in n for n in report["notes"]), report["notes"])


if __name__ == "__main__":
    unittest.main()


def _bare(cls, pol, terms, roles, at, box, deck, names=None):
    """Place `deck`, whose device NAME has the given class and roles and one symbol pin a terminal."""
    name = deck.split()[0]
    sym = {"unit": 40, "instances": {name: {"pins": [{"name": n, "x": x, "y": y} for n, (x, y) in at], "box": box}}}
    placement, report = place(deck, "", devices={name: Dev(cls, pol, terms, roles, ())}, symbols=sym)
    return next(d for d in placement["devices"] if d["name"] == name), placement, report


def _turned(d, x, y):
    """CONTROLS.md section 5: mirror about the vertical axis, then quarter turns clockwise, y down."""
    x = -x if d["mirror"] == "x" else x
    for _ in range(d["rotation"] // 90):
        x, y = -y, x
    return [d["x"] + x, d["y"] + y]


class BareTerminals(unittest.TestCase):
    """A body terminal (by role, never by name): the device is its kind, and the terminal is
    reported with its net where the turned symbol has it. Every name here is made up."""
    def check(self, got, at, kind, nets):
        d, placement, report = got
        self.assertEqual((d["type"], d["symbol_from"]), (kind, "instance"), report["notes"])
        by = {d["symbol"]["names"][k]: k for k in d["terminals"]}
        self.assertEqual({p: d["nets"][k] for p, k in by.items()}, nets)
        for n, (x, y) in at:
            self.assertEqual(d["terminals"][by[n]], _turned(d, x, y), n)
        self.assertTrue(report["legal"], report["findings"])
        self.assertFalse({"bare", "roles"} & set(d))

    def test_a_resistor_body_wherever_it_stands_in_the_card(self):
        at = [("q1", (0, 30)), ("q2", (0, -30)), ("q3", (-20, 0))]
        for roles, card in (((("a"), ("b"), "bulk"), "x y w"), (("a", "bulk", "b"), "x w y")):
            terms = ("q1", "q2", "q3") if roles[2] == "bulk" else ("q1", "q3", "q2")
            got = _bare("res", "", terms, roles, at, [-20, -30, 10, 30], "X1 %s zz\nR2 y 0 1k\nR3 x vdd 1k\n" % card)
            self.check(got, at, "resistor", {"q1": "x", "q2": "y", "q3": "w"})

    def test_a_capacitor_with_a_body_and_a_shield(self):
        at = [("q1", (0, -30)), ("q2", (0, 30)), ("q3", (-20, 10)), ("q4", (20, 10))]
        got = _bare("cap", "", ("q1", "q2", "q3", "q4"), ("a", "b", "bulk", "shield"), at, [-20, -30, 20, 30], "X1 x 0 w v zz\nR2 x vdd 1k\n")
        self.check(got, at, "capacitor", {"q1": "x", "q2": "0", "q3": "w", "q4": "v"})

    def test_a_bipolar_substrate_before_the_emitter(self):
        at = [("q1", (20, -30)), ("q2", (-20, 0)), ("q3", (20, 0)), ("q4", (20, 30))]
        got = _bare("bjt", "p", ("q1", "q2", "q3", "q4"), ("collector", "base", "substrate", "emitter"), at, [-20, -30, 20, 30],
                    "X1 c b w e zz\nR2 c 0 1k\nR3 e vdd 1k\nR4 b 0 1k\n")
        self.check(got, at, "pnp", {"q1": "c", "q2": "b", "q3": "w", "q4": "e"})

    def test_a_fifth_mos_terminal_inside_the_box(self):
        at = [("q1", (20, -30)), ("q2", (-20, 0)), ("q3", (20, 30)), ("q4", (20, 0)), ("q5", (-10, 20))]
        got = _bare("mos", "n", ("q1", "q2", "q3", "q4", "q5"), ("drain", "gate", "source", "bulk", "well"), at, [-10, -30, 20, 30],
                    "X1 d g s b w zz\nR2 d vdd 1k\nR3 s 0 1k\nR4 g 0 1k\n")
        self.check(got, at, "nmos", {"q1": "d", "q2": "g", "q3": "s", "q4": "b", "q5": "w"})

    def test_roles_say_which_pin_is_which_whatever_order_the_symbol_lists_them(self):
        at = [("q1", (20, 30)), ("q2", (20, -30)), ("q3", (-20, 0)), ("q4", (20, 0))]
        got = _bare("mos", "p", ("q1", "q2", "q3", "q4"), ("drain", "source", "gate", "bulk"), at, [-20, -30, 20, 30],
                    "X1 d s g b zz\nR2 d 0 1k\nR3 s vdd 1k\nR4 g 0 1k\n")
        self.check(got, at, "pmos", {"q1": "d", "q2": "s", "q3": "g", "q4": "b"})
        at = [("q1", (0, -30)), ("q2", (0, 30))]
        got = _bare("diode", "", ("q1", "q2"), ("cathode", "anode"), at, [-10, -30, 10, 30], "X1 k a zz\nR2 k 0 1k\nR3 a vdd 1k\n")
        self.check(got, at, "diode", {"q1": "k", "q2": "a"})

