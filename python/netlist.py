"""SPICE deck in, circuit schema out (no geometry yet).

    read_netlist(text) -> (schema dict, statement text, notes)

The schema is the drawing schema of `circuit.Ckt` with every terminal at (0, 0): devices with
their type, pins and nets, plus `ports` (the top cell's port nets). Lines starting `*@` are
statements for `controls.parse`; they come back as text, in deck order.

Read: `R C L D V I E F G H B S W T M Q J X N` cards (`E G S` with four nodes, and `T`, as a block
of four pins, the controlling or far pair included, so no connection is dropped), `.subckt/.ends`, `.model`, `+` continuation,
`*` and `;` comments. The circuit drawn is the top level when it holds a device card, else
the last `.subckt`. An `X` instance the caller's `devices` knows (by the device's own name, else
its master) as a primitive is that device; any other is one block; its pins take the child
cell's port names. An `N` card (a Verilog-A instance: nodes, then its model) is read as an `X`
card of its model; one that `devices` does not know, with four nodes and a model that is a
MOSFET's (its `.model` type, else a name holding nmos, pmos, nfet, pfet, nch or pch), is that
MOSFET, as an `M` card: the guess for a deck that comes with no device knowledge.
Anything else is skipped and reported in `notes`. Net names fold to lower case.
"""
import re

# card letter -> (schema type, node count, schema pin names)
TWO_PIN = {
    "R": ("resistor", ("1", "2")), "C": ("capacitor", ("1", "2")), "L": ("inductor", ("1", "2")),
    "D": ("diode", ("A", "K")), "V": ("voltage-source", ("+", "-")), "I": ("current-source", ("+", "-")),
    "E": ("vcvs", ("+", "-")), "G": ("vccs", ("+", "-")), "F": ("cccs", ("+", "-")),
    "H": ("ccvs", ("+", "-")), "B": ("voltage-source", ("+", "-")), "S": ("ideal-switch", ("1", "2")),
    "W": ("ideal-switch", ("1", "2")),
}
# card letter -> (block name, its four pins): a controlled source or switch with its control
# pair, a transmission line with both ends
FOUR_PIN = {"E": ("vcvs", ("+", "-", "c+", "c-")), "G": ("vccs", ("+", "-", "c+", "c-")),
            "S": ("switch", ("1", "2", "c+", "c-")), "T": ("tline", ("a+", "a-", "b+", "b-"))}
P_TYPES = ("pmos", "pnp", "pjf", "pfet")
AMP_IN = re.compile(r"^(v?in[+\-pn]?|v?i[pn]|inp|inn|in_[pn]|vp|vn|\+|-)$")
AMP_OUT = re.compile(r"^(v?o(ut)?[+\-pn]?)$")
# what a caller's device knowledge (`devices=`, see `_mapped`) can make of an X instance
TYPE_OF_CLS = {"nmos": "nmos", "pmos": "pmos", "npn": "npn", "pnp": "pnp", "njfet": "njfet", "pjfet": "pjfet",
               "nmes": "njfet", "pmes": "pjfet", "diode": "diode", "res": "resistor", "cap": "capacitor", "ind": "inductor"}
BY_POLARITY = {"mos": ("nmos", "pmos"), "bjt": ("npn", "pnp"), "jfet": ("njfet", "pjfet"), "mesfet": ("njfet", "pjfet")}
ROLE_PIN = {"mos": {"drain": "D", "gate": "G", "source": "S", "bulk": "B"}, "jfet": {"drain": "D", "gate": "G", "source": "S"},
            "bjt": {"collector": "C", "base": "B", "emitter": "E"}, "diode": {"anode": "A", "cathode": "K"}}
FAMILY = {"nmos": "mos", "pmos": "mos", "njfet": "jfet", "pjfet": "jfet", "npn": "bjt", "pnp": "bjt", "diode": "diode"}
# roles of a terminal that is never wired, only named: it is kept beside the device's pins (`bare`)
BARE = ("bulk", "body", "substrate", "well", "shield")
NEEDED = {"mos": "DGS", "jfet": "DGS", "bjt": "CBE", "diode": "AK"}
# a switch: the two ends of its channel are wired; every other terminal (its clock, the clock's
# complement, a driver's supply) is named, not wired. `clock` roles are what its label shows.
CHANNEL = ("a", "b", "channel")
CLOCK = ("clock", "clk", "phase", "control")
CLOCK_BAR = ("clock_b", "clockb", "clkb", "clock_bar", "complement")
# an op-amp's terminals by role: (side of the triangle, sign); any other role stands at the bottom
AMP_SIDE = {"inp": ("left", "+"), "in+": ("left", "+"), "noninverting": ("left", "+"),
            "inn": ("left", "-"), "in-": ("left", "-"), "inverting": ("left", "-"), "in": ("left", ""),
            "out": ("right", ""), "outp": ("right", "+"), "out+": ("right", "+"), "outn": ("right", "-"), "out-": ("right", "-"),
            "supply": ("top", ""), "ground": ("bottom", ""), "cmfb": ("top", ""), "top": ("top", ""), "bottom": ("bottom", ""),
            "left": ("left", ""), "right": ("right", "")}
MOS_MODEL = re.compile(r"[np](mos|fet|ch)")
RAIL = re.compile(r"^(vdd|vcc|avdd|dvdd|vss|gnd|vee|0|agnd|dgnd)")


def _join(text):
    """Deck lines with `+` continuations joined and trailing `;` comments cut."""
    lines = []
    for raw in text.splitlines():
        line = (raw if raw.lstrip().startswith("*@") else raw.split(";", 1)[0]).rstrip()
        if line.lstrip().startswith("+") and lines:
            lines[-1] += " " + line.lstrip()[1:]
        else:
            lines.append(line)
    return lines


def _polarity(model, models):
    """'p' or 'n' for a transistor's model name: from its `.model` line, else from the name."""
    kind = models.get(model.lower(), "")
    name = model.lower()
    if any(kind.startswith(p) for p in P_TYPES):
        return "p"
    if kind:
        return "n"
    return "p" if name.startswith("p") or "pch" in name or "pmos" in name or "pfet" in name or "pnp" in name else "n"


def _mapped(info, guess):
    """(schema type, pins, node index of each pin) for a caller's device `info` (cls, polarity,
    terminals, roles), or None when it is not a device this tool can draw as a primitive. The
    pins are found by role, never by the order the terminals come in. A family class (`mos`,
    `bjt`, ...) with no polarity takes `guess` ('n' or 'p', the model's)."""
    cls = info.cls
    roles = [info.roles[i] if i < len(info.roles) else "" for i in range(len(info.terminals))]
    if cls == "switch":
        main = [i for i, r in enumerate(roles) if r in CHANNEL]
        return ("ideal-switch", ("1", "2"), main) if len(main) == 2 else None
    if cls in ("opamp", "block"):                  # a block's pins stand where an op-amp's of that role would
        main = [i for i, r in enumerate(roles) if r not in BARE]
        sides = [AMP_SIDE.get(roles[i], ("bottom", ""))[0] for i in main]
        if cls == "opamp" and ("left" not in sides or "right" not in sides):
            return None
        return cls, tuple(info.terminals[i].lower() for i in main), main
    if cls in BY_POLARITY:
        cls = BY_POLARITY[cls][(info.polarity if info.polarity in ("n", "p") else guess) == "p"]
    typ = TYPE_OF_CLS.get(cls)
    if typ in ("resistor", "capacitor", "inductor"):
        main = [i for i in range(len(info.terminals)) if not (i < len(info.roles) and info.roles[i] in BARE)][:2]
        return (typ, ("1", "2"), main) if len(main) == 2 else None
    if typ is None:
        return None
    want = ROLE_PIN[FAMILY[typ]]
    at = {want[r]: i for i, r in enumerate(info.roles) if r in want}
    pins = tuple(p for p in want.values() if p in at)
    if not all(p in pins for p in NEEDED[FAMILY[typ]]):
        return None
    return typ, pins, [at[p] for p in pins]


def _device(tokens, models, cells, notes, devices=None):
    """One card -> a schema device, or None when the card is not a device. `devices` maps a
    device's own name or its master (a model or cell name, lower case) to what the caller knows
    of it; the device's own entry wins."""
    name, letter = tokens[0], tokens[0][0].upper()
    args = [t for t in tokens[1:] if "=" not in t]
    dev = {"name": name, "card": name.lower(), "x": 0, "y": 0, "rotation": 0, "mirror": "none",
           "gate_side": None, "source_dir": None, "master": None, "tags": []}
    devices = devices or {}

    def known(master):
        """Note the master and take its tags from the caller's knowledge; -> that knowledge or None."""
        dev["master"] = master
        info = devices.get(name.lower(), devices.get(master))
        dev["tags"] = sorted(info.tags) if info is not None else []
        return info

    def finish(kind, pins, nodes):
        dev["type"] = kind
        dev["nets"] = {p: n.lower() for p, n in zip(pins, nodes)}
        dev["terminals"] = {p: [0, 0] for p in pins}
        return dev

    if letter == "N" and len(args) == 5 and not ({name.lower(), args[4].lower()} & devices.keys()) and (
            models.get(args[4].lower(), "")[:4] in ("nmos", "pmos") or MOS_MODEL.search(args[4].lower())):
        letter = "M"
    if letter in FOUR_PIN and len(args) >= 4:
        cell, pins = FOUR_PIN[letter]
        dev["cell"] = cell
        return finish("hierarchical-symbol-" + cell, pins, args[:4])
    if letter in TWO_PIN:
        kind, pins = TWO_PIN[letter]
        if len(args) < 2:
            notes.append("skipped `%s`: a %s needs two nodes" % (" ".join(tokens), kind))
            return None
        if letter == "B" and any(t.lower().startswith("i=") for t in tokens):
            kind = "current-source"
        return finish(kind, pins, args[:2])
    if letter == "M":
        if len(args) < 5:
            notes.append("skipped `%s`: a MOS card is `M d g s b model`" % " ".join(tokens))
            return None
        info = known(args[4].lower())
        pol = info.polarity if info is not None and info.polarity in ("n", "p") else _polarity(args[4], models)
        return finish("pmos" if pol == "p" else "nmos", ("D", "G", "S", "B"), args[:4])
    if letter == "J":
        if len(args) < 4:
            notes.append("skipped `%s`: a JFET card is `J d g s model`" % " ".join(tokens))
            return None
        known(args[3].lower())
        return finish("pjfet" if _polarity(args[3], models) == "p" else "njfet", ("D", "G", "S"), args[:3])
    if letter == "Q":
        if len(args) < 4:
            notes.append("skipped `%s`: a BJT card is `Q c b e model`" % " ".join(tokens))
            return None
        known(args[-1].lower())
        return finish("pnp" if _polarity(args[-1], models) == "p" else "npn", ("C", "B", "E"), args[:3])
    if letter in "XN":
        if len(args) < 2:
            notes.append("skipped `%s`: an instance needs nodes and a cell name" % " ".join(tokens))
            return None
        nodes, cell = args[:-1], args[-1].lower()
        info = known(cell)
        how = _mapped(info, _polarity(cell, models)) if info is not None else None
        if how is not None and len(nodes) >= len(info.terminals):
            term = [t.lower() for t in info.terminals]
            dev["roles"] = {p: term[i] for p, i in zip(how[1], how[2])}
            dev["bare"] = {term[i]: nodes[i].lower() for i, r in enumerate(info.roles)
                           if (r in BARE or how[0] == "ideal-switch") and i not in how[2] and i < len(term)}
            if how[0] == "ideal-switch":            # what its label shows: the clock, else its complement
                clk = [nodes[i].lower() for i, r in enumerate(info.roles) if r in CLOCK and i < len(nodes)]
                dev["clock"] = clk or [nodes[i].lower() for i, r in enumerate(info.roles) if r in CLOCK_BAR and i < len(nodes)]
            elif how[0] in ("opamp", "block"):
                dev["cell"] = cell
                dev["sides"] = {term[i]: list(AMP_SIDE.get(info.roles[i], ("bottom", ""))) for i in how[2]}
            kind = "hierarchical-symbol-" + cell if how[0] == "block" else how[0]
            return finish(kind, how[1], [nodes[i] for i in how[2]])
        if how is not None:
            notes.append("`%s`: %d nodes for the %d terminals of %s; drawn as a block" % (name, len(nodes), len(info.terminals), cell))
        ports = cells.get(cell)
        if ports is None or len(ports) != len(nodes):
            if ports is not None:
                notes.append("`%s`: %d nodes for the %d ports of %s; pins named by position" % (name, len(nodes), len(ports), cell))
            ports = ["p%d" % (i + 1) for i in range(len(nodes))]
        low = [p.lower() for p in ports]
        signal = [p for p in low if not RAIL.match(p)]
        ins = [p for p in signal if AMP_IN.match(p)]
        outs = [p for p in signal if AMP_OUT.match(p)]
        amp = (len(outs) == 1 and 1 <= len(ins) <= 2 or len(outs) == len(ins) == 2) and len(ins) + len(outs) == len(signal)
        dev["cell"] = cell
        return finish("opamp" if amp else "hierarchical-symbol-" + cell, ports, nodes)
    if letter != "K":
        notes.append("skipped `%s`: no such card letter" % " ".join(tokens))
    return None


def read_netlist(text, name="circuit", devices=None):
    """-> (schema, statements, notes). See the module header for what is read. `devices`: {master:
    object with cls, polarity, terminals, roles, tags}: an X instance of such a master with a
    primitive class (nmos, pmos, npn, pnp, njfet, pjfet, diode, res, cap, ind) is that device,
    its pins found by role."""
    known = {k.lower(): v for k, v in (devices or {}).items()}
    assert isinstance(text, str)
    models, cells, statements, notes = {}, {}, [], []
    top_cards, cell_cards, order, cur = [], {}, [], None
    lines = _join(text)
    for line in lines:                     # first pass: models and cell ports, so order does not matter
        t = line.split()
        if len(t) >= 3 and t[0].lower() == ".model":
            models[t[1].lower()] = t[2].lower().split("(")[0]
        elif len(t) >= 2 and t[0].lower() == ".subckt":
            ports = []
            for p in t[2:]:
                if p.lower().startswith("params:") or "=" in p:
                    break
                ports.append(p)
            cells[t[1].lower()] = ports
    for line in lines:
        s = line.strip()
        if s.startswith("*@"):
            statements.append(s[2:].strip())
            continue
        if not s or s[0] == "*":
            continue
        t = s.split()
        head = t[0].lower()
        if head == ".subckt" and len(t) >= 2:
            cur = t[1].lower()
            cell_cards[cur] = []
            order.append(cur)
        elif head == ".ends":
            cur = None
        elif head[0] == ".":
            continue
        elif cur is None:
            top_cards.append(t)
        else:
            cell_cards[cur].append(t)
    if top_cards and not any(c[0][0].upper() in "RCLDVIEFGHBSWTMQJXN" and len(c) >= 3 for c in top_cards):
        notes += ["skipped `%s`: not a card" % " ".join(c) for c in top_cards]
        top_cards = []
    if top_cards:
        cards, ports, title = top_cards, [], name
    elif order:
        cards, ports, title = cell_cards[order[-1]], cells[order[-1]], order[-1]
    else:
        cards, ports, title = [], [], name
    found, seen = [], set()
    for t in cards:
        d = _device(t, models, cells, notes, known)
        if d is None:
            continue
        if d["card"] in seen:
            notes.append("skipped `%s`: a second device named %s" % (" ".join(t), d["name"]))
            continue
        seen.add(d["card"])
        d["text"] = " ".join(t[1:]).lower()
        found.append(d)
    schema = {"id": title, "title": title, "unit": 40.0, "devices": found, "markers": [], "wires": [],
              "junctions": [], "labels": [], "net_pieces": {}, "ports": [p.lower() for p in ports]}
    return schema, "\n".join(statements), notes
