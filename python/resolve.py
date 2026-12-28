"""Which symbol each device is drawn with: the caller's, or this tool's own.

    check(symbols)            raises ValueError for data that is not a symbol set
    resolve(schema, symbols)  writes `symbol_from` on every device, and `symbol` (the caller's
                              pins and box, px, canonical frame) where the caller's is used;
                              -> notes

Per device, in order: `instances[name]`, `masters[master]`, `classes[class]`, the built-in symbol (a transistor, a
two-pin part, the op-amp triangle), a generated box. A caller's symbol is used only when it
fits the device and the grid; when it cannot be, a note says why and the next is tried.
A two-pin part takes the first two pins as a, b; a transistor finds d, g, s (b) by name
(`D`/`drain`/`C`..., else the order D G S B); a block finds each of its pins by name, else by
the order of its ports. Pins named `hidden` are not drawn or wired.

A symbol may also carry `clear` [x0, y0, x1, y1], the box the writing its own tool puts by
it takes (parameters, names): other symbols stand clear of it, wires pay to cross it; `says`,
the box of each text by itself, which a drawing with hints keeps clear; and
`shapes`, its drawing, for the SVG: [{"kind": "line"|"polygon", "points": [[x, y], ...],
"filled"?}, {"kind": "circle", "at": [x, y], "r", "filled"?}, {"kind": "text", "at": [x, y],
"text", "anchor": start|middle|end, "size"}], in the symbol's frame and units.
"""
import math
from fractions import Fraction
from .buses import expand, gather
from .circuit import MOS, BJT, TWO
from .custom import leaves

GRID = 10
SHAPES = ("line", "polygon", "circle", "text")
CLASS = {"resistor": "res", "capacitor": "cap", "inductor": "ind", "voltage-source": "vsource", "current-source": "isource",
         "ideal-switch": "switch", "simple-switch": "switch", "closed-switch": "switch", "opamp": "opamp"}
ROLE = {"d": "d", "drain": "d", "c": "d", "collector": "d", "g": "g", "gate": "g", "base": "g", "s": "s", "source": "s",
        "e": "s", "emitter": "s", "bulk": "b", "body": "b"}


def check(symbols):
    """Raise ValueError unless `symbols` is {"unit": int > 0, "masters": {name: Symbol}, "classes": {name: Symbol},
    "instances": {device name: Symbol}} (each table optional) with Symbol {"pins": [{"name", "x", "y", "hidden"?}],
    "box": [x0, y0, x1, y1]}. -> (unit, masters, classes, instances), names lowercased."""
    if not isinstance(symbols, dict) or not isinstance(symbols.get("unit"), int) or isinstance(symbols["unit"], bool) or symbols["unit"] <= 0:
        raise ValueError("symbols: `unit` must be a positive integer, the caller's pin-to-pin length of a two-pin symbol")
    out = []
    for table in ("masters", "classes", "instances"):
        t = {} if symbols.get(table) is None else symbols[table]
        if not isinstance(t, dict):
            raise ValueError("symbols: `%s` must be a mapping of name to symbol" % table)
        for name, s in t.items():
            ok = isinstance(s, dict) and isinstance(s.get("pins"), list) and s["pins"] and isinstance(s.get("box"), (list, tuple)) and len(s["box"]) == 4
            ok = ok and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in s["box"])
            ok = ok and all(isinstance(p, dict) and isinstance(p.get("name"), str) and all(isinstance(p.get(k), (int, float)) for k in "xy") for p in s["pins"])
            if not ok:
                raise ValueError("symbols: %s %r is not {\"pins\": [{\"name\", \"x\", \"y\"}], \"box\": [x0, y0, x1, y1]}" % (table, name))
            c = s.get("clear")
            if c is not None and not (isinstance(c, (list, tuple)) and len(c) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in c)):
                raise ValueError("symbols: %s %r: `clear` must be [x0, y0, x1, y1]" % (table, name))
            sh = s.get("shapes")
            if sh is not None and not (isinstance(sh, list) and all(isinstance(x, dict) and x.get("kind") in SHAPES for x in sh)):
                raise ValueError("symbols: %s %r: `shapes` must be a list of {\"kind\": %s, ...}" % (table, name, "|".join(SHAPES)))
        out.append({str(k).lower(): v for k, v in t.items()})
    return symbols["unit"], out[0], out[1], out[2]


def kind_of(t):
    """The kind a schema device type is drawn as: t, blk or a two-pin kind."""
    return "t" if t in MOS or t in BJT else TWO.get(t, "blk")


def class_of(d):
    """The class name a device's type has for the caller's `classes`."""
    t = d["type"]
    return "block" if t.startswith("hierarchical-symbol") else CLASS.get(t, t)


def _px(v, scale):
    """v in the caller's units as px, or None when it is not on the 10 px grid."""
    q = Fraction(v).limit_denominator(10 ** 6) * scale
    return int(q) if q.denominator == 1 and q % GRID == 0 else None


def _roles(d, kind, pins):
    """{role: pin dict} of the symbol for this device, or a reason."""
    bare = d.get("bare") or {}
    given = {p["name"].lower(): p for p in pins}
    said = d.get("roles") or {}
    if said and all(t in given for t in said.values()):     # the caller's roles say which pin is which, not its name
        if kind == "blk":
            return {k.lower(): given[t] for k, t in said.items()}
        by = ({"C": "d", "B": "g", "E": "s"} if d["type"] in BJT else {"D": "d", "G": "g", "S": "s", "B": "b"}) if kind == "t" \
            else dict(zip(said, "ab"))
        return {by[k]: given[t] for k, t in said.items()}
    pins = [p for p in pins if p["name"].lower() not in bare]
    if kind == "t":
        bjt = d["type"] in BJT
        found = {}
        for p in pins:
            r = ROLE.get(p["name"].lower())
            r = "g" if bjt and p["name"].lower() == "b" else "b" if r is None and p["name"].lower() == "b" else r
            if r is not None and r not in found:
                found[r] = p
        if not all(r in found for r in "dgs"):
            found = dict(zip("dgsb", pins))
            if len(found) < 3:
                return "needs a pin each for the drain, gate and source"
        return {r: found[r] for r in "dgs" + ("b" if not bjt and "b" in found else "")}
    if kind == "blk":
        low = {p["name"].lower(): p for p in pins}
        want = [w.lower() for w in d["nets"]]
        if all(w in low for w in want):
            return {w: low[w] for w in want}
        vis = [p for p in pins if not p.get("hidden")]
        if len(vis) == len(want):
            return dict(zip(want, vis))
        return "has no pin named %s" % next(w for w in want if w not in low)
    vis = [p for p in pins if not p.get("hidden")]
    return dict(zip("ab", vis)) if len(vis) >= 2 else "needs two pins"


def _fit(d, s, scale):
    """The symbol `s` as {pins, box, b} px for device `d`, or the reason it does not fit."""
    kind = kind_of(d["type"])
    roles = _roles(d, kind, s["pins"])
    if isinstance(roles, str):
        return roles
    at = {}
    for r, p in roles.items():
        if p.get("hidden") and r != "b":
            return "pin %s is hidden" % p["name"]
        x, y = _px(p["x"], scale), _px(p["y"], scale)
        if x is None or y is None:
            return "pin %s is off the 10 px grid at unit %s" % (p["name"], 40 / scale)
        at[r] = (x, y)
    b = at.pop("b", None) if kind == "t" else None
    bx = [Fraction(v).limit_denominator(10 ** 6) * scale for v in s["box"]]
    (xa, xb), (ya, yb) = sorted((bx[0], bx[2])), sorted((bx[1], bx[3]))
    x0, y0, x1, y1 = math.floor(xa), math.floor(ya), math.ceil(xb), math.ceil(yb)     # whole px, never smaller
    if x1 <= x0 or y1 <= y0:
        return "has an empty box"
    xs, ys = [p[0] for p in at.values()], [p[1] for p in at.values()]
    for grown in (False, True):     # as given, and grown to its outer pins: that can enclose another
        if grown:
            x0, y0, x1, y1 = min([x0] + xs), min([y0] + ys), max([x1] + xs), max([y1] + ys)
        inner = [r for r, (x, y) in at.items() if x0 < x < x1 and y0 < y < y1]
        if inner:
            return "has pin %s inside its box (a pin lies on the box or outside it)" % roles[inner[0]]["name"]
    bare = {}
    for p in s["pins"]:
        if p["name"].lower() in (d.get("bare") or {}):
            x, y = _px(p["x"], scale), _px(p["y"], scale)
            if x is None or y is None:
                return "pin %s is off the 10 px grid at unit %s" % (p["name"], 40 / scale)
            if (x, y) in at.values() or (x, y) in [q for q, _ in bare.values()]:
                return "has two pins on one point"
            bare[p["name"].lower()] = ((x, y), p["name"])
    for (x, y), _ in bare.values():     # no wire over a bare pin: 1 px past it, unless that encloses a wired pin
        wide = (min(x0, x - 1), min(y0, y - 1), max(x1, x + 1), max(y1, y + 1))
        if not any(wide[0] < px < wide[2] and wide[1] < py < wide[3] for px, py in at.values()):
            x0, y0, x1, y1 = wide
    centre = (sum(xs) / float(len(xs)), sum(ys) / float(len(ys)))
    dirs = {r: leaves(x, y, (x0, y0, x1, y1), centre) for r, (x, y) in at.items()}
    if len({tuple(p) for p in at.values()}) < len(at):
        return "has two pins on one point"
    if kind == "t":
        dd, dg, ds = dirs["d"], dirs["g"], dirs["s"]
        if dd[0] != -ds[0] or dd[1] != -ds[1] or dg[0] * dd[0] + dg[1] * dd[1] != 0:
            return "needs the drain and the source on opposite sides and the gate on a third"
    elif kind != "blk" and (dirs["a"][0] != -dirs["b"][0] or dirs["a"][1] != -dirs["b"][1]):
        return "needs its two pins on opposite sides"
    keys = list(d["terminals"])
    if kind == "t":
        by = {"C": "d", "B": "g", "E": "s"} if d["type"] in BJT else {"D": "d", "G": "g", "S": "s", "B": "b"}
        names = {k: roles[by[k]]["name"] for k in keys if by.get(k) in roles}
    elif kind == "blk":
        names = {k: roles[k.lower()]["name"] for k in keys}
    else:
        names = {keys[0]: roles["a"]["name"], keys[1]: roles["b"]["name"]}
    out = {"pins": {r: list(v) for r, v in at.items()}, "box": [x0, y0, x1, y1], "b": list(b) if b else None, "names": names}
    whole = lambda box: [f(Fraction(v).limit_denominator(10 ** 6) * scale for v in box[i::2]) for f in (min, max) for i in (0, 1)]
    if s.get("clear") is not None:                  # its writing: whole px, never smaller, the box in it
        ca, cc, cb, cd = whole(s["clear"])
        out["clear"] = [min(x0, math.floor(ca)), min(y0, math.floor(cc)), max(x1, math.ceil(cb)), max(y1, math.ceil(cd))]
    if s.get("says"):
        out["says"] = [[math.floor(a), math.floor(b), math.ceil(c), math.ceil(d)] for a, b, c, d in map(whole, s["says"])]
    if s.get("shapes"):
        out["shapes"] = scale_shapes(s["shapes"], float(scale))
    if bare:
        out["bare"] = {k: list(v) for k, (v, _) in bare.items()}
        names.update({k: n for k, (_, n) in bare.items()})
    return out


def scale_shapes(shapes, k, flip=1):
    """`shapes` with every length times k (and y times `flip`)."""
    out = []
    for sh in shapes:
        t = dict(sh)
        if "points" in sh:
            t["points"] = [[float(x) * k, float(y) * k * flip] for x, y in sh["points"]]
        if "at" in sh:
            t["at"] = [float(sh["at"][0]) * k, float(sh["at"][1]) * k * flip]
        for key in ("r", "size"):
            if key in sh:
                t[key] = float(sh[key]) * k
        out.append(t)
    return out


def resolve(schema, symbols):
    """Choose each device's symbol (see the module header). -> notes."""
    notes = []
    unit, masters, classes, instances = check(symbols) if symbols else (None, {}, {}, {})
    scale = Fraction(40, unit) if unit else None
    schema["symbol_unit"] = unit
    if unit and symbols.get("text"):                   # how wide the caller's tool writes a character of a net's name
        schema["text"] = float(symbols["text"] * scale)
    for d in schema["devices"]:
        d.pop("symbol", None)
        d["symbol_from"] = "box" if kind_of(d["type"]) == "blk" and d["type"] != "opamp" else "builtin"
        keys = (("instance", instances, d["name"].lower()), ("master", masters, (d.get("master") or "").lower()), ("class", classes, class_of(d)))
        for src, table, key in keys:
            if key not in table:
                continue
            if kind_of(d["type"]) == "blk" and any(len(expand(p["name"])) > 1 for p in table[key]["pins"]):
                gather(d, [p["name"].lower() for p in table[key]["pins"]])         # a pin of the symbol that is a bus
            got = _fit(d, table[key], scale)
            if isinstance(got, str):
                notes.append("%s: the symbol for %s %s is not used: it %s" % (d["name"], src, key, got))
                continue
            d["symbol"], d["symbol_from"] = got, src
            break
    return notes
