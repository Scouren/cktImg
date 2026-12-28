"""A placed form put into the drawing schema: symbols, wires, marks, names, and the notes round them.

    stamp(form, schema, c, edit)     devices, wires, markers, labels, junctions
    notes(schema, c, f, said)        the texts of the `note` lines, clear of all that is drawn
"""
import collections
from . import symbols
from .form import taps
from .gates import on, through

GRID, STEP = 10, 20                                    # px: the least between two places; a wire's lead, and between two wires


def level(f, kind, way, right=1):
    """The way a name goes from the end of its wire. A tool with letters of its own turns one that goes up or down; people write
    it level, beside the end."""
    return (right, 0) if kind == "name" and way[1] and f.text != symbols.TEXT else tuple(way)


def side(f, mark):
    """The way a mark's name goes from its point: away from its wire."""
    for run, (flat, members) in f.runs.items():
        if mark in members:
            rows = taps(f, run)
            way = -1 if mark in rows[0] else 1
            return (way, 0) if flat else level(f, f.marks[mark], (0, way))
    return f.look.get(mark, (-1, 0))


def room(f, kind, net, x, y, way):
    """The box a mark of the form takes (`symbols.mark_box`)."""
    return symbols.mark_box(kind, net, x, y, way, f.text, net in f.grounds)


def stub(f, p):
    """(length, box): the short wire at a pin that carries its own mark, and the box of that mark. A rail's sign a hint asks
    for sits on the pin."""
    d, dx, dy, ex, ey = f.pins[p]
    kind, net = f.said[p], f.nets[p]
    if p in f.look:
        return 0, room(f, kind, net, dx, dy, f.look[p])
    long = STEP
    if kind == "sign" and ey == (1 if net in f.grounds else -1):
        long = 0 if p in f.snug else GRID
    return long, room(f, kind, net, dx + long * ex, dy + long * ey, level(f, kind, (ex, ey), 1 if dx >= 0 else -1))


def segments(f, run):
    """[[[x, y], [x, y]]]: the pieces of a run and of its legs, each ending wherever something joins it."""
    level, members = f.runs[run]
    n = 0 if level else 1
    at, ends = f.at[run][1 - n], sorted({f.place(m, n) for m in members})
    point = lambda along, across: [along, across] if level else [across, along]
    out = [[point(a, at), point(b, at)] for a, b in zip(ends, ends[1:])]
    for m in sorted(members):
        if m in f.pins and f.place(m, 1 - n) != at:
            out.append([list(f.spot(m)), point(f.place(m, n), at)])
    return out


def hide(schema, c, hidden):
    """What a `hide` line hides: a body pin, all a device writes but its name."""
    for d, v in zip(schema["devices"], c.devs):
        d["hidden"] = [what for key, what in (("b", "B"), ("text", "text")) if "%s.%s" % (v.name.lower(), key) in hidden]
        if not d["hidden"]:
            del d["hidden"]
        elif "text" in d["hidden"]:
            v.caption = []
            d.pop("caption", None)
            d["name_at"] = symbols.plain_name(v, d["orient"])[4]


def stamp(f, schema, c, asked=(), hidden=()):
    """Write a placed form into the drawing schema: devices, wires, markers, labels, junctions. What a hint `asked` for
    is marked `hint`: a tool that writes a rail's name where the figure has a sign can tell."""
    placement = {v.name: (*f.at[v.name.lower()], symbols.stand(v, f.turn[v.name.lower()])) for v in c.devs}
    symbols.stamp(schema, c, placement)
    hide(schema, c, hidden)
    schema.update(wires=[], markers=[], labels=[], junctions=[])
    schema.update({"asides": {n: [*f.at[n], *wh] for n, wh in f.blocks.items()}} if f.blocks else {})
    for p, kind in sorted(f.said.items()):
        x, y = f.spot(p)
        ex, ey = f.pins[p][3:]
        way, (long, _) = list(f.look.get(p) or level(f, kind, (ex, ey), 1 if f.pins[p][1] >= 0 else -1)), stub(f, p)
        if long:
            schema["wires"].append({"net": f.nets[p], "segments": [[[x, y], [x + long * ex, y + long * ey]]]})
        _mark(schema, c, kind, f.nets[p], [x + long * ex, y + long * ey], way, p in asked, not long)
    for m, kind in sorted(f.marks.items()):
        loose = not any(m in ms for _, ms in f.runs.values())
        _mark(schema, c, kind, f.net(m[1:]), list(f.at[m]), list(side(f, m)), m in asked, loose)
    schema["wires"] += [{"net": f.nets[d + ".g"], "segments": [[list(f.spot(d + ".g")), list(f.spot(d + ".x"))]]} for pair in f.cross for d in pair]
    arms = collections.defaultdict(set)                # the ways wires leave a point: a dot where there are three
    for run in f.runs:
        segs = segments(f, run)
        schema["wires"].append({"net": f.net(run), "segments": segs})
        for a, b in segs:
            way = [(v > u) - (v < u) for u, v in zip(a, b)]
            if any(way):
                arms[(f.net(run), *a)].add(tuple(way))
                arms[(f.net(run), *b)].add((-way[0], -way[1]))
    for run, kind in f.tags.items():
        tag(schema, c, f, f.net(run), segments(f, run), kind)
    schema["junctions"] = sorted([x, y] for (_, x, y), ways in arms.items() if len(ways) > 2)


def noted(f):
    """[(x0, y0, x1, y1)]: the notes that stand over or under something."""
    return [(*f.at[n], f.at[n][0] + w, f.at[n][1] + h) for n, (_, _, w, h) in f.heads.items() if n in f.at]


def tag(schema, c, f, net, segs, kind="name"):
    """Write the name of a net on its wire, at a clear spot of these pieces."""
    box = lambda x, y, level: symbols.mark_box(kind, net, x, y, (0, 0), f.text, level=level)
    flat = lambda x, y: any(a[1] == b[1] == y and min(a[0], b[0]) <= x <= max(a[0], b[0]) for w in schema["wires"] if w["net"] in f.names for a, b in w["segments"])
    taken = written(schema, c, f) + noted(f) + [symbols.mark_box("name", l["net"], *l["at"], (0, 0), f.text, level=flat(*l["at"])) for l in schema["labels"] if l.get("side") == [0, 0]]
    _mark(schema, c, kind, net, _bare_spot(schema, net, segs, box, taken)[0], [0, 0])


def _bare_spot(schema, net, segs, box, taken):
    """(point, on a level piece): where a wire's name goes: near the middle of a long piece, over no writing and no symbol, and
    where no wire runs through it: there it would be another's name too."""
    others = [s for w in schema["wires"] if w["net"] != net for s in w["segments"]]
    best = None
    for a, b in sorted(segs, key=lambda q: -abs(q[0][0] - q[1][0]) - abs(q[0][1] - q[1][1])):
        n = max(abs(b[0] - a[0]), abs(b[1] - a[1])) // GRID
        for i in sorted(range(n + 1), key=lambda i: abs(2 * i - n)):
            x, y = (a[0] + (b[0] - a[0]) * i // n, a[1] + (b[1] - a[1]) * i // n) if n else a
            b_ = box(x, y, a[1] == b[1])
            hit = (any(on((x, y), s) for s in others), sum(meets(b_, t) for t in taken) + sum(through(*s, b_) for w in schema["wires"] for s in w["segments"]))
            if best is None or hit < best[0]:
                best = hit, [x, y], a[1] == b[1]
            if hit == (False, 0):
                return best[1:]
    return best[1:]


def meets(a, b):
    """True when two boxes share more than an edge."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def written(schema, c, f):
    """[(x0, y0, x1, y1)]: all symbols and all writing on the page but the names on wires."""
    out = [(x, y, x + w, y + h) for x, y, w, h in schema.get("asides", {}).values()]
    for d, v in zip(schema["devices"], c.devs):
        boxes = [symbols.body(v, d["orient"]), *symbols.words(v, d["orient"], "text" in d.get("hidden", ()))]
        out += [(d["x"] + b[0], d["y"] + b[1], d["x"] + b[2], d["y"] + b[3]) for b in boxes]
    return out + [room(f, "port" if m.get("kind") == "port" else "sign" if m in schema["markers"] else "name", m["net"], *m["at"], m.get("side") or (0, 1))
                  for m in schema["markers"] + schema["labels"] if m.get("side") != [0, 0]]


def _mark(schema, c, kind, net, at, way, hint=False, loose=False):
    more = {**({"hint": True} if hint else {}), **({"loose": True} if loose else {})}
    if kind == "sign":
        ground = net in c.ground
        schema["markers"].append({"kind": "ground" if ground else "supply", "type": "ground" if ground else "vdd-port",
                                  "name": net, "direction": None, "at": at, "net": net, **more})
    elif kind == "port":
        schema["markers"].append({"kind": "port", "type": "port", "name": net, "direction": "passive", "at": at, "net": net, "side": way, **more})
    else:
        schema["labels"].append({"net": net, "name": net, "at": at, "side": way, **more})


def spread(words, kind):
    """(width, height) of a note, its lines split at a written `\\n`."""
    lines, size = words.split("\\n"), symbols.LETTERS[kind]
    return int(size * 0.6 * max(map(len, lines))), int(size * 1.4) * len(lines)


def notes(schema, c, f, said):
    """Write the notes: those over or under things where the form has them, a title over the whole page. `said`
    [(things, text, kind, line)]."""
    schema["notes"], tops = [], [min(a[1], b[1]) for w in schema["wires"] for a, b in w["segments"]] + [b[1] for b in written(schema, c, f)]
    left = min([min(a[0], b[0]) for w in schema["wires"] for a, b in w["segments"]] + [b[0] for b in written(schema, c, f)])
    tops += [f.at["note %d" % i][1] for i, (things, *_) in enumerate(said) if things]
    for i, (things, words, kind, _) in enumerate(said):
        at = list(f.at["note %d" % i]) if things else [left, min(tops) - spread(words, kind)[1] - 5 * GRID]
        tops += [] if things else [at[1]]
        schema["notes"].append({"text": words.replace("\\n", "\n"), "kind": kind, "at": at})
