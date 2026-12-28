"""Cadence Virtuoso out of a drawing, and Virtuoso's symbols into one.

    symbols_from(masters=, instances=, classes=, grid=)   Virtuoso symbol geometry -> a `symbols` table
    export(placement, symbols)                             a placement drawn with that table -> a plan
    verify(plan)                                           -> findings: the plan's nets read back from its geometry
    art(placement, name, grid=, scale=)                    a device's built-in symbol in user units, to draw in Virtuoso

Virtuoso's frame: user units (a schematic grid of 0.0625 by default), y up, an instance stood
by its origin and one of eight orients. R90 turns a quarter counter-clockwise; MY mirrors x,
MX mirrors y; MYR90 and MXR90 mirror first, then turn. cktImg's frame (CONTROLS.md section 5):
px, y down, mirror about the vertical axis first, then quarter turns clockwise. The orient of a
device is the Virtuoso orient whose matrix is cktImg's turn seen through the flip of y, found
by comparing matrices, never written out by hand; `export` checks every pin of every instance
against the drawing's own `terminals`.

A plan is plain data, all lengths in user units:
    instances  [{name, lib, cell, view, origin [x, y], orient, pins {terminal: [x, y]}, nets {terminal: net}}]
    wires      [{net, points [[x, y], [x, y]]}]   one straight piece each, split wherever anything
               joins it, so every connection is an end on an end or on a pin
    pins       [{name, direction input|output|inputOutput, at, side [dx, dy], stub}]: the cell's ports,
               one a net (a net drawn with its name at several places has its other ones as labels)
    labels     [{net, at, side, kind supply|ground|name|bare, stub [x, y] or None}]: a net joined by
               name: a rail symbol, a name, a body terminal. `stub` is the end of the short wire to
               draw from `at` for a label that sits on no wire
Junction dots are left to Virtuoso.
"""
import math
from fractions import Fraction
from .custom import TURNS, apply
from .resolve import check as check_symbols, class_of, scale_shapes

UNIT = 4           # cktImg's `unit` for the tables built here: one pitch is 10 px
PX = 10            # px per pitch
ORIENTS = {        # Virtuoso orient -> the matrix, y up, applied to a column (x, y)
    "R0": ((1, 0), (0, 1)), "R90": ((0, -1), (1, 0)), "R180": ((-1, 0), (0, -1)), "R270": ((0, 1), (-1, 0)),
    "MY": ((-1, 0), (0, 1)), "MX": ((1, 0), (0, -1)), "MYR90": ((0, -1), (-1, 0)), "MXR90": ((0, 1), (1, 0)),
}
BODY = ("nmos", "pmos", "njfet", "pjfet")
DIRECTION = {"input": "input", "output": "output", "passive": "inputOutput", None: "inputOutput"}


def orient(rotation, mirror):
    """The Virtuoso orient of cktImg's turn (rotation 0/90/180/270 clockwise y down, mirror none|x)."""
    m = dict(TURNS)[(rotation, 1 if mirror in ("x", 1, True) else 0)]
    up = ((m[0][0], -m[0][1]), (-m[1][0], m[1][1]))       # F m F, F = diag(1, -1)
    return next(n for n, o in ORIENTS.items() if o == up)


def place_pin(orient_name, origin, x, y):
    """Where a symbol pin (x, y) (user units, y up) lands for an instance at `origin` with `orient_name`."""
    m = ORIENTS[orient_name]
    return [origin[0] + m[0][0] * x + m[0][1] * y, origin[1] + m[1][0] * x + m[1][1] * y]


# ------------------------------------------------------------------------------------------ symbols in
def _units(v, grid):
    """v as a whole number of grid steps, or None when it is off the grid."""
    q = Fraction(v).limit_denominator(10 ** 6) / Fraction(grid).limit_denominator(10 ** 6)
    return int(q) if q.denominator == 1 else None


def symbols_from(masters=None, instances=None, classes=None, grid=0.0625, target=40, text=None):
    """A cktImg `symbols` table from Virtuoso geometry. Each table maps a key to {"pins": [{"name",
    "x", "y", "hidden"?}], "box": [x0, y0, x1, y1]} in user units, y up, the pin centres as
    Virtuoso has them; optional "clear" [x0, y0, x1, y1], the box its labels take (the
    parameters and names Virtuoso writes by an instance: other symbols are placed clear of it), "says",
    the box of each text by itself, which only a drawing with hints keeps clear,
    and "shapes" (see `art`), its drawing for the SVG; any other key (a cell [lib, cell, view])
    is kept. Mark a pin that is never
    wired (a body, a switch's clock) `hidden`: the box, which in Virtuoso also holds the labels,
    is cut back to every other pin that lies inside it, one edge to each. Every pin must lie on
    `grid`: one that does not raises ValueError naming it. The pitch is the coarsest multiple of
    `grid` that keeps every pin on it and leaves the shortest symbol at least `target` px tall
    or wide; one pitch is 10 px. `text` is the width the tool writes a character of a net's name in.
    -> {"unit", "pitch", "grid", "masters", "instances", "classes"}."""
    tables = {"masters": masters or {}, "instances": instances or {}, "classes": classes or {}}
    steps, spans = [], []
    for tname, table in tables.items():
        for key, s in table.items():
            pts = []
            for p in s["pins"]:
                g = (_units(p["x"], grid), _units(p["y"], grid))
                if None in g:
                    raise ValueError("symbol %s %s: pin %s at (%g, %g) is off the %g grid; snap the symbol's pins to the grid"
                                     % (tname[:-1], key, p["name"], p["x"], p["y"], grid))
                pts.append(g)
            steps += [abs(v) for g in pts for v in g if v]
            wired = [g for g, p in zip(pts, s["pins"]) if not p.get("hidden")]
            if len(wired) >= 2:
                spans.append(max(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for a in wired for b in wired))
    m = 0
    for v in steps:
        m = math.gcd(m, v)
    m = m or 1
    short = min(spans) if spans else m
    m = max([d for d in range(1, m + 1) if m % d == 0 and short * PX // d >= target] or [1])
    pitch = Fraction(grid).limit_denominator(10 ** 6) * m
    out = {"unit": UNIT, "pitch": float(pitch), "grid": grid}
    if text:
        out["text"] = float(text / pitch)
    for tname, table in tables.items():
        out[tname] = {}
        for key, s in table.items():
            sym = {k: v for k, v in s.items() if k not in ("pins", "box", "clear", "says", "shapes")}
            sym["pins"] = [dict(p, x=int(Fraction(p["x"]).limit_denominator(10 ** 6) / pitch),
                                y=-int(Fraction(p["y"]).limit_denominator(10 ** 6) / pitch)) for p in s["pins"]]
            x0, y0, x1, y1 = [Fraction(v).limit_denominator(10 ** 6) / pitch for v in s["box"]]
            box = [min(x0, x1), -max(y0, y1), max(x0, x1), -min(y0, y1)]
            wired = [(p["x"], p["y"]) for p in sym["pins"] if not p.get("hidden")]
            every = [(p["x"], p["y"]) for p in sym["pins"]]
            if any(box[0] < x < box[2] and box[1] < y < box[3] for x, y in wired):
                pb = _pin_box(wired, every)           # Virtuoso's box holds the labels: the pins' own box,
                if all(not (pb[0] < x < pb[2] and pb[1] < y < pb[3]) for x, y in wired):
                    box = pb
                else:                                 # else (a block, pins all round) each inside pin's nearest edge comes to it
                    for x, y in wired:
                        if box[0] < x < box[2] and box[1] < y < box[3]:
                            gaps = {0: x - box[0], 2: box[2] - x, 1: y - box[1], 3: box[3] - y}
                            side = min(sorted(gaps), key=lambda k: gaps[k])
                            box[side] = x if side in (0, 2) else y
            sym["box"] = [float(v) for v in box]
            steps = lambda box: [Fraction(v).limit_denominator(10 ** 6) / pitch for v in box]
            down = lambda c0, c1, c2, c3: [float(min(c0, c2)), float(-max(c1, c3)), float(max(c0, c2)), float(-min(c1, c3))]
            if s.get("clear") is not None:            # its writing: other symbols stand clear of it
                sym["clear"] = down(*steps(s["clear"]))
            if s.get("says"):
                sym["says"] = [down(*steps(b)) for b in s["says"]]
            if s.get("shapes"):
                sym["shapes"] = scale_shapes(s["shapes"], 1 / float(pitch), flip=-1)
            out[tname][key] = sym
    return out


def _pin_box(pts, every=None):
    """The box of the wired pins (pitch units, y down), every pin on an edge and none on a corner:
    a flat axis opens by one pitch each way. A corner pin is a side pin (a generated cell symbol:
    inputs in a column on the left, outputs on the right), so the top or bottom moves out one pitch;
    unless its column is only pins at the top and bottom (a PDK MOS: D over S, G left), then that
    column's side moves out instead. `every` (all the pins, hidden ones too) sets the extent: a hidden
    pin (a switch's clock) is still a terminal in Virtuoso, so no wire or symbol may come to it."""
    every = every or pts
    x0, x1 = min(x for x, _ in every), max(x for x, _ in every)
    y0, y1 = min(y for _, y in every), max(y for _, y in every)
    if x0 == x1:
        x0, x1 = x0 - 1, x1 + 1
    if y0 == y1:
        y0, y1 = y0 - 1, y1 + 1
    box = [x0, y0, x1, y1]
    for x, y in pts:
        if x in (box[0], box[2]) and y in (box[1], box[3]):
            col = [q for q in pts if q[0] == x]
            if len(col) > 1 and all(q[1] in (box[1], box[3]) for q in col):
                box[2 if x == box[2] else 0] += 1 if x == box[2] else -1
            else:
                box[3 if y == box[3] else 1] += 1 if y == box[3] else -1
    return box


# ------------------------------------------------------------------------------------------ plan out
def _used(d, tables):
    """The caller's symbol a placed device was drawn with, or None."""
    unit, masters, classes, instances = tables
    src = d.get("symbol_from")
    key = {"instance": d["name"].lower(), "master": (d.get("master") or "").lower(), "class": class_of(d)}.get(src)
    return {"instance": instances, "master": masters, "class": classes}.get(src, {}).get(key)


def export(placement, symbols):
    """The plan (see the module header) of a placement `place` returned for a deck drawn with
    `symbols` (a table from `symbols_from`, each symbol with its "cell" [lib, cell, view]).
    Raises ValueError when a device was not drawn with a symbol of the table, or when a pin
    does not land where the drawing has it."""
    tables = check_symbols(symbols)
    pitch = Fraction(symbols["pitch"]).limit_denominator(10 ** 6)
    s = pitch / PX

    def at(p):
        return [float(Fraction(p[0]) * s), float(-Fraction(p[1]) * s)]

    plan = {"pitch": float(pitch), "instances": [], "wires": [], "pins": [], "labels": []}
    if placement.get("asides"):
        plan["asides"] = {n: at(p[:2]) for n, p in placement["asides"].items()}
    if placement.get("notes"):
        plan["notes"] = [{"text": n["text"], "kind": n["kind"], "at": at(n["at"])} for n in placement["notes"]]
    points = set()                                    # every point something joins a wire at
    for d in placement["devices"]:
        sym = _used(d, tables)
        if sym is None or "cell" not in sym:
            raise ValueError("%s is drawn with cktImg's own symbol (%s), not a Virtuoso one" % (d["name"], d.get("symbol_from")))
        o, origin = orient(d["rotation"], d["mirror"]), at((d["x"], d["y"]))
        names = (d.get("symbol") or {}).get("names") or {}
        given = {p["name"]: (float(Fraction(p["x"]) * pitch), float(-Fraction(p["y"]) * pitch)) for p in sym["pins"]}
        pins, nets = {}, {}
        for term, point in d["terminals"].items():
            if term in d.get("hidden", ()):           # its symbol has no such pin: the body is a parameter
                continue
            name = names.get(term, term)
            want = at(point)
            got = place_pin(o, origin, *given[name])
            if any(abs(a - b) > 1e-9 for a, b in zip(want, got)):
                raise ValueError("%s: pin %s lands at %s under %s, the drawing has it at %s" % (d["name"], name, got, o, want))
            pins[name], nets[name] = want, d["nets"].get(term)
            points.add(tuple(want))
        lib, cell, view = sym["cell"]
        plan["instances"].append({"name": d["name"], "lib": lib, "cell": cell, "view": view, "origin": origin,
                                  "orient": o, "pins": pins, "nets": nets})
        if "name_at" in d:                             # `hide x.text`: only its name is written, by the caller, there
            dx, dy, anchor = d["name_at"]
            plan["instances"][-1]["name_at"] = [*at((d["x"] + dx, d["y"] + dy)), anchor]
    ports = set(placement.get("ports") or ())         # a flow's end that is no port of the cell (a testbench's output) is a name
    for m in placement["markers"]:
        side = [m["side"][0], -m["side"][1]] if m.get("side") else ([0, 1] if m["kind"] == "supply" else [0, -1])
        if m["kind"] == "port" and m["net"] in ports and m["net"] not in {p["name"] for p in plan["pins"]}:
            plan["pins"].append({"name": m["net"], "direction": DIRECTION.get(m.get("direction"), "inputOutput"),
                                 "at": at(m["at"]), "side": side, "loose": m.get("loose", False)})
        elif m["kind"] == "port":                     # one pin a net: its other ports are names
            plan["labels"].append({"net": m["net"], "at": at(m["at"]), "side": side, "kind": "name", **({"loose": True} if m.get("loose") else {})})
        else:
            plan["labels"].append({"net": m["net"], "at": at(m["at"]), "side": side, "kind": m["kind"], **{k: True for k in ("hint", "loose") if m.get(k)}})
        points.add(tuple(at(m["at"])))
    for l in placement["labels"]:
        side = [l["side"][0], -l["side"][1]]
        plan["labels"].append({"net": l["net"], "at": at(l["at"]), "side": side, "kind": "name", **({"loose": True} if l.get("loose") else {})})
        points.add(tuple(at(l["at"])))
    for w in placement["wires"]:
        for a, b in w["segments"]:
            points.update((tuple(at(a)), tuple(at(b))))
    for w in placement["wires"]:                      # split at every point that joins: ends meet ends
        for a, b in w["segments"]:
            a, b = at(a), at(b)
            inner = sorted((p for p in points if _inside(p, a, b)), key=lambda p: abs(p[0] - a[0]) + abs(p[1] - a[1]))
            chain = [a] + [list(p) for p in inner] + [b]
            plan["wires"] += [{"net": w["net"], "points": [p, q]} for p, q in zip(chain, chain[1:])]
    on_wire = {tuple(p) for w in plan["wires"] for p in w["points"]}
    for l in plan["labels"] + plan["pins"]:
        l["stub"] = None if l.pop("loose", False) or tuple(l["at"]) in on_wire else _stub(plan, l["at"], l["side"], s * PX)
    for d, inst in zip(placement["devices"], plan["instances"]):     # a body: named on a short stub of its own
        sym = d.get("symbol") or {}
        names = sym.get("names") or {}
        body = sorted((sym.get("bare") or {}).keys()) + (["B"] if d["type"] in BODY and "B" in d["terminals"] else [])
        for term in body:
            name = names.get(term, term)
            if term in d.get("hidden", ()):
                continue
            point, net = inst["pins"][name], inst["nets"][name]
            if net is None or _named(plan, point) or tuple(point) in on_wire:
                continue
            side = _away(point, _box(d, s))
            plan["labels"].append({"net": net, "at": point, "side": side, "kind": "bare",
                                   "stub": _stub(plan, point, side, s * PX)})
    pinned = {p["name"] for p in plan["pins"]}
    xs = [q[0] for i in plan["instances"] for q in i["pins"].values()] or [0]
    ys = [q[1] for i in plan["instances"] for q in i["pins"].values()] or [0]
    spare = 0
    for net in sorted(ports - pinned):                # a rail, a named net or a body's net that is a port: its first label is its pin
        first = next((l for l in plan["labels"] if l["net"] == net), None)
        if first is not None:
            plan["labels"].remove(first)
            plan["pins"].append({"name": net, "direction": "inputOutput", "at": first["at"], "side": first["side"], "stub": first["stub"]})
        else:                                         # a port nothing inside uses: a pin of its own, left of the drawing
            spare += 1
            at = [min(xs) - 4 * float(pitch), max(ys) - 2 * spare * float(pitch)]
            plan["pins"].append({"name": net, "direction": "inputOutput", "at": at, "side": [-1, 0], "stub": None})
    return plan


def _named(plan, point):
    return any(tuple(x["at"]) == tuple(point) for x in plan["labels"] + plan["pins"])


def _box(d, s):
    """The device's symbol box in user units, y up: (x0, y0, x1, y1)."""
    sym = d.get("symbol") or {}
    x0, y0, x1, y1 = sym.get("box") or (0, 0, 0, 0)
    m = dict(TURNS)[(d["rotation"], 1 if d["mirror"] == "x" else 0)]
    (ax, ay), (bx, by) = apply(m, x0, y0), apply(m, x1, y1)
    X0, X1 = sorted((ax + d["x"], bx + d["x"]))
    Y0, Y1 = sorted((ay + d["y"], by + d["y"]))
    return (float(X0 * s), float(-Y1 * s), float(X1 * s), float(-Y0 * s))


def _away(p, box):
    """The side a body pin's stub goes: out of the box's nearest edge, or right."""
    x0, y0, x1, y1 = box
    out = {(-1, 0): p[0] - x0, (1, 0): x1 - p[0], (0, -1): p[1] - y0, (0, 1): y1 - p[1]}
    return list(min(sorted(out), key=lambda d: out[d]))


def _inside(p, a, b):
    """True when p lies on segment a-b, strictly between its ends."""
    if tuple(p) in (tuple(a), tuple(b)):
        return False
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return abs(cross) < 1e-9 and min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 \
        and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9


def _stub(plan, p, side, step, own=None):
    """The end of a one-pitch wire from p that touches nothing else: along `side`, else any
    other way. Raises ValueError when every way is taken."""
    others = [w["points"] for w in plan["wires"]]
    pins = {tuple(q) for i in plan["instances"] for q in i["pins"].values()} - {tuple(p)}
    marks = {tuple(x["at"]) for x in plan["labels"] + plan["pins"]} - {tuple(p)}
    marks |= {tuple(x["stub"]) for x in plan["labels"] + plan["pins"] if x.get("stub")}
    for d in [tuple(side)] + [d for d in ((1, 0), (-1, 0), (0, 1), (0, -1)) if d != tuple(side)]:
        e = [p[0] + d[0] * step, p[1] + d[1] * step]
        seg = (p, e)
        if any(_inside(q, *seg) or tuple(q) == tuple(e) for q in pins | marks):
            continue
        if any(_touch(seg, (a, b)) for a, b in others):
            continue
        return [round(e[0], 9), round(e[1], 9)]
    raise ValueError("no room for a label stub at %s" % (p,))


def _touch(s, t):
    return _inside(s[0], *t) or _inside(s[1], *t) or _inside(t[0], *s) or _inside(t[1], *s) or \
        tuple(s[1]) in (tuple(t[0]), tuple(t[1])) or tuple(s[0]) in (tuple(t[0]), tuple(t[1]))


# ------------------------------------------------------------------------------------------ oracle
def verify(plan):
    """The plan's nets read back from its geometry alone, as Virtuoso would extract them: a wire
    joins what lies on its ends (wire ends, pins, labels and their stubs); a label or a pin
    joins everything that carries its name. -> [sentence] for every terminal on the wrong net,
    every net split in two, and every two nets joined; empty when the plan is the netlist."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(a, b):
        parent[find(a)] = find(b)
    key = lambda p: ("pt", round(p[0], 6), round(p[1], 6))
    for w in plan["wires"]:
        a, b = w["points"]
        join(key(a), key(b))
    for w in plan["wires"]:                           # an end on the middle of another wire joins it too, in Virtuoso
        for v in plan["wires"]:
            for p in w["points"]:
                if v is not w and _inside(p, *v["points"]):
                    join(key(p), key(v["points"][0]))
    for x in plan["labels"] + plan["pins"]:
        name = x.get("net") or x.get("name")
        join(key(x["at"]), ("net", name))
        if x.get("stub"):
            join(key(x["at"]), key(x["stub"]))
    for i in plan["instances"]:
        for t, p in i["pins"].items():
            join(("term", i["name"], t), key(p))
    found, net_of = [], {}
    for i in plan["instances"]:
        for t, net in i["nets"].items():
            if net is None:
                continue
            r = find(("term", i["name"], t))
            if net_of.setdefault(net, r) != r:
                found.append("net %s is split: %s.%s is not joined to the rest" % (net, i["name"], t))
    seen = {}
    for net, r in net_of.items():
        if r in seen:
            found.append("nets %s and %s are joined" % (seen[r], net))
        seen.setdefault(r, net)
    return found


# ------------------------------------------------------------------------------------------ built-in symbols out
TEXT_H = 0.7       # a text's height, as a part of its font size


def art(placement, name, grid=0.0625, scale=1):
    """The built-in symbol a placed device was drawn with (a switch, an op-amp, a block...), in
    Virtuoso's frame (user units, y up, the device's origin at 0, 0; one 10 px step is one
    `grid`, times `scale`), so a caller can draw the same symbol in its tool:
    -> {"pins": [{"name", "x", "y", "net"}], "box": [x0, y0, x1, y1], "shapes": [...]} (a pin named as
    the device's terminal: D G S, a two-pin part's 1 2 or its card's names, a block's port); shapes as
    `symbols_from` takes them: {"kind": "line"|"polygon", "points", "filled"?}, {"kind": "circle",
    "at", "r", "filled"?}, {"kind": "text", "at" (its baseline point), "text", "anchor", "size"
    (its height)}. The device's name and caption are left out: the tool writes its own.
    Raises ValueError for a device drawn with a caller's symbol, or a pin that `scale` puts off the grid."""
    from .circuit import Ckt
    from . import render, symbols
    c = Ckt(placement)
    i = next(k for k, d in enumerate(placement["devices"]) if d["name"] == name)
    d, v = placement["devices"][i], c.devs[i]
    if v.sym is not None:
        raise ValueError("%s is drawn with a caller's symbol, not a built-in one" % name)
    o = d["orient"]
    strokes = render._built_in(v, o)
    own = {v.name} | {t for t, _ in symbols.texts(v)}
    k = Fraction(grid).limit_denominator(10 ** 6) * Fraction(scale).limit_denominator(10 ** 6) / PX
    f = lambda x, y: [float(Fraction(x).limit_denominator(10 ** 6) * k), float(-Fraction(y).limit_denominator(10 ** 6) * k)]
    shapes = []
    for s in strokes:
        if s[0] == "L":
            shapes.append({"kind": "line", "points": [f(s[1], s[2]), f(s[3], s[4])]})
        elif s[0] == "C":
            shapes.append({"kind": "circle", "at": f(s[1], s[2]), "r": float(s[3] * k), "filled": bool(s[4])})
        elif s[0] == "P":
            shapes.append({"kind": "polygon" if s[2] else "line", "points": [f(x, y) for x, y in s[1]], "filled": bool(s[3])})
        elif s[3] not in own:
            size = 11 if s[0] == "T" else 8
            shapes.append({"kind": "text", "at": f(s[1], s[2]), "text": s[3], "anchor": s[4], "size": round(size * TEXT_H * float(k), 6)})
    keys = list(d["terminals"])
    names = {"a": keys[0], "b": keys[1]} if v.kind not in ("t", "blk") else \
        {p.lower(): p for p in keys} if v.kind == "blk" else {"d": "D", "g": "G", "s": "S"}
    pins = []
    for p, (x, y, ex, ey) in sorted(symbols.pins(v, o).items()):
        if (Fraction(x) * Fraction(scale).limit_denominator(10 ** 6)) % PX or (Fraction(y) * Fraction(scale).limit_denominator(10 ** 6)) % PX:
            raise ValueError("%s: pin %s lands off the grid at scale %s" % (name, p, scale))
        px, py = f(x, y)
        pins.append({"name": names.get(p, p), "x": px, "y": py, "net": v.net(p)})
    x0, y0, x1, y1 = symbols.body(v, o)
    (ax, ay), (bx, by) = f(x0, y0), f(x1, y1)
    return {"pins": pins, "box": [min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)], "shapes": shapes}
