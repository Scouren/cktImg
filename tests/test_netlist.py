"""The deck reader. Oracle: hand-written decks whose devices and nets are known."""
import unittest
from collections import namedtuple
from cktimg.netlist import read_netlist


class Netlist(unittest.TestCase):
    def test_cards_models_and_continuation(self):
        schema, statements, notes = read_netlist(
            ".model pch pmos\n*@ match m1 m2\nM1 d g s\n+ b pch w=1\nM2 d2 g2 s b nfet\nR1 a b 1k ; load\nQ1 c bb e qp\n.model qp pnp\n")
        kinds = {d["name"]: d["type"] for d in schema["devices"]}
        self.assertEqual(kinds, {"M1": "pmos", "M2": "nmos", "R1": "resistor", "Q1": "pnp"})
        self.assertEqual(schema["devices"][0]["nets"], {"D": "d", "G": "g", "S": "s", "B": "b"})
        self.assertEqual(statements, "match m1 m2")
        self.assertEqual(notes, [])

    def test_the_last_cell_is_drawn_and_an_instance_is_one_block(self):
        schema, _, notes = read_netlist(
            ".subckt amp inp inn out vdd\nM1 out inp inn 0 nch\n.ends\n.subckt top a b y vdd\nX1 a b y vdd amp\nR1 y b 1k\n.ends\n")
        self.assertEqual([d["name"] for d in schema["devices"]], ["X1", "R1"])
        self.assertEqual(schema["devices"][0]["type"], "opamp")
        self.assertEqual(schema["devices"][0]["nets"], {"inp": "a", "inn": "b", "out": "y", "vdd": "vdd"})
        self.assertEqual(schema["ports"], ["a", "b", "y", "vdd"])

    def test_what_is_not_a_card_is_reported_not_guessed(self):
        schema, _, notes = read_netlist("Miller OTA\nR1 a b 1k\nZ9 a b\nM3 a b\n")
        self.assertEqual([d["name"] for d in schema["devices"]], ["R1"])
        self.assertEqual(len(notes), 3)

    def test_a_verilog_a_finfet_is_its_mosfet_and_another_n_card_a_block(self):
        # ASAP7 through OSDI: BSIM-CMG FinFETs are N cards named by their model.
        schema, _, notes = read_netlist(
            "NM1 out in 0 0 nmos_rvt nfin=2\nNM2 out in vdd vdd pmos_rvt nfin=2\nNDAC d1 d0 out cdac m=2\n")
        by = {d["name"]: d for d in schema["devices"]}
        self.assertEqual(notes, [])
        self.assertEqual([by[n]["type"] for n in ("NM1", "NM2")], ["nmos", "pmos"])
        self.assertEqual(by["NM1"]["nets"], {"D": "out", "G": "in", "S": "0", "B": "0"})
        self.assertEqual(by["NDAC"]["type"], "hierarchical-symbol-cdac")
        self.assertEqual(by["NDAC"]["nets"], {"p1": "d1", "p2": "d0", "p3": "out"})

    def test_a_device_known_by_its_own_name_is_drawn_by_class_whatever_its_model_is_called(self):
        # Made-up masters: nothing in a name says what each is; the caller's class and roles do.
        Dev = namedtuple("Dev", "cls polarity terminals roles tags")
        devices = {
            "NQ1": Dev("mos", "p", ("g", "d", "s", "b"), ("gate", "drain", "source", "bulk"), ()),
            "XQ2": Dev("bjt", "n", ("c", "b", "e"), ("collector", "base", "emitter"), ()),
            "XQ3": Dev("res", "", ("a", "b"), ("p", "n"), ()),
            "XQ4": Dev("mos", "", ("d", "g", "s", "b"), ("drain", "gate", "source", "bulk"), ()),
        }
        schema, _, notes = read_netlist("NQ1 g1 d1 s1 b1 zz9 k=1\nXQ2 c2 b2 e2 qq7\nXQ3 a3 b3 rr5 l=2\n"
                                        "XQ4 d4 g4 s4 b4 kpx\n.model kpx pmos\n", devices=devices)
        by = {d["name"]: d for d in schema["devices"]}
        self.assertEqual(notes, [])
        self.assertEqual([by[n]["type"] for n in ("NQ1", "XQ2", "XQ3", "XQ4")], ["pmos", "npn", "resistor", "pmos"])
        self.assertEqual(by["NQ1"]["nets"], {"D": "d1", "G": "g1", "S": "s1", "B": "b1"})
        self.assertEqual(by["XQ2"]["nets"], {"C": "c2", "B": "b2", "E": "e2"})
        self.assertEqual(by["XQ3"]["nets"], {"1": "a3", "2": "b3"})


if __name__ == "__main__":
    unittest.main()


class FourNodeCards(unittest.TestCase):
    def test_controlled_sources_switches_and_lines_keep_every_node(self):
        schema, _, notes = read_netlist("E1 o 0 a b 2\nG1 n 0 a b 1m\nS1 p 0 a b sm\nT1 m 0 n 0 z0=50 td=1n\nW1 l m V1 sw\n")
        by = {d["name"]: d for d in schema["devices"]}
        self.assertEqual(notes, [])
        self.assertEqual(by["E1"]["nets"], {"+": "o", "-": "0", "c+": "a", "c-": "b"})
        self.assertEqual([by[n]["type"] for n in ("E1", "G1", "S1", "T1", "W1")],
                         ["hierarchical-symbol-vcvs", "hierarchical-symbol-vccs", "hierarchical-symbol-switch",
                          "hierarchical-symbol-tline", "ideal-switch"])
        self.assertEqual(by["T1"]["nets"], {"a+": "m", "a-": "0", "b+": "n", "b-": "0"})
