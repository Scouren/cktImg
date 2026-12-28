"""SVG out of a drawing.

    render_svg(schema, c) -> str

Draws what the schema holds and decides nothing: device symbols at their pins, wires,
junction dots, rail symbols, ports and names. A symbol is a list of strokes in its own
frame: ("L", x0, y0, x1, y1), ("C", cx, cy, r, filled), ("P", [points], closed, filled),
("T", x, y, text, anchor); "t" a small pin name, "b" a small badge, "n" a small caption line.
"""
from . import symbols
from .custom import TURNS, apply

BADGES = ("rvt", "lvt", "hvt", "slvt", "sram", "thick_ox", "finfet")     # the tags that get a badge
STROKE = 'stroke="#111" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"'


def _built_in(v, o):
    """The tool's own symbol; under a `turn`, as it is drawn upright and then turned, its names left level."""
    draw = _transistor if v.kind == "t" else _block if v.kind == "blk" else _two_pin
    if "turn" not in o:
        return draw(v, o)
    m, own = dict(TURNS)[tuple(o["turn"])], [t for t, _ in symbols.texts(v)]
    shape = [s for s in draw(v, symbols._still(v)) if v.kind == "blk" or not (s[0] in "Tn" and s[3] in own)]
    return _map(shape, lambda x, y: apply(m, x, y)) + ([] if v.kind == "blk" else _label(v, o))


def _transistor(v, o):
    bjt = v.type in ("npn", "pnp")
    p = v.pol == "p"
    if o["upright"]:
        if bjt:
            s = [("L", -20, 0, -5, 0), ("L", -5, -10, -5, 10), ("L", -5, -4, 10, -14), ("L", 10, -14, 10, -20),
                 ("L", -5, 4, 10, 14), ("L", 10, 14, 10, 20)]
            s.append(("P", [(1, -12), (6, -11.3), (3, -7)], True, True) if p else ("P", [(9, 13.3), (4, 13.5), (7, 9)], True, True))
        else:
            s = [("L", -8, -10, -8, 10), ("L", -3, -12, -3, 12), ("L", -3, -8, 10, -8), ("L", 10, -8, 10, -20),
                 ("L", -3, 8, 10, 8), ("L", 10, 8, 10, 20)]
            s += [("L", -20, 0, -14, 0), ("C", -11, 0, 2.6, False)] if p else [("L", -20, 0, -8, 0)]
            s.append(("P", [(7, -11), (2, -8), (7, -5)], True, True) if p else ("P", [(2, 5), (7, 8), (2, 11)], True, True))
        if o["gate"] == "right":
            s = _map(s, lambda x, y: (-x, y))
        return s + _label(v, o)
    s = [("L", -10, -12, 10, -12), ("L", -12, -7, 12, -7), ("L", -8, -7, -8, 0), ("L", -8, 0, -20, 0),
         ("L", 8, -7, 8, 0), ("L", 8, 0, 20, 0)]
    s += [("L", 0, -20, 0, -17.5), ("C", 0, -15, 2.5, False)] if p else [("L", 0, -20, 0, -12)]
    if o["gate"] == "down":
        s = _map(s, lambda x, y: (x, -y))
    return s + _label(v, o)


def _drawn(v, o, shapes):
    """The caller's own drawing of its symbol (`shapes`), then its name as the built-in one's is written."""
    s = []
    for sh in shapes:
        if sh["kind"] == "line":
            s.append(("P", [tuple(p) for p in sh["points"]], False, bool(sh.get("filled"))))
        elif sh["kind"] == "polygon":
            s.append(("P", [tuple(p) for p in sh["points"]], True, bool(sh.get("filled"))))
        elif sh["kind"] == "circle":
            s.append(("C", sh["at"][0], sh["at"][1], sh["r"], bool(sh.get("filled"))))
        else:
            s.append(("S", sh["at"][0], sh["at"][1], sh["text"], sh.get("anchor", "start"), max(4, round(sh.get("size", 6) / 0.7))))
    if v.kind == "blk":
        x0, y0, x1, y1 = symbols.body(v, o)
        return s + [("T", (x0 + x1) / 2.0, (y0 + y1) / 2.0 + 4, v.name, "middle")]
    return s + _label(v, o)


def _custom(v, o):
    """The caller's symbol is pins and a box, nothing more: the box, a stub from a pin that lies
    outside it, the name, and the name of each pin of a block or a transistor. When the caller
    gave its drawing (`shapes`), that is drawn instead."""
    shapes = symbols.drawing(v, o)
    if shapes:
        return _drawn(v, o, shapes)
    x0, y0, x1, y1 = symbols.body(v, o)
    s = [("P", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True, False)]
    for p, (x, y, ex, ey) in symbols.pins(v, o).items():
        s.append(("L", x, y, min(max(x, x0), x1), min(max(y, y0), y1)))
        if v.kind == "blk" or v.kind == "t":
            s.append(("t", x - ex * 4, y + 3 - ey * 5, p, "middle" if ey else "start" if ex < 0 else "end"))
    return s + ([("T", (x0 + x1) / 2.0, (y0 + y1) / 2.0 + 4, v.name, "middle")] if v.kind == "blk" else _label(v, o))


def _badge(v, o, tags):
    """The text badge for the vocabulary tags of a device, near its name."""
    lines = symbols.label_lines(v, o)
    x0, y0 = symbols.body(v, o)[:2]
    dx, dy, anchor = lines[-1][:3] if lines else (x0 + 3, y0 + 1, "start")
    return ("b", dx, dy + 9, " ".join(tags), anchor)


def _label(v, o):
    """The name and the caption (`symbols.label_lines`): the first line in the name's size, the rest small."""
    return [("T" if big else "n", dx, dy, t, anchor) for dx, dy, anchor, t, big in symbols.label_lines(v, o)]


def _two_pin(v, o):
    k = v.kind
    if k == "r":
        s = [("L", 0, -20, 0, -12), ("P", [(0, -12), (5, -9), (-5, -3), (5, 3), (-5, 9), (0, 12)], False, False), ("L", 0, 12, 0, 20)]
    elif k == "c":
        s = [("L", 0, -20, 0, -3), ("L", -8, -3, 8, -3), ("L", -8, 3, 8, 3), ("L", 0, 3, 0, 20)]
    elif k == "l":
        bumps = []
        for i in range(3):
            y = -12 + 8 * i
            bumps += [(0, y), (4, y + 1.5), (5.5, y + 4), (4, y + 6.5), (0, y + 8)]
        s = [("L", 0, -20, 0, -12), ("P", bumps, False, False), ("L", 0, 12, 0, 20)]
    elif k == "d":
        s = [("L", 0, -20, 0, -6), ("P", [(-7, -6), (7, -6), (0, 6)], True, False), ("L", -7, 6, 7, 6), ("L", 0, 6, 0, 20)]
    elif k == "sw":
        s = [("L", 0, -20, 0, -8), ("C", 0, -8, 2, False), ("C", 0, 8, 2, False), ("L", 0, 20, 0, 8), ("L", 0, 8, 8, -6)]
    else:
        controlled = v.type in ("vcvs", "vccs", "cccs", "ccvs")
        s = [("L", 0, -20, 0, -11), ("L", 0, 11, 0, 20)]
        s.append(("P", [(0, -11), (9, 0), (0, 11), (-9, 0)], True, False) if controlled else ("C", 0, 0, 11, False))
        if k == "i":
            s += [("L", 0, -6, 0, 6), ("P", [(-3, 2), (0, 7), (3, 2)], True, True)]
        else:
            s += [("L", -3, -5, 3, -5), ("L", 0, -8, 0, -2), ("L", -3, 5, 3, 5)]
    if o.get("flip"):
        s = _map(s, lambda x, y: (x, -y))
    if not o["upright"]:
        s = _map(s, lambda x, y: (y, x))
    return s + _label(v, o)


def _block(v, o):
    hw, hh = symbols.block_size(v)
    pins = symbols.pins(v, o)
    if v.type == "opamp":
        s = [("P", [(-hw, -hh), (-hw, hh), (hw, 0)], True, False)]
        sides = symbols.block_sides(v)
        for p, (x, y, ex, ey) in pins.items():
            side = "left" if ex < 0 else "right" if ex > 0 else "top" if ey < 0 else "bottom"
            sign = v.sides[p][1] if v.sides else ("-" if symbols.INVERTING.search(p) else "+") if ex and len(sides[side]) == 2 else ""
            if ex < 0 and sign:
                s.append(("T", x + 8, y + 4, "−" if sign == "-" else "+", "middle"))
            elif ex > 0 and y:                        # a second output leaves the slope, a lead to its pin
                edge = hw - 2.0 * hw * abs(y) / hh
                s.append(("L", edge, y, x, y))
                if sign:
                    s.append(("t", edge - 6, y + (9 if y > 0 else -3), "−" if sign == "-" else "+", "middle"))
            if ey:
                edge = hh * (1 - (x + hw) / float(2 * hw)) * (1 if ey > 0 else -1)
                s.append(("L", x, y, x, edge))
                if v.sides and v.net(p) != p:         # a supply, a bias, a control on a net of another name: its pin is named, inside
                    s.append(("t", x, edge - ey * 4 + (6 if ey < 0 else 0), p, "middle"))
        return s + [("T", -hw + 22, 4, v.name, "start")]
    cap = [t for t, big in symbols.texts(v)[1:]]         # a caption (a gain, a value): small, under the name
    s = [("P", [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)], True, False), ("T", 0, 4 - 6 * len(cap), v.name, "middle")]
    s += [("t", 0, 10 * i + 12 - 6 * len(cap) + 4, t, "middle") for i, t in enumerate(cap)]
    for p, (x, y, ex, ey) in pins.items():
        if ex:
            s.append(("t", x - ex * 4, y + 3, p, "start" if ex < 0 else "end"))
        else:
            s.append(("t", x, y - ey * 5 + 3, p, "middle"))
    return s


def _map(shape, f):
    out = []
    for s in shape:
        if s[0] == "L":
            out.append(("L",) + f(s[1], s[2]) + f(s[3], s[4]))
        elif s[0] == "C":
            out.append(("C",) + f(s[1], s[2]) + s[3:])
        elif s[0] == "P":
            out.append(("P", [f(x, y) for x, y in s[1]]) + s[2:])
        else:
            out.append((s[0],) + f(s[1], s[2]) + s[3:])
    return out


def _emit(shape, x, y, out):
    for s in shape:
        if s[0] == "L":
            out.append('<line x1="%g" y1="%g" x2="%g" y2="%g"/>' % (x + s[1], y + s[2], x + s[3], y + s[4]))
        elif s[0] == "C":
            out.append('<circle cx="%g" cy="%g" r="%g"%s/>' % (x + s[1], y + s[2], s[3], ' fill="#111"' if s[4] else ""))
        elif s[0] == "P":
            pts = " ".join("%g,%g" % (x + px, y + py) for px, py in s[1])
            out.append('<%s points="%s"%s/>' % ("polygon" if s[2] else "polyline", pts, ' fill="#111"' if s[3] else ""))
        elif s[0] == "S":                             # a caller's text, in its own size
            out.append('<text x="%g" y="%g" text-anchor="%s" font-size="%d" stroke="none" fill="#111" font-family="Helvetica,Arial,sans-serif">%s</text>'
                       % (x + s[1], y + s[2], s[4], s[5], _esc(s[3])))
        else:
            size = 11 if s[0] == "T" else 8
            extra = ' font-style="italic"' if s[0] == "T" else ' class="badge" fill-opacity="0.7"' if s[0] == "b" else ' class="note"' if s[0] == "n" else ""
            out.append('<text x="%g" y="%g" text-anchor="%s" font-size="%d" stroke="none" fill="#111" font-family="Helvetica,Arial,sans-serif"%s>%s</text>'
                       % (x + s[1], y + s[2], s[4], size, extra, _esc(s[3])))


def _esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _marker(m, out, negative=()):
    x, y = m["at"]
    if m["kind"] == "ground" and m["net"] in negative:     # a negative supply: a bar with its name under it
        _emit([("L", 0, 0, 0, 5), ("L", -8, 5, 8, 5), ("t", 0, 14, m["name"], "middle")], x, y, out)
    elif m["kind"] == "ground":
        _emit([("L", 0, 0, 0, 5), ("L", -8, 5, 8, 5), ("L", -5, 9, 5, 9), ("L", -2, 13, 2, 13)], x, y, out)
    elif m["kind"] == "supply":
        _emit([("L", 0, 0, 0, -5), ("L", -8, -5, 8, -5), ("t", 0, -9, m["name"], "middle")], x, y, out)
    else:
        out.append('<circle cx="%g" cy="%g" r="3" fill="#fff"/>' % (x, y))
        _name(m["name"], x, y, m.get("side", [-1, 0]), out)


def _name(name, x, y, side, out, wires=()):
    ex, ey = side
    if not ex and not ey:                             # on a wire: over a level one, beside an upright one
        level = any(a[1] == b[1] == y and min(a[0], b[0]) <= x <= max(a[0], b[0]) for w in wires for a, b in w["segments"])
        _emit([("T", 0, -4, name, "middle") if level else ("T", 5, 4, name, "start")], x, y, out)
    elif ex:
        _emit([("T", ex * 7, 4, name, "start" if ex > 0 else "end")], x, y, out)
    else:
        _emit([("T", 0, -7 if ey < 0 else 16, name, "middle")], x, y, out)


def render_svg(schema, c=None, negative=()):
    """-> the drawing as an SVG document. `c`, the `Ckt` of the schema, is read from it when not given
    (the schema `place` returns is all a caller keeps). A ground net in `negative` (a negative
    supply, -VSS) is drawn as a bar with its name instead of the ground symbol."""
    if c is None:
        from .circuit import Ckt
        c = Ckt(schema)
    body, xs, ys = [], [], []
    for b in schema.get("boxes", ()):                 # a stage that stands alone, in its labelled box
        x0, y0, x1, y1 = b["box"]
        body.append('<rect x="%g" y="%g" width="%g" height="%g" stroke-dasharray="6 4" stroke-width="1"/>' % (x0, y0, x1 - x0, y1 - y0))
        _emit([("T", 2, 13, b["name"], "start")], x0, y1, body)     # under the box: the rails run over it
        xs += [x0, x1]
        ys += [y0, y1 + 16]
    for w in schema["wires"]:
        for (x0, y0), (x1, y1) in w["segments"]:
            body.append('<line x1="%g" y1="%g" x2="%g" y2="%g"/>' % (x0, y0, x1, y1))
    for d, v in zip(schema["devices"], c.devs):
        o = d["orient"]
        shape = _custom(v, o) if v.sym is not None else _built_in(v, o)
        tags = [t for t in d.get("tags", ()) if t in BADGES]
        if tags:
            shape = shape + [_badge(v, o, tags)]
        _emit(shape, d["x"], d["y"], body)
    for n in schema.get("notes", ()):
        size, colour = {"title": (24, "#111"), "heading": (14, "#a33"), "remark": (8, "#555")}[n["kind"]]
        for i, line in enumerate(n["text"].split("\n")):
            body.append('<text x="%g" y="%g" font-size="%d" stroke="none" fill="%s" font-family="Helvetica,Arial,sans-serif">%s</text>'
                        % (n["at"][0], n["at"][1] + size * (1 + 1.4 * i), size, colour, _esc(line)))
        xs += [n["at"][0], n["at"][0] + size * 0.6 * max(map(len, n["text"].split("\n")))]
        ys += [n["at"][1], n["at"][1] + size * 1.4 * n["text"].count("\n") + size]
    for x, y in schema["junctions"]:
        body.append('<circle cx="%g" cy="%g" r="2.6" fill="#111"/>' % (x, y))
    for m in schema["markers"]:
        _marker(m, body, negative)
    for l in schema["labels"]:
        _name(l["name"], l["at"][0], l["at"][1], l.get("side", [0, -1]), body, schema["wires"])
    xs += [p[0] for d in schema["devices"] for p in d["terminals"].values()] + [m["at"][0] for m in schema["markers"]] + [l["at"][0] for l in schema["labels"]]
    ys += [p[1] for d in schema["devices"] for p in d["terminals"].values()] + [m["at"][1] for m in schema["markers"]] + [l["at"][1] for l in schema["labels"]]
    for w in schema["wires"]:
        for a, b in w["segments"]:
            xs += [a[0], b[0]]
            ys += [a[1], b[1]]
    x0, y0 = min(xs, default=0) - 70, min(ys, default=0) - 50
    x1, y1 = max(xs, default=0) + 70, max(ys, default=0) + 50
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%g %g %g %g" width="%g" height="%g">\n'
            '<rect x="%g" y="%g" width="%g" height="%g" fill="#fff"/>\n<g %s>\n%s\n</g>\n</svg>\n'
            % (x0, y0, x1 - x0, y1 - y0, x1 - x0, y1 - y0, x0, y0, x1 - x0, y1 - y0, STROKE, "\n".join(body)))
