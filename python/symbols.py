"""Symbol geometry: where a device's pins are, which way a wire leaves each, what it covers.

Everything is in pixels on a 10 px grid; one symbol unit is 40 px (a MOS drain-to-source
length), the corpus's own scale. An orientation `o` is a dict:

    transistor   {"upright": bool, "gate": "left"|"right"|"up"|"down", "flip": bool}
    two-pin part {"upright": bool, "flip": bool}        flip: pin a at the bottom / right
    block        {}                                     inputs left, outputs right
    any          {..., "turn": (0|90|180|270, 0|1)}     as a `face` line stands it: the symbol mirrored
                                                        about its vertical axis or not, then turned clockwise

`pins(dev, o)` gives {pin: (dx, dy, ex, ey)} with (ex, ey) the direction a wire leaves the
pin; `body(dev, o)` the box (x0, y0, x1, y1) no wire or other symbol may enter. Pins lie on
the edge of the box. `stamp` writes a placement into the drawing schema.
"""
import re
from .circuit import BLOCK_OUT
from .custom import TURNS, apply, turn_box, turn_shapes

UNIT, GRID = 40, 10
TEXT = 7           # px of width a character of a name takes
LETTERS = {"title": 24, "heading": 14, "remark": 8}    # px a letter of a note is high
SUPPLY_PIN = re.compile(r"^(vdd|vcc|avdd|dvdd|v\+|vp$|vpp)")
GROUND_PIN = re.compile(r"^(vss|gnd|vee|agnd|dgnd|0$|v-)")
BIAS_PIN = re.compile(r"^(vb|bias|ib|vcas|vcm|vc$|su$)")
INVERTING = re.compile(r"(-|n|m)$")


def block_sides(dev):
    """{'left': [pins], 'right': [...], 'top': [...], 'bottom': [...]} for a block."""
    sides = {"left": [], "right": [], "top": [], "bottom": []}
    if dev.sides:                                             # an op-amp the caller gave by roles
        for p in dev.nets:
            sides[dev.sides[p][0]].append(p)
        sides["left"].sort(key=lambda p: dev.sides[p][1] != "-")     # the inverting input on top
        sides["right"].sort(key=lambda p: dev.sides[p][1] != "+")    # the output in phase with it beside it
        return sides
    if dev.type in ("hierarchical-symbol-vcvs", "hierarchical-symbol-vccs"):    # controlled source: control in, output out
        for p in dev.nets:
            sides["left" if p.startswith("c") else "right"].append(p)
        return sides
    for p in dev.nets:
        if BLOCK_OUT.match(p):
            sides["right"].append(p)
        elif SUPPLY_PIN.match(p):
            sides["top"].append(p)
        elif GROUND_PIN.match(p) or BIAS_PIN.match(p):
            sides["bottom"].append(p)
        else:
            sides["left"].append(p)
    if dev.type == "opamp" and len(sides["left"]) == 2:      # the inverting input is drawn on top
        sides["left"].sort(key=lambda p: 0 if INVERTING.search(p) else 1)
    if dev.type == "opamp" and len(sides["right"]) == 2:     # and the non-inverting output beside it
        sides["right"].sort(key=lambda p: 1 if INVERTING.search(p) else 0)
    return sides


def block_size(dev):
    """(half width, half height) of a block's box, in px."""
    if dev.sym is not None:
        x0, y0, x1, y1 = dev.sym.box
        return max(-x0, x1), max(-y0, y1)
    s = block_sides(dev)
    hw = max(40, 10 * max(len(s["top"]), len(s["bottom"])) + 20)
    hh = max(20, 10 * max(len(s["left"]), len(s["right"])) + 10)
    if _wide(dev, s):                                 # its top and bottom pins clear of the outputs' leads, 30 px apart
        n = max(len(s["top"]), len(s["bottom"]), 1)
        hw, hh = max(60, -(-(30 * (n - 1) + 20) * 10 // 8 // 10) * 10), max(hh, 100)
    return hw, hh


def _wide(dev, s):
    """True for an op-amp the caller gave by roles, or a fully differential one: its inputs
    stand 80 px apart and its two outputs 120: a load hanging from each stands clear of the
    other's image."""
    return dev.type == "opamp" and len(s["left"]) == 2 and (bool(dev.sides) or len(s["right"]) == 2)


def _spread(n):
    """n pin offsets 20 px apart, centred on 0 (on the 10 px grid for any n)."""
    return [int((i - (n - 1) / 2.0) * 20) for i in range(n)]


def _still(dev):
    """The orientation a built-in symbol's own drawing has: what a `turn` turns."""
    return {} if dev.kind == "blk" else {"upright": True, "gate": "left"} if dev.kind == "t" else {"upright": True}


def _ways(dev, o):
    """{pin: the way a wire leaves it}: what tells one orientation of a symbol from another."""
    return {p: v[2:] for p, v in pins(dev, o).items()}


def stand(dev, turn):
    """The orientation that is this `turn` of the symbol: the placer's own where it has it."""
    o = {"turn": tuple(turn)}
    ways = _ways(dev, o)
    if dev.kind == "t":
        o.update(upright=ways["d"][1] != 0, gate=_side(*ways["g"]), flip=ways["d"][0] < 0)
    elif dev.kind != "blk":
        o.update(upright=ways["a"][1] != 0, flip=sum(ways["a"]) > 0)
    own = {k: v for k, v in o.items() if k != "turn"}
    return own if dev.sym is None and _ways(dev, own) == ways else o


def turn_of(dev, o):
    """The `turn` an orientation is: the first that has its pins look the same ways."""
    if "turn" in o:
        return tuple(o["turn"])
    if dev.sym is not None:
        return dev.sym.block()[3] if dev.kind == "blk" else dev.sym.at(_pins(dev, o))[3]
    return next(n for n, _ in TURNS if _ways(dev, {"turn": n}) == _ways(dev, o))


def pins(dev, o):
    """{pin: (dx, dy, ex, ey)}: offset from the device origin and the way a wire leaves. A
    device with the caller's symbol (`dev.sym`) has the caller's pins, turned as the
    built-in ones are in this orientation."""
    if "turn" in o:
        m = _matrix(dev, o)
        at = _pins(dev, _still(dev)) if dev.sym is None else {p: v for p, v in dev.sym.block()[0].items() if p in dev.nets}
        return {p: apply(m, x, y) + apply(m, ex, ey) for p, (x, y, ex, ey) in at.items()}
    if dev.sym is None:
        return _pins(dev, o)
    if dev.kind == "blk":
        return {p: v for p, v in dev.sym.block()[0].items() if p in dev.nets}
    return dev.sym.at(_pins(dev, o))[0]


def _pins(dev, o):
    if dev.kind == "t":
        if o["upright"]:
            sx = 1 if o["gate"] == "left" else -1
            top, bot = ("d", "s") if dev.pol == "n" else ("s", "d")
            return {top: (10 * sx, -20, 0, -1), "g": (-20 * sx, 0, -sx, 0), bot: (10 * sx, 20, 0, 1)}
        sy = -1 if o["gate"] == "up" else 1
        left, right = ("d", "s") if o.get("flip") else ("s", "d")
        return {left: (-20, 0, -1, 0), "g": (0, 20 * sy, 0, sy), right: (20, 0, 1, 0)}
    if dev.kind == "blk":
        hw, hh = block_size(dev)
        s, out = block_sides(dev), {}
        wide = _wide(dev, s)
        for p, y in zip(s["left"], (-40, 40) if wide else _spread(len(s["left"]))):
            out[p] = (-hw, y, -1, 0)
        for p, y in zip(s["right"], (-60, 60) if wide and len(s["right"]) == 2 else _spread(len(s["right"]))):
            out[p] = (hw, y, 1, 0)
        for side, y, ey in (("top", -hh, -1), ("bottom", hh, 1)):        # a wide op-amp's from the left, where it is tall
            xs = [-hw + 10 + 30 * i for i in range(len(s[side]))] if wide else _spread(len(s[side]))
            for p, x in zip(s[side], xs):
                out[p] = (x, y, 0, ey)
        return out
    first, second = ("b", "a") if o.get("flip") else ("a", "b")
    if o["upright"]:
        return {first: (0, -20, 0, -1), second: (0, 20, 0, 1)}
    return {first: (-20, 0, -1, 0), second: (20, 0, 1, 0)}


def bodies(dev, o):
    """{pin: (dx, dy, ex, ey)} of the pins of a caller's symbol that nothing wires unless a hint says so: a
    transistor's body `b`, a resistor's."""
    if dev.sym is None:
        return {}
    m, at = _matrix(dev, o), dict(dev.sym.bare, **({"b": dev.sym.b} if dev.sym.b else {}))
    x0, y0, x1, y1 = dev.sym.box
    ways = {p: min(((x - x0, (-1, 0)), (x1 - x, (1, 0)), (y - y0, (0, -1)), (y1 - y, (0, 1))))[1] for p, (x, y) in at.items()}
    return {p: apply(m, *at[p]) + apply(m, *ways[p]) for p in at}


def body(dev, o):
    """(x0, y0, x1, y1): the closed box the symbol covers, as offsets from its origin."""
    if "turn" in o:
        return turn_box(_matrix(dev, o), body(dev, _still(dev)) if dev.sym is None else dev.sym.box)
    if dev.sym is not None:
        return dev.sym.block()[1] if dev.kind == "blk" else dev.sym.at(_pins(dev, o))[1]
    if dev.kind == "t":
        if o["upright"]:
            return (-20, -20, 10, 20) if o["gate"] == "left" else (-10, -20, 20, 20)
        return (-20, -20, 20, 0) if o["gate"] == "up" else (-20, 0, 20, 20)
    if dev.kind == "blk":
        hw, hh = block_size(dev)
        return (-hw, -hh, hw, hh)
    return (-10, -20, 10, 20) if o["upright"] else (-20, -10, 20, 10)


def _matrix(dev, o):
    """How this orientation turns the caller's symbol, or with a `turn` any symbol."""
    if "turn" in o:
        return dict(TURNS)[tuple(o["turn"])]
    return dev.sym.matrix({} if dev.kind == "blk" else _pins(dev, o))


def reach(dev, o):
    """(x0, y0, x1, y1): the box no other symbol may come into: the body, and with a caller's
    `clear` (the writing its own tool puts by the symbol: parameters, names) that too. Wires
    may cross the writing (`route` makes them pay for it); symbols stand clear of it."""
    b = body(dev, o)
    if dev.sym is None or dev.sym.clear is None:
        return b
    c = turn_box(_matrix(dev, o), dev.sym.clear)
    return (min(b[0], c[0]), min(b[1], c[1]), max(b[2], c[2]), max(b[3], c[3]))


def room(dev, gate=None):
    """(px, px): the clear space a caller's symbol asks for left and right of its column, more
    than the built-in 40 px: the difference both sides; with its writing (`clear`), for a
    transistor whose gate looks `gate`, what the symbol and writing take on each side (it
    stands 10 px off its column, its channel on the column)."""
    x0, y0, x1, y1 = dev.sym.outer
    more = [-(-max(0, max(-x0, x1, -y0, y1) - 20) // 10) * 10] * 2
    if dev.sym.clear is not None and dev.kind == "t" and gate in ("left", "right"):
        r, shift = reach(dev, {"upright": True, "gate": gate}), -10 if gate == "left" else 10
        more = [-(-max(0, -(r[0] + shift) - 20) // 10) * 10, -(-max(0, r[2] + shift - 20) // 10) * 10]
    return tuple(more)


def writing(dev, o):
    """The caller's `clear` as it stands in this orientation, or None."""
    if dev.sym is None or dev.sym.clear is None:
        return None
    return turn_box(_matrix(dev, o), dev.sym.clear)


def words(dev, o, alone=False):
    """[(x0, y0, x1, y1)]: the box of each text written by a device, to the letter; `alone`: only its name is."""
    if alone:                                          # a block of our own has its name inside
        return [plain_name(dev, o)[:4]] if dev.sym is not None or dev.kind != "blk" else []
    if dev.sym is not None and dev.sym.says:
        return [turn_box(_matrix(dev, o), b) for b in dev.sym.says]
    box = writing(dev, o) or label_box(dev, o)
    return [box] if box else []


def plain_name(v, o):
    """(x0, y0, x1, y1, [dx, dy, anchor]): the box, and the baseline point, of a device's name when it is all it writes."""
    dx, dy, anchor = label(v, o) or (0, body(v, o)[1] - 6, "middle")
    w = 6 * len(v.name)
    x0 = dx - {"start": 0, "middle": w // 2, "end": w}[anchor]
    return x0, dy - 9, x0 + w, dy + 2, [dx, dy, anchor]


def mark_box(kind, name, x, y, way, width=TEXT, ground=False, level=True):
    """The box a mark at (x, y) takes: a rail's sign, a port or a name that goes `way`, a name on a wire (`way` 0, 0; `level` or
    upright). A tool with letters of its own (`width`) draws a port with an arrow and turns a name that goes up or down; its
    marks grow with its letters, which are 9 of its units wide."""
    n, own, k, (ex, ey) = int(width * len(name)), width == TEXT, width / 9.0, way
    if kind == "sign" and ground:
        b = (-10, 0, 10, 14) if own else (-5 * k, 0, (8 + 6 * len(name)) * k, 18 * k)
    elif kind == "sign":
        half = max(8, 5 * len(name) // 2)
        b = (-half, -18, half, 0) if own else (-13 * k, -36 * k, max(10, 6 * len(name) - 12) * k, 0)
    elif not ex and not ey:
        b = ((-n // 2, -13, n // 2, -2) if level else (4, -6, 4 + n, 6)) if own else (-2 * k - n * 5 // 6, -16 * k, -2 * k, -k)
    elif own:
        b = [v - (x, y)[i % 2] for i, v in enumerate(text_box(x, y, ex, ey, name))]
    else:
        n += (22 if kind == "port" else 10) * k
        b = (min(0, ex * n), -9 * k, max(0, ex * n), 9 * k) if ex else (-9 * k, min(0, ey * n), 9 * k, max(0, ey * n))
    return (int(x + min(b[0], 0)), int(y + min(b[1], 0)), int(x + max(b[2], 0)), int(y + max(b[3], 0))) if any(way) else tuple(int(v + (x, y)[i % 2]) for i, v in enumerate(b))


def drawing(dev, o):
    """The caller's own drawing of the symbol (`shapes`) in this orientation, or None."""
    if dev.sym is None or not dev.sym.shapes:
        return None
    return turn_shapes(_matrix(dev, o), dev.sym.shapes)


def label(dev, o):
    """Where a device's name is written: (dx, dy, anchor) of the text's baseline point, or None
    for a block (its name is inside the box)."""
    if dev.kind == "blk":
        return None
    if dev.sym is not None:                     # beside the caller's box, on the side the built-in name stands
        x0, y0, x1, y1 = body(dev, o)
        dx, dy, anchor = _label(dev, o)
        return (x1 + 5, 4, anchor) if anchor == "start" else (x0 - 5, 4, anchor) if anchor == "end" else (0, y1 + 14 if dy > 0 else y0 - 6, anchor)
    return _label(dev, o)


def _label(dev, o):
    if dev.kind == "t":
        if o["upright"]:
            return (15, 4, "start") if o["gate"] == "left" else (-15, 4, "end")
        return (0, 14 if o["gate"] == "up" else -8, "middle")
    if o.get("under") and not o["upright"]:          # the image of a flat part below a level axis: its name under it
        return (0, 24, "middle")
    return (14, 4, "start") if o["upright"] else (0, -14, "middle")


NOTE = 5           # px of width a character of a caption takes (8 px text)


def texts(dev):
    """[(text, big)]: what is written by a device, first line first. Its name, then the caption
    the caller gave (`captions=`: values, sizes), small. A switch is written by its phase: the
    caption, else its clock nets, with its name small under it."""
    cap = list(dev.caption or ())
    if dev.kind == "sw" and (cap or dev.clock):
        return [(cap[0] if cap else "/".join(dev.clock), True)] + [(t, False) for t in cap[1:]] + [(dev.name, False)]
    return [(dev.name, True)] + [(t, False) for t in cap]


def label_lines(dev, o):
    """[(dx, dy, anchor, text, big)]: each line written by a device, its baseline point; none
    for a block. The lines run down from the name, or up to it where the name stands over a
    part that lies flat."""
    at = label(dev, o)
    if at is None:
        return []
    dx, dy, anchor = at
    lines = texts(dev)
    up = anchor == "middle" and dy < 0                     # over the part: the last line ends where the name stood
    y0 = dy - 10 * (len(lines) - 1) if up else dy
    return [(dx, y0 + 10 * i, anchor, t, big) for i, (t, big) in enumerate(lines)]


def label_box(dev, o, width=TEXT):
    """(x0, y0, x1, y1): the box the name and the caption take, as offsets from the device
    origin; None for a block."""
    lines = label_lines(dev, o)
    if not lines:
        return None
    dx, dy, anchor = lines[0][:3]
    w = max((width if big else NOTE) * len(t) for _, _, _, t, big in lines)
    x0 = dx if anchor == "start" else dx - w if anchor == "end" else dx - w // 2
    return (x0, dy - 10, x0 + w, lines[-1][1] + 2)


def text_box(x, y, ex, ey, name, width=TEXT):
    """(x0, y0, x1, y1) px: the box a net's name takes when written beyond (x, y) along (ex, ey), `width` a character."""
    w = int(width * len(name)) + 6
    if ex > 0:
        return (x + GRID, y - GRID, x + w, y + GRID)
    if ex < 0:
        return (x - w, y - GRID, x - GRID, y + GRID)
    if ey < 0:
        return (x - w // 2, y - 20, x + w // 2, y - GRID)
    return (x - w // 2, y + GRID, x + w // 2, y + 20)


def _side(dx, dy):
    if dx == 0 and dy == 0:
        return None
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


def stamp(schema, c, placement, bands=None):
    """Write `placement` {device name: (x, y, o)} into the schema's devices, in place.
    Pins take page coordinates; gate_side and source_dir are read off them the way the
    corpus's converter reads a hand drawing. `bands` {name: band of the page} is kept too."""
    names = {"d": "D", "g": "G", "s": "S"}
    for d, v in zip(schema["devices"], c.devs):
        x, y, o = placement[v.name]
        assert x % GRID == 0 and y % GRID == 0, (v.name, x, y)
        at = {p: (x + dx, y + dy) for p, (dx, dy, ex, ey) in pins(v, o).items()}
        if v.kind == "t":
            keys = names if d["type"] not in ("npn", "pnp") else {"d": "C", "g": "B", "s": "E"}
            d["terminals"] = {keys[p]: list(at[p]) for p in ("d", "g", "s")}
            if "B" in d["nets"] and d["type"] not in ("npn", "pnp"):
                bp = apply(_matrix(v, o), *v.sym.b) if v.sym is not None and v.sym.b else None
                d["terminals"]["B"] = [x + bp[0], y + bp[1]] if bp else [x, y]
            g, dr, sr = at["g"], at["d"], at["s"]
            d["gate_side"] = _side(g[0] - (dr[0] + sr[0]) / 2.0, g[1] - (dr[1] + sr[1]) / 2.0)
            d["source_dir"] = _side(sr[0] - dr[0], sr[1] - dr[1])
        elif v.kind == "blk":
            d["terminals"] = {k: list(at[k.lower()]) for k in d["nets"]}
        else:
            ka, kb = list(d["nets"])[:2]
            d["terminals"] = {ka: list(at["a"]), kb: list(at["b"])}
        if v.sym is not None:                  # the turn that puts the caller's symbol where the pins are
            d["rotation"], mirror = turn_of(v, o)
            d["mirror"] = "x" if mirror else "none"
        d["x"], d["y"] = x, y
        d["orient"], d["band"] = dict(o), (bands or {}).get(v.name, 0)
    return schema


def stamp_bare(schema):
    """Write each device's bare terminals (a resistor's body, a bipolar's substrate: never wired,
    only named) into its `terminals` and `nets`, where its symbol was turned to. After the gates:
    nothing is placed, routed or checked by them."""
    for d in schema["devices"]:
        d.pop("roles", None)
        nets, at = d.pop("bare", None) or {}, (d.get("symbol") or {}).get("bare") or {}
        for k, (x, y) in at.items():
            dx, dy = apply(dict(TURNS)[(d["rotation"], 1 if d["mirror"] == "x" else 0)], x, y)
            d["nets"][k], d["terminals"][k] = nets[k], [d["x"] + dx, d["y"] + dy]
