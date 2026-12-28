"""The hint language: each statement does what CONTROLS.md says, on small circuits of no one's.

Oracle: the finished drawing, read back by `form.read` from its geometry alone, with the gates run on it. What a line
asks for is stated here by hand, from the manual, never from the solver.
"""
import itertools
import json
import os
import random
import re
import subprocess
import sys
import unittest
from unittest import mock
from cktimg import arrange, describe, draw, form, paths, place, room, short, suggest
from cktimg.circuit import Ckt
from cktimg.report import changed

HERE = os.path.dirname(os.path.abspath(__file__))
DECKS = sorted(os.listdir(os.path.join(HERE, "decks")))
MODELS = ".model nch nmos\n.model pch pmos\n"

AMP = MODELS + """.subckt amp vdd vss inp inn out
M1 a inp tail vss nch
M2 out inn tail vss nch
M3 a a vdd vdd pch
M4 out a vdd vdd pch
M5 tail bias vss vss nch
M6 bias bias vss vss nch
I1 vdd bias 10u
.ends
"""
LATCH = MODELS + """.subckt latch vdd vss q qn
M1 q qn vss vss nch
M2 qn q vss vss nch
M3 q qn vdd vdd pch
M4 qn q vdd vdd pch
.ends
"""
LADDER = MODELS + """.subckt ladder top vss x
R0 n1 vss 1k
R1 n2 n1 1k
R2 n3 n2 1k
R3 top n3 1k
M1 x n2 vss vss nch
M2 x n1 vss vss nch
.ends
"""
TREE = MODELS + """.subckt mux t0 t1 t2 t3 b0 b0n b1 b1n x vss
M0 t0 b0n p0 vss nch
M1 t1 b0 p0 vss nch
M2 t2 b0n p1 vss nch
M3 t3 b0 p1 vss nch
M4 p0 b1n x vss nch
M5 p1 b1 x vss nch
.ends
"""
BOXES = """.subckt cell d0 d1 d2 en q
.ends
.subckt top d0 d1 d2 en y0 y1 y2 y3
X0 d0 d1 d2 en y0 cell
X1 d0 d1 d2 en y1 cell
X2 d0 d1 d2 en y2 cell
X3 d0 d1 d2 en y3 cell
.ends
"""
HALVES = MODELS + """.subckt halves in ref oa ob vss
M1 oa in ref vss nch
C1 oa m1b 1p
R1 m1b vss 1k
M2 ob in ref vss nch
C2 ob m2b 1p
R2 m2b vss 1k
.ends
"""


def drawn(deck, hints="", **given):
    """The drawing of a deck, and its form as geometry alone has it."""
    r = draw(deck, hints, **given)
    return r, form.read(r.schema, Ckt(r.schema))


class Case(unittest.TestCase):
    """A legal drawing on which every hint is shown."""

    def shown(self, deck, hints, **given):
        """The form of the drawing, after checking that nothing was refused or illegal."""
        r, f = drawn(deck, hints, **given)
        self.assertEqual(r.findings, [], hints)
        self.assertEqual(r.hints.refused, [], hints)
        self.assertEqual([n for n in r.notes if "refused" in n], [], hints)
        return f

    def refused(self, deck, hints):
        """[(line, why)], on a drawing that is legal all the same."""
        r, _ = drawn(deck, hints)
        self.assertEqual(r.findings, [], hints)
        return r.hints.refused

    def line(self, f, net, level, *members):
        """Assert that one straight line of `net` joins these pins and marks."""
        lines = [ms for r, (way, ms) in f.runs.items() if f.net(r) == net and way == level]
        self.assertTrue(any(set(members) <= ms for ms in lines), (net, members, lines))

    def order(self, f, axis, *things):
        """Assert that the things stand one after another."""
        at = [f.place(t, axis) for t in things]
        self.assertTrue(all(a < b for a, b in zip(at, at[1:])), (things, at))

    def level(self, f, axis, *things):
        """Assert that the things stand at one place on an axis."""
        self.assertEqual(len({f.place(t, axis) for t in things}), 1, things)


class Orders(Case):
    """row, column, left, above, tight, loose."""

    def test_row_is_level_and_runs_from_the_left(self):
        f = self.shown(AMP, "row i1 m4 m3")
        self.level(f, 1, "i1", "m4", "m3")
        self.order(f, 0, "i1", "m4", "m3")

    def test_column_runs_from_the_top_and_its_wires_are_straight(self):
        f = self.shown(AMP, "column i1 m6")
        self.order(f, 1, "i1", "m6")
        self.assertEqual(f.spot("i1.2")[0], f.spot("m6.d")[0])      # where the current runs, not the middle of the symbols

    def test_left_and_above_say_the_order_only(self):
        f = self.shown(AMP, "left m6 m3 m4\nabove m1 m6")
        self.order(f, 0, "m6", "m3", "m4")
        self.order(f, 1, "m1", "m6")

    def test_like_things_in_a_line_stand_at_one_pitch(self):
        f = self.shown(BOXES, "row x[0..3]")
        self.assertEqual(len({f.at["x%d" % (i + 1)][0] - f.at["x%d" % i][0] for i in range(3)}), 1)

    def test_tight_is_as_near_as_they_go_and_loose_is_more(self):
        gaps = [f.at["x1"][1] - f.at["x0"][1] for f in (self.shown(BOXES, "column x[0..3]\n%s" % more) for more in ("tight x[0..3]", "loose x[0..3]"))]
        self.assertLess(gaps[0], gaps[1])

    def test_what_stands_apart_does_not_stretch_the_page(self):
        """Three inverters beside a tree of fourteen switches: as high as the tree alone, not one below the other."""
        cards, nets = [], ["t%d" % i for i in range(8)]
        for bit in range(3):
            on = ["p%d_%d" % (bit, i) for i in range(len(nets) // 2)] if bit < 2 else ["x"]
            cards += ["M%d_%d %s b%d%s %s vss nch" % (bit, i, n, bit, "" if i % 2 else "n", on[i // 2]) for i, n in enumerate(nets)]
            nets = on
        tree = "tree x : t[7..0]"
        deck = MODELS + ".subckt inv a y\n.ends\n.subckt mux %s x vss\n%%s\n.ends\n" % " ".join(["t%d" % i for i in range(8)] + ["b0", "b1", "b2"])
        high = lambda f: max(f.place(d, 1) for d in f.devs) - min(f.place(d, 1) for d in f.devs)
        alone = high(self.shown(deck % "\n".join(cards), tree))
        both = self.shown(deck % "\n".join(cards + ["X%d b%d b%dn inv" % (i, i, i) for i in range(3)]), tree + "\ncolumn x[0..2]\nleft m2_0 x0\nrow m2_0 x0")
        self.assertLess(high(both), 1.2 * alone)

    def test_a_port_and_a_pin_can_be_named(self):
        f = self.shown(AMP, "column @inp @inn\nabove m2.g m5.d")
        self.level(f, 0, "@inp", "@inn")
        self.order(f, 1, "m2.g", "m5.d")


class Stance(Case):
    """face, cross, hide, parallel."""

    def test_face_turns_a_device(self):
        for side, way in (("left", -1), ("right", 1)):
            self.assertEqual(self.shown(AMP, "face m5 : g %s" % side).pins["m5.g"][3], way)
        f = self.shown(LADDER, "face r1 : 1 left")
        self.assertEqual((f.pins["r1.1"][3:], f.pins["r1.2"][3:]), ((-1, 0), (1, 0)))

    def test_face_of_a_name_is_the_side_it_stands_on(self):
        f = self.shown(AMP, "name : m1.g\nface m1.g : left\nport : m2.g")
        self.assertEqual(f.said["m1.g"], "name")

    def test_a_stance_no_turn_has_is_refused(self):
        (line, why), = self.refused(AMP, "face m5 : g left, d left")
        self.assertIn("no way to turn m5", why)

    def test_cross_draws_the_x(self):
        f = self.shown(LATCH, "row m3 m4\nface m3 : g right\nface m4 : g left\ncross m3 m4\nwire q upright : m3.d m1.d q.2\nwire q.2 level : q m4.x\nwire qn upright : m4.d m2.d qn.2\nwire qn.2 level : qn m3.x")
        self.assertIn(("m3", "m4"), f.cross)
        f = self.shown(LATCH, "row m3 m4\nface m3 : g right\nface m4 : g left\ncross m3 m4\nname : m3.g\nwire q upright : m3.d m1.d q.2\nwire q.2 level : q m4.x\nwire qn upright : m4.d m2.d qn.2\nwire qn.2 level : qn m3.x")
        self.assertEqual(f.said.get("m3.g"), "name")   # asked for, though the end of its X is wired

    def test_the_x_of_the_plain_drawing_gives_way_to_a_hint(self):
        with open(os.path.join(HERE, "decks", "strongarm.sp")) as deck:
            deck = "".join(l for l in deck if not l.startswith("*@"))
        self.assertEqual(sorted(drawn(deck)[1].cross), [("m3", "m4"), ("m5", "m6")])
        self.assertEqual(len(self.shown(deck, "match m1/m2 m3/m4 m5/m6 m7/m8 m0").cross), 2)        # and stays where it can
        f = self.shown(deck, "above m4 m3")
        self.order(f, 1, "m4", "m3")
        self.assertNotIn(("m3", "m4"), f.cross)

    def test_hide_takes_off_a_body_pin_what_a_part_writes_and_a_box(self):
        r, _ = drawn(AMP, "hide m1.b", captions={"m1": "2/1"})
        self.assertEqual(r.findings, [])
        full, bare = (len(re.findall("2/1", self.svg(AMP, h, captions={"m1": "2/1"}))) for h in ("row m1 m2", "row m1 m2\nhide m1.text"))
        self.assertEqual((full, bare), (1, 0))

    @staticmethod
    def svg(deck, hints, **given):
        """The picture."""
        from cktimg import render_svg
        r = draw(deck, hints, **given)
        return render_svg(r.schema, r.circuit)

    def test_parallel_draws_equal_devices_as_one(self):
        deck = LADDER.replace("R0 n1 vss 1k\n", "R0 n1 vss 1k\nC0 x vss 1p\nC1 x vss 1p\nC2 x vss 1p\n")
        f = self.shown(deck, "parallel c[0..2]\nabove c[0..2] r0")
        self.assertIn("c[0..2]", f.devs)
        self.assertNotIn("c1", f.devs)
        r, _ = drawn(deck, "parallel c0 r0\nleft r0 m1")
        self.assertTrue(any("refused `parallel c0 r0`" in n for n in r.notes))


class Wires(Case):
    """wire, name, sign, port, bus."""

    def test_a_wire_is_one_straight_line_and_what_is_on_it(self):
        f = self.shown(AMP, "wire out level : out.2 @out\nwire out.2 upright : m4.d m2.d")
        self.line(f, "out", False, "m4.d", "m2.d")
        self.line(f, "out", True, "@out")

    def test_a_port_stands_at_the_end_it_is_written_at(self):
        for text, first in (("wire inn level : @inn m2.g", "@inn"), ("wire inn level : m2.g @inn", "m2.g")):
            f = self.shown(AMP, "face m2 : g %s\n%s" % ("left" if first == "@inn" else "right", text))
            self.order(f, 0, *(("@inn", "m2.g") if first == "@inn" else ("m2.g", "@inn")))

    def test_name_sign_and_port_stand_at_the_pin(self):
        f = self.shown(AMP, "name bias : m5.g m6.g\nsign vdd : m3.s m4.s\nport : m1.g")
        self.assertEqual([f.said.get(p) for p in ("m5.g", "m6.g", "m3.s", "m4.s", "m1.g")], ["name", "name", "sign", "sign", "port"])

    def test_a_name_on_a_line_of_wire(self):
        f = self.shown(AMP, "wire tail level : m1.s m5.d m2.s\nname tail : tail")
        self.assertEqual([f.net(r) for r in f.tags], ["tail"])

    def test_a_pin_no_line_reaches_is_joined_all_the_same(self):
        r, f = drawn(AMP, "wire a level : m3.g m4.g")
        self.assertEqual(r.findings, [])
        self.assertEqual(r.hints.refused, [])

    def test_two_level_lines_do_not_join(self):
        (line, why), = self.refused(AMP, "wire a level : m3.g m4.g\nwire a.2 level : a m1.d")
        self.assertEqual(line, "wire a.2 level : a m1.d")
        self.assertIn("against `wire a level : m3.g m4.g`", why)

    def test_a_pin_of_another_net_is_refused(self):
        (_, why), = self.refused(AMP, "wire tail level : m1.s m5.g\nrow m1 m2")
        self.assertIn("m5.g is on bias, not on tail", why)

    def test_a_net_may_have_the_name_of_a_device(self):
        deck = LADDER.replace("n1", "r1").replace("n2", "r2").replace("n3", "r3")
        f = self.shown(deck, "wire r1 upright : r1.2 r0.1\nname r1 : r1\nleft r1 m1")
        self.line(f, "r1", False, "r1.2", "r0.1")

    def test_a_bus_is_one_wire_and_has_a_word(self):
        f = self.shown(BOXES, "bus data : d[0..2]\ncolumn x[0..3]\nwire data upright : data.2 data.3\nwire data.2 level : data x0.d[0..2]\nwire data.3 level : data x1.d[0..2]")
        self.line(f, "d[0..2]", False, "x0.d[0..2]", "x1.d[0..2]")
        r, _ = drawn(BOXES, "bus y0 : d[0..2]\nrow x0 x1")
        self.assertTrue(any("y0 is the name of a net" in n for n in r.notes))


class Shorthands(Case):
    """string, tree, grid, match, mirror and copies of stages."""

    def test_string_is_one_column_with_its_joints_wired(self):
        f = self.shown(LADDER, "string r[3..0]")
        self.level(f, 0, "r3", "r2", "r1", "r0")
        self.order(f, 1, "r3", "r2", "r1", "r0")
        self.line(f, "n2", False, "r2.2", "r1.1")

    def test_tree_leads_two_by_two_to_its_net(self):
        f = self.shown(TREE, "tree x : t[0..3]")
        for i in range(4):
            self.order(f, 0, "m%d" % i, "m%d" % (4 + i // 2))
        self.order(f, 1, "m0", "m4", "m1", "m2", "m5", "m3")

    def test_grid_has_rows_and_columns(self):
        f = self.shown(BOXES, "grid x0 x1 / x2 x3")
        self.level(f, 1, "x0", "x1"), self.level(f, 1, "x2", "x3")
        self.level(f, 0, "x0", "x2"), self.level(f, 0, "x1", "x3")
        self.order(f, 0, "x0", "x1"), self.order(f, 1, "x0", "x2")

    def test_match_is_an_image_about_an_axis(self):
        f = self.shown(AMP, "match m1/m2 m3/m4 m5")
        axis = (f.place("m1", 0) + f.place("m2", 0)) / 2
        self.assertEqual((f.place("m3", 0) + f.place("m4", 0)) / 2, axis)
        self.assertEqual(f.place("m5", 0), axis)       # its channel, which joins the two
        for a, b in (("m1", "m2"), ("m3", "m4")):
            self.assertEqual(f.pins[a + ".g"][3], -f.pins[b + ".g"][3])
            self.level(f, 1, a, b)

    def test_match_says_of_the_image_what_is_said_of_the_other(self):
        f = self.shown(AMP, "match m1/m2 m3/m4 m5\nface m3 m6 : g right\nabove m3 m1")
        self.assertEqual(f.pins["m4.g"][3], -1)

    def test_match_gives_a_port_an_image_only_where_there_is_a_port(self):
        f = self.shown(AMP, "match m1/m2 m3/m4 m5\nwire out level : out.2 @out\nwire out.2 upright : m4.d m2.d")
        self.assertNotIn("@a", f.marks)

    def test_mirror_is_about_a_level_axis(self):
        f = self.shown(HALVES, "mirror c1/c2 r1/r2\nface c1 r1 : 1 left\nrow c1 r1")
        self.order(f, 1, "c1", "c2")
        self.assertEqual(f.at["c1"][1] + f.at["c2"][1], f.at["r1"][1] + f.at["r2"][1])

    def test_matched_stages_copy_what_is_said_of_the_first(self):
        f = self.shown(HALVES, "stage a : m1 c1 r1\nstage b : m2 c2 r2\nmatch a b\nface m1 : g left\nabove m1 c1\nwire m1b upright : c1.2 r1.1\nname m1b : m1b\nwire in level : @in in.a in.b\nwire in.a upright : m1.g in")
        self.assertEqual(f.pins["m2.g"][3], -1)
        self.order(f, 1, "m2", "c2")
        self.line(f, "m2b", False, "c2.2", "r2.1")
        self.assertEqual({f.net(r) for r in f.tags}, {"m1b", "m2b"})

    def test_a_shorthand_that_does_not_fit_says_why(self):
        self.assertIn("are not alike", self.refused(AMP, "match m1/m3\nrow m1 m2")[0][1])
        self.assertTrue(self.refused(LADDER, "string r3 r1\nleft r0 m1"))

    def test_a_written_line_beats_a_shorthand(self):
        f = self.shown(AMP, "match m1/m2\nface m1 : g left\nface m2 : g left")
        self.assertEqual((f.pins["m1.g"][3], f.pins["m2.g"][3]), (-1, -1))


class Notes(Case):
    """note, in its three forms."""

    def test_a_title_a_heading_and_a_remark(self):
        r, f = drawn(AMP, "note : An amplifier\nnote over m6 i1 : bias\nnote m5 : tail")
        self.assertEqual(r.findings, [])
        words = {n["text"]: n for n in r.schema["notes"]}
        self.assertEqual(set(words), {"An amplifier", "bias", "tail"})
        self.assertLess(words["An amplifier"]["at"][1], words["bias"]["at"][1])
        self.assertLess(words["bias"]["at"][1], f.at["i1"][1])
        self.assertEqual([words[w]["kind"] for w in ("An amplifier", "bias", "tail")], ["title", "heading", "remark"])


    def test_headings_over_things_of_one_height_stand_level(self):
        r, _ = drawn(BOXES, "row x[0..3]\nnote over x0 : a very long heading over the first of the four\nnote over x1 : one\nnote over x3 : three")
        self.assertEqual(len({n["at"][1] for n in r.schema["notes"][1:]}), 1)


class ReadBack(Case):
    """What comes back to someone who cannot see the picture."""

    def text(self, deck, hints):
        """The read-back."""
        return place(deck, hints)[1]["read_back"]

    def test_a_refusal_quotes_the_line_it_goes_against(self):
        got = self.text(AMP, "row m1 m2\ncolumn m1 m2")
        self.assertIn("shown     row m1 m2\n", got)
        self.assertRegex(got, r"refused   column m1 m2\n +it wants .* against `row m1 m2`")

    def test_an_unknown_name_is_said_with_those_there_are(self):
        self.assertIn("the pins of m1 are d g s", self.text(AMP, "name : m1.x9\nrow m1 m2"))

    def test_every_line_no_hint_gave_can_be_given_back(self):
        r = draw(AMP, "row m3 m4")
        again = draw(AMP, "\n".join(["row m3 m4", *r.hints.own]))
        self.assertEqual(again.hints.refused, [])
        self.assertEqual(form.differ(r.hints.after, again.hints.after), [])

    def test_lines_keep_the_writers_names(self):
        r = draw(AMP, "wire out level : out.drains @out\nwire out.drains upright : m4.d m2.d")
        self.assertEqual({m for m in r.hints.after.runs["out.drains"][1] if m in r.hints.after.pins}, {"m4.d", "m2.d"})

    def test_what_changed_since_the_last_drawing(self):
        from cktimg.report import changed
        old = draw(AMP, "row m1 m2").schema
        self.assertIn("nothing", changed(draw(AMP, "row m1 m2"), old))
        got = changed(draw(AMP, "row m1 m2\nface m5 : g %s" % ("left" if drawn(AMP)[1].pins["m5.g"][3] > 0 else "right")), old)
        self.assertIn("m5 faces another way", got)


class Whole(Case):
    """The language says all of a drawing, and a line of it changes only what it names."""

    def plain(self, name):
        """A deck without its statements."""
        with open(os.path.join(HERE, "decks", name)) as f:
            return "".join(l for l in f if not l.startswith("*@"))

    def test_without_a_hint_there_is_nothing_of_all_this(self):
        for name in DECKS:
            self.assertIsNone(draw(self.plain(name)).hints)

    def test_a_drawing_described_is_that_drawing(self):
        for name in DECKS:
            r = draw(self.plain(name))
            again = draw(self.plain(name), describe(r.schema))
            self.assertEqual((again.findings, again.hints.refused), ([], []), name)
            self.assertEqual(form.differ(form.read(r.schema, Ckt(r.schema)), form.read(again.schema, Ckt(again.schema))), [], name)

    def test_the_round_trip_knows_a_fault_again_whichever_way_it_is_said(self):
        """Two names on each other are one fault; another pair, or a name on a symbol, is another."""
        from roundtrip import met
        was = met("the name a lies over the name b")
        self.assertEqual([met(t) == was for t in ("the name b lies over the name a", "a wire of net a runs through the name b", "a wire of net a runs through the name c",
                                                  "the name a lies over the symbol of b", "a wire of net a runs through what b writes", "the name a lies over the sign b")],
                         [True, True, False, False, False, False])

    def test_a_drawing_another_tool_turned_is_described_as_it_stands(self):
        """A calling tool gives its devices by place, rotation and mirror, not by the tool's own word for the turn."""
        pins = [{"name": n, "x": x, "y": y} for n, x, y in (("1", 0, -20), ("2", 0, 20))]
        given = {"symbols": {"unit": 40, "classes": {"res": {"pins": pins, "box": [-10, -20, 10, 20]}}}}
        deck = "R1 a b 1k\nR2 b c 1k\nR3 c d 1k\n"
        r, f = drawn(deck, "string r[1..2]\nface r3 : 1 left\nleft r2 r3", **given)
        told = json.loads(json.dumps(r.schema))
        for d in told["devices"]:
            d.pop("orient")
        text = describe(told)
        self.assertIn("string r[1..2]", text) if "string" in text else self.assertIn("r1 r2 : 1 up", text.replace("r[1..2]", "r1 r2"))
        self.assertEqual(form.differ(f, drawn(deck, text, **given)[1]), [])

    def test_shorthand_is_found_where_it_holds(self):
        """Also where a net has the name of a device, and from either end."""
        same = LADDER.replace("n1", "r1").replace("n2", "r2").replace("n3", "r3")
        for deck, line in ((LADDER, "string r[3..0]"), (same, "string r[3..0]"), (TREE, "tree x : t[3..0]"), (TREE, "tree x : t[0..3]")):
            text = describe(draw(deck, line).schema)
            self.assertEqual(text.splitlines()[0], line)
            self.assertEqual(form.differ(drawn(deck, line)[1], drawn(deck, text)[1]), [], line)

    def test_a_draft_draws_the_drawing_it_was_made_from(self):
        for name in ("ota5.sp", "strongarm.sp", "latch.sp", "ldo.sp"):
            r = draw(self.plain(name), "\n".join(suggest.draft(self.plain(name))))
            self.assertEqual((r.findings, r.hints.refused), ([], []), name)
            self.assertEqual([l for l in r.hints.own if l.split()[0] not in ("row", "column")], [], name)      # what lines up by chance

    def test_an_expansion_draws_the_same(self):
        for deck, hints in ((LADDER, "string r[3..0]"), (TREE, "tree x : t[0..3]"), (AMP, "match m1/m2 m3/m4 m5\nface m3 : g right"), (BOXES, "grid x0 x1 / x2 x3")):
            r = draw(deck, hints)
            again = draw(deck, "\n".join(short.core(r.hints.hints)))
            self.assertEqual(again.hints.refused, [])
            self.assertEqual(form.differ(r.hints.after, again.hints.after), [], hints)

    def test_the_other_parts_keep_their_order(self):
        for name, hint, named in (("ota5.sp", "face m8 : g right", {"m8"}), ("miller.sp", "left m7 m6", {"m6", "m7"}), ("ldo.sp", "left cl r1", {"cl", "r1"})):
            r, f = drawn(self.plain(name))
            _, g = drawn(self.plain(name), hint)
            sign = lambda q, a, b, n: (q.place(a, n) > q.place(b, n)) - (q.place(a, n) < q.place(b, n))
            rest = [d for d in f.devs if d not in named]
            moved = [(a, b) for a, b in itertools.combinations(rest, 2) for n in (0, 1) if sign(f, a, b, n) * sign(g, a, b, n) < 0]
            self.assertEqual(moved, [], (name, hint))
            self.assertEqual([d for d in rest if not form.same_ways(f, g, d)], [], (name, hint))

    def test_the_same_hints_draw_the_same_bytes(self):
        hints = "match m1/m2 m3/m4 m5\nface m3 : g right\nnote over i1 m6 : bias"
        self.assertEqual(*(json.dumps(draw(AMP, hints).schema, sort_keys=True) for _ in range(2)))

    def test_suggestions_are_what_the_netlist_bears_out(self):
        self.assertIn("string r[3..0]", suggest.suggest(LADDER))
        self.assertIn("match m1/m2 m3/m4", " ".join(suggest.suggest(LATCH)) + " ".join(suggest.suggest(AMP)))
        self.assertTrue(any(l.startswith("tree x : ") for l in suggest.suggest(TREE)))

    def test_no_line_crashes_it(self):
        random.seed(1)
        words = ["row", "column", "left", "above", "face", "wire", "name", "sign", "port", "cross", "tight", "loose", "string", "tree", "grid", "match", "mirror", "hide", "note",
                 "bus", "parallel", "over", ":", "/", "level", "upright", "g", "left", "right", ",", "m1", "m2", "m[1..4]", "m1/m2", "m3/m4", "m5.g", "m1.x", "m9", "@out", "@zz", "a", "a.2",
                 "tail", "out", "i1", "[", "m[1..", ".", "@", "/m1", "vdd", "vss"]
        for _ in range(150):
            hints = "\n".join(" ".join(random.choice(words[:21] if i == 0 else words) for i in range(random.randint(1, 6))) for _ in range(random.randint(1, 4)))
            with self.subTest(hints=hints):
                place(AMP, hints)


CAPS = "".join("C%d y m%d 1p\nM%d m%d g%d x 0 nch\n" % ((i,) * 5) for i in range(3)) + MODELS


class Trial(Case):
    """Faults a writer met who had only the manual and the answers, on two circuits of about fifteen devices."""

    def deck(self, name):
        """(the deck, its hints) of a fixture."""
        with open(os.path.join(HERE, "decks", name)) as f:
            lines = f.read().splitlines()
        return "\n".join(l for l in lines if not l.startswith("*@")) + "\n", [l[2:].strip() for l in lines if l.startswith("*@")]

    def changed(self, hints, *swaps, without=()):
        """The hints with some lines swapped for others, and some left out."""
        out = [dict(swaps).get(h, h) for h in hints if h not in without]
        self.assertNotEqual(out, hints)
        return "\n".join(out)

    def test_no_wire_runs_through_writing(self):
        for name in ("cascode.sp", "starved_ring.sp"):
            deck, hints = self.deck(name)
            r, _ = drawn(deck, "\n".join(hints))
            self.assertEqual((r.findings, r.hints.refused, r.hints.tight), ([], [], []), name)

    def test_a_dot_stands_where_three_wires_meet(self):
        deck, hints = self.deck("cascode.sp")
        for text in ("\n".join(hints), self.changed(hints, ("wire x.up upright : x.top x", "wire x.col upright : m5.d x.top m7.d"), without=("wire x level : m9.g x.up m10.g",))):
            r, _ = drawn(deck, text)
            for x, y in r.schema["junctions"]:
                ways = {(sign(q[0] - x), sign(q[1] - y)) for w in r.schema["wires"] for a, b in w["segments"]
                        if (a[0] - b[0]) * (y - b[1]) == (x - b[0]) * (a[1] - b[1]) and min(a[0], b[0]) <= x <= max(a[0], b[0]) and min(a[1], b[1]) <= y <= max(a[1], b[1])
                        for q in (a, b) if q != [x, y]}
                self.assertGreater(len(ways), 2, (x, y))

    def test_a_column_of_ports_has_its_own_pitch(self):
        deck, hints = self.deck("cascode.sp")
        f = drawn(deck, "\n".join(hints))[1]
        self.assertLess(f.at["@vss"][1] - f.at["@inn"][1], f.place("m9", 1) - f.place("m3", 1))

    def test_a_line_lies_on_the_side_its_pins_look_whatever_else_is_named(self):
        deck, hints = self.deck("cascode.sp")
        gates = {"vbp": "m3.g m4.g", "vbcp": "m5.g m6.g", "vbcn": "m7.g m8.g"}
        for some in (c for n in (1, 2, 3) for c in itertools.combinations(gates, n)):
            f = self.shown(deck, self.changed(hints, *(("wire %s level : %s" % (n, gates[n]), "name %s : %s" % (n, gates[n])) for n in some), without=["name %s : %s" % (n, n) for n in some]))
            for up, net, down in (("m3", "fa", "m5"), ("m4", "fb", "m6")):
                line, = (r for r, (level, _) in f.runs.items() if level and f.net(r) == net)
                self.order(f, 1, up, line, down)

    def test_rows_of_the_plain_drawing_hold_when_their_hints_go(self):
        deck, hints = self.deck("cascode.sp")
        f = self.shown(deck, self.changed(hints, without=("row m7 m8", "row m9 m10")))
        self.level(f, 1, "m7", "m8"), self.level(f, 1, "m9", "m10")

    def test_a_pin_that_is_not_there_is_refused_by_every_word(self):
        deck, _ = self.deck("cascode.sp")
        for line in ("face m1 : %s right", "row m1.%s m2", "column m1.%s m2", "left m1.%s m2", "above m1.%s m2", "wire tail level : m1.%s m2.s", "name : m1.%s", "sign : m1.%s",
                     "face m1.%s m2 : g left", "port : m1.%s", "tight m1.%s m2", "loose m1.%s m2", "note m1.%s : x", "note over m1.%s m2 : x", "grid m1.%s m2 / m3 m4", "string m1.%s cl", "match m1.%s/m2.s"):
            for pin in ("b", "zz"):                    # a body the symbol does not draw, and no pin at all
                (got, why), *_ = self.refused(deck, line % pin)
                self.assertEqual(got, line % pin)
                self.assertTrue(why)

    def test_there_is_nothing_to_hide_where_no_body_is_drawn(self):
        self.shown(self.deck("cascode.sp")[0], "hide m1.b\nrow m1 m2")

    def test_a_line_that_joins_less_than_it_names_is_not_shown(self):
        deck, hints = self.deck("cascode.sp")
        text = self.changed(hints, without=("wire x level : m9.g x.up m10.g", "wire x.up upright : x.top x"))
        got = place(deck, text)[1]
        self.assertTrue(got["legal"])
        self.assertRegex(got["read_back"], r"(partly|refused) +wire x.top level : m5.d x.up\n +(x.top joins nothing|.*x.up has no wire)")

    def test_hints_that_say_nothing_about_places_move_nothing(self):
        """Notes, what is hidden, and a line that is refused: every point stays, and the notes go where there is room."""
        points = lambda r: ([(d["name"], d["x"], d["y"], d["terminals"]) for d in r.schema["devices"]], r.schema["wires"], r.schema["junctions"],
                            [(m["net"], m["at"], m.get("side")) for m in r.schema["markers"] + r.schema["labels"]])
        for name in DECKS:
            deck = self.deck(name)[0]
            plain = draw(deck)
            names = [d["name"] for d in plain.schema["devices"]]
            text = "note : a title\nnote over %s : a heading\nnote %s : a remark\nhide %s.text\nrow %s nothing" % (" ".join(names[:3]), names[-1], names[0], names[0])
            r = draw(deck, text)
            self.assertEqual(points(r), points(plain), name)
            self.assertEqual([f for f in r.findings if f not in plain.findings], [], name)
            self.assertEqual([line.split()[0] for line, why in r.hints.refused if not why.startswith("only")], ["row"], name)

    def test_texts_of_the_caller_go_under_a_drawing_that_stands(self):
        deck = self.deck("ota5.sp")[0]
        plain, r = draw(deck), draw(deck, "note : a title", asides={"cards": (200, 60), "models": (300, 40)})
        low = max(p[1] for d in plain.schema["devices"] for p in d["terminals"].values())
        cards, models = r.schema["asides"]["cards"], r.schema["asides"]["models"]
        self.assertTrue(low < cards[1] and cards[1] + cards[3] < models[1])
        self.assertEqual([(d["x"], d["y"]) for d in r.schema["devices"]], [(d["x"], d["y"]) for d in plain.schema["devices"]])

    def test_no_wire_of_its_own_runs_through_a_note(self):
        """Beside any other hint: a note stands beside the wires that go on from its device, those of the router too."""
        for name, order in (("ota5.sp", "row m1 m2"), ("miller.sp", "left m1 m2"), ("ldo.sp", "above r1 r2")):
            deck = self.deck(name)[0]
            base = draw(deck, order).findings
            for d in draw(deck).schema["devices"]:
                r = draw(deck, "%s\nnote over %s : a heading\nnote %s : a remark" % (order, d["name"], d["name"]))
                self.assertEqual([t for _, t in r.findings if "a heading" in t or "a remark" in t], [], (name, d["name"]))
                self.assertLessEqual(len(r.findings), len(base), (name, d["name"]))

    def test_a_line_can_go_and_the_drawing_stays_legal(self):
        """Without one of them the other lines still have a drawing that shows them: the solver finds it, though its first way there fails."""
        cells = ["%d%d" % (i, j) for i in range(2) for j in range(3)]
        deck = ".subckt cell x w y\n.ends\n.subckt top x0 x1 w y0 y1 y2\n" + "".join("X%s x%s w y%s cell\n" % (n, n[0], n[1]) for n in cells) + ".ends\n"
        lines = ["grid x00 x01 x02 / x10 x11 x12", "name : " + " ".join("x%s.w" % n for n in cells)]
        lines += ["wire y%d upright : x0%d.y x1%d.y @y%d" % ((j,) * 4) for j in range(3)] + ["wire x%d level : @x%d x%d.[2..4]" % ((i,) * 3) for i in range(2)]
        lines += ["wire x%s.%d upright : x%s x%s.x" % (n[0], int(n[1]) + 2, n[0], n) for n in cells]
        for gone in lines:
            self.assertEqual(draw(deck, "\n".join(l for l in lines if l != gone)).findings, [], gone)

    def test_a_line_of_wire_that_goes_elsewhere_is_told(self):
        """One that holds no pin, too: only other lines of its net."""
        deck, hints = self.deck("starved_ring.sp")
        before = json.loads(json.dumps(draw(deck, "\n".join(hints)).schema))
        above = next(h for h in hints if h.startswith("above n3.fb"))
        moved = changed(draw(deck, self.changed(hints, (above, "above mnc1 n3.fb"))), before)
        self.assertRegex(moved, r"net n3 runs on another side of .*mpc1")
        self.assertEqual(changed(draw(deck, "\n".join(hints)), before), "changed since the last drawing: nothing\n")

    def test_a_pin_that_looks_away_from_its_line_is_told_with_what_turns_it(self):
        """The line it names, added, makes the drawing legal."""
        deck, hints = self.deck("starved_ring.sp")
        text = self.changed(hints, without=[h for h in hints if h.startswith("face mpc[1..3]")])
        got = place(deck, text)[1]
        self.assertFalse(got["legal"])
        says = re.findall(r"looks right, away from what `wire n3.in .*` joins it to: `(face .*?)` turns it", got["read_back"])
        self.assertEqual(sorted(says), ["face mn1 : g left", "face mp1 : g left"])
        self.assertTrue(place(deck, "\n".join([text, *says]))[1]["legal"])

    def test_a_note_without_room_is_called_by_its_line(self):
        solve = arrange.settle

        def stuck(*args):
            s = solve(*args)
            s.tight = [("note 1", "vdd")]
            return s
        with mock.patch.object(arrange, "settle", stuck):
            got = place(self.deck("ota5.sp")[0], "row m1 m2\nnote : a title\nnote over m1 : a pair")[1]["read_back"]
        self.assertIn("crowded   `note over m1 : a pair` and vdd: the note has no room there", got)

    def test_a_routed_wire_keeps_off_writing_and_off_an_x(self):
        """One order, and all the rest is the router's: it has room where it leaves a pin, and nothing runs between the ends of an X."""
        for name, line in (("cascode.sp", "row M4 M5"), ("cascode.sp", "column M2 M3"), ("clamp.sp", "column Q2 Q3"), ("cmfb.sp", "row RA CB"), ("latch.sp", "row MP1 MTP"),
                           ("latch.sp", "column MP2 MTP"), ("lcvco.sp", "column M2 C1")):
            self.assertEqual(draw(self.deck(name)[0], line).findings, [], (name, line))

    def test_the_same_input_gives_the_same_drawing(self):
        """Whatever order Python keeps a set in: that differs from run to run."""
        code = ("import sys, json; sys.path.insert(0, %r); import _src; from cktimg import draw; "
                "s = draw(open(%r).read().replace('*@', '*'), 'row m1 m4').schema; print(json.dumps([s['wires'], s['devices']]))"
                % (os.path.join(HERE, "..", "tools"), os.path.join(HERE, "decks", "amplifier.sp")))
        out = {subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, check=True).stdout for seed in "123"}
        self.assertEqual(len(out), 1)

    def test_a_line_has_room_for_the_name_on_it(self):
        """Level or upright, beside pins 20 px apart: the line gets a clear stretch, and orders of the plain drawing give way for it."""
        cells = (".subckt cell a b c d e f g h\n.ends\n.subckt top a b c d e f g h\nX1 a b n1 d e f g h cell\n"
                 "X2 n1 b n2 d n3 f n4 h cell\nR1 n2 n3 1k\nR2 n1 e 1k\n.ends\n")
        for deck, line in ((BOXES, "name en : en.6"), (BOXES, "name en : en.8"), (cells, "name d : d.5"), (cells, "name h : h.6")):
            self.assertEqual(draw(deck, line).findings, [], line)

    def test_a_heading_with_no_room_says_so(self):
        """A note alone moves nothing: far from what it is over, its line is not wholly shown."""
        x, y, near = room.beside([(0, 0, 40, 40)], [(0, 0, 40, 40), (-500, -400, 900, 0)], "heading", (120, 19))
        self.assertFalse(near)
        self.assertTrue(y + 19 <= -400)

    def test_a_sign_a_wire_line_ends_in_is_asked_for(self):
        """A calling tool that writes a rail's name where the figure has a sign draws this one as the sign."""
        r, _ = drawn("R1 a 0 1k\nR2 b 0 1k\nR3 a b 1k\n", "row r1 r2\nwire 0 level : r1.2 @0 r2.2")
        self.assertEqual([m.get("hint") for m in r.schema["markers"] if m["net"] == "0"], [True])

    def test_a_page_is_no_longer_than_its_longest_chain(self):
        """Things that only hold each other do not wander off, whatever goes along with them."""
        ax = paths.Axis("abch")
        self.assertTrue(ax.add("b", "c", 10, None) and ax.add("c", "b", -60, None) and ax.add("h", "b", 30, None))
        for hug in ({"h": True}, {}):
            at = ax.spread(ax.places(), 60, hug)
            self.assertLessEqual(max(at.values()) - min(at.values()), 40)
            self.assertTrue(at["b"] + 10 <= at["c"] <= at["b"] + 60 and at["h"] + 30 <= at["b"])

    def test_a_pin_that_already_has_a_line_of_its_own_can_have_another(self):
        place(CAPS, "row c0 c1 c2\nwire y level : c0.1 c1.1 c2.1 @y\nnote over c[0..2] m[0..2] : a heading that is longer than both of the first two parts of it\nleft m0 c0 m1 c1 m2 c2")

    def test_a_heading_stands_above_the_line_its_group_reaches_up_to(self):
        """Below that line it would hold the group apart, by all its length."""
        r, f = drawn(CAPS, "face c[0..2] : 1 up\nrow m[0..2]\nrow c[0..2]\nwire y level : c[0..2].1 @y\nleft m0 c0 m1 c1 m2 c2\n"
                     "note over c[0..2] m[0..2] : a heading that is longer than both of the first two parts of it")
        self.assertLess(r.schema["notes"][0]["at"][1], f.at["y"][1])
        self.assertLess(f.at["c2"][0] - f.at["c0"][0], 300)

    def test_a_heading_stands_right_above_its_own_group(self):
        r, f = drawn(BOXES, "column x[0..3]\nnote over x0 : the first\nnote over x2 x3 : a heading much longer than the parts are wide")
        first, second = (next(n for n in r.schema["notes"] if n["text"].startswith(w)) for w in ("the", "a h"))
        self.assertLess(first["at"][1], f.at["x0"][1])
        self.assertTrue(f.at["x1"][1] < second["at"][1] < f.at["x2"][1])
        self.assertEqual(r.hints.refused, [])


def sign(v):
    """-1, 0 or 1."""
    return (v > 0) - (v < 0)


if __name__ == "__main__":
    unittest.main()
