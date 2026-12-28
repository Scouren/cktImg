"""Hints on a drawing: the plain one is read as a `Form`, the hints replace what they name, `settle` finds the
places, and the router joins what no hint speaks of.

    arrange(schema, c, k, hints) -> Read      schema is drawn anew
    read(schema)                 -> Form      a finished drawing

What no hint names keeps its order, its turn and its way of wiring from the plain drawing, and gives way
where it goes against a hint: a hint is a local edit.
"""
import collections
import copy
import re
from . import form, gates, hints as H, route as R, short, symbols, truth
from .circuit import Ckt
from .maze import CELL, Maze
from .lines import write
from .ink import GRID, hide, level, noted, notes, segments, spread, stamp, tag
from .room import beside, in_the_way
from .settle import WIDE, settle


AGAIN = 6                                              # goes at a drawing whose kept wires meet others
OVER = 60                                              # what a wire pays a cell to run through writing: as good as any way round


class Read:
    """What became of the hints. before, after: the forms of the plain drawing and of this one; refused [(hint, why)];
    bent [(pin, run)]; routed {net}: joined by the router; named [run]: lines that got their name because their net is
    drawn in pieces; tight [(thing, thing)]; hints: the core ones, those the shorthands stand for last;
    unboxed {stage}; own [line]: what of the drawing no hint asks for, as the lines that would say it."""
    __slots__ = ("before", "after", "refused", "bent", "routed", "named", "tight", "hints", "unboxed", "own")


def draft(f, named):
    """The orders of a placed form, the nearest first: what holds where no hint says otherwise. The lines of the nets
    `named` are the hints'."""
    out = []
    for axis in (0, 1):
        at = sorted((f.place(t, axis), t) for t, v in f.at.items() if v[axis] is not None and not (t in f.runs and f.net(t) in named))
        out += [(b[0] - a[0], axis, a[1], b[1]) for i, a in enumerate(at) for b in at[i + 1:]]
    for run in (r for r in f.runs if f.net(r) not in named):       # what hangs on a line, one after the other
        rows, axis = form.taps(f, run), 0 if f.runs[run][0] else 1
        out += [(f.place(b[0], axis) - f.place(a[0], axis), axis, a[0], b[0]) for a, b in zip(rows, rows[1:])]
        out += [(0, axis, a, b) for row in rows for a, b in zip(row, row[1:])]
    low = [(1, t, b, False, None) for b in f.blocks for t in f.devs] + [(1, a, b, False, None) for a, b in zip(list(f.blocks), list(f.blocks)[1:])]
    first = min(f.devs, key=lambda d: f.at[d][0])      # the caller's texts: under it all, at the left
    return [(axis, a, b, d == 0, None) for d, axis, a, b in sorted(out)] + low + [(0, first, b, True, None) for b in f.blocks]


def arrange(schema, c, k, hints):
    """Draw the schema again as the hints have it. -> Read"""
    plain, had = copy.deepcopy({key: schema[key] for key in schema if key != "devices"}), {t for _, t in gates.written({**schema, "asides": {}}, c)}
    where = [(d["x"], d["y"], d["orient"]) for d in schema["devices"]]
    e = _edit(form.read(schema, c), c, k, hints)
    if not {h.of or h.text for h in e.hints if h.verb not in ("note", "hide")} - {t for t, _ in e.notes}:
        return _as_it_stands(schema, c, e)

    def afresh():
        schema.update(copy.deepcopy(plain))
        symbols.stamp(schema, c, {v.name: at for v, at in zip(c.devs, where)}, {d["name"]: d.get("band", 0) for d in schema["devices"]})

    def faults():
        now = Ckt(schema)
        return len(gates.check(schema, now)), sum(t not in had for _, t in gates.written(schema, now))
    got = _goes(schema, c, k, hints, afresh, False)
    bad = faults() if got.tight else (0, 0)
    if any(bad):                                       # something found no room: look longer, for a better one only
        first = copy.deepcopy(schema)
        afresh()
        other = _goes(schema, c, k, hints, afresh, True)
        if faults() < bad:
            return other
        schema.clear()
        schema.update(first)
    return got


def _goes(schema, c, k, hints, afresh, search):
    """A wire of the plain drawing that ends up in the way of another is routed afresh, and so on, until it fits. -> Read"""
    loose, looks, lone, apart = set(), {}, set(), set()
    for more in reversed(range(AGAIN)):
        got, kept, turned, unreached = _arrange(schema, c, k, hints, loose, looks, lone, apart, search)
        now = Ckt(schema)
        met, broken = _met(schema, now)
        met, broken, crowded = met & kept - loose, broken - apart, unreached - lone and gates.written(schema, now)
        if not more or not met and not broken and not crowded and turned.keys() <= looks.keys():
            break
        lone |= unreached if crowded else set()
        loose |= met | {got.before.nets[p] for p in lone}
        apart |= broken
        looks = {**turned, **looks}                    # turned once: twice would go on for ever
        afresh()
    return got


def _edit(before, c, k, hints):
    """The hints on a copy of the plain drawing's form."""
    f = copy.deepcopy(before, {id(c): c, **{id(v): v for v in c.devs}})
    stages = {s: [v.name.lower() for v in k.view.devs_of(s)] for s in k.view.k.stages}
    return H.edit(f, copy.deepcopy(hints), c, stages, [m for m in k.view.k.matches if all(n in stages for n in m)], short.expand)


def _as_it_stands(schema, c, e):
    """The hints say nothing about places: every point stays. Notes go where there is room, the caller's texts under the page. -> Read"""
    got, sizes = Read(), {n: b[-2:] for n, b in schema.pop("asides", {}).items()}
    hide(schema, c, e.hidden)
    got.before = got.after = f = form.read(schema, c)
    got.refused, got.hints, got.unboxed = list(e.notes), e.hints, {h[:-4] for h in e.hidden if h.endswith(".box")}
    got.bent, got.tight, got.named, got.routed, got.own = [], [], [], set(), write(f)
    texts, bodies = gates.texts(schema, c)
    boxes = [b for _, b in bodies] + [b for *_, b in texts] + [(*map(min, zip(p, q)), *map(max, zip(p, q))) for w in schema["wires"] for p, q in w["segments"]]
    of = lambda t: [b for who, b in bodies if who.lower() == t] + [b for who, what, b in texts if who.lower() == t or t[0] == "@" and what in ("the name " + t[1:], "the sign " + t[1:])]
    f, said = copy.copy(f), []
    f.at = dict(f.at)                                  # the notes' places are no part of the drawing read back
    for things, words, kind, line in e.words:
        mine = [b for t in things for b in of(t)]
        if things and not mine:
            got.refused.append((line, "%s is not in the drawing" % things[0]))
            continue
        if things:
            size = spread(words, kind)
            own = [b for who, b in bodies if who.lower() in things]
            rest = {who: b for who, b in bodies if who.lower() not in things}
            x, y, near = beside(mine, boxes, kind, size, lambda box: own and truth.astray(kind, box, own, rest))
            boxes.append((x, y, x + size[0], y + size[1]))
            f.at["note %d" % len(said)] = [x, y]
            got.refused += [] if near else [(line, "only there: nothing moves for a note alone, and it has no clear place nearer; a hint about places opens one")]
        said.append((things, words, kind, line))
    if said:
        notes(schema, c, f, said)
        got.refused += truth.notes(f, schema, said)
    left, y = min(b[0] for b in boxes), max(b[3] for b in boxes) + 4 * GRID
    for n, (w, h) in sizes.items():
        schema.setdefault("asides", {})[n] = [left, y, w, h]
        y += h + 2 * GRID
    return got


def _met(schema, c):
    """({net}: a wire of it is joined to another net, or enters a symbol; {net}: it is drawn in pieces that nothing joins)"""
    said = [text for gate, text in gates.check(schema, c) if gate in ("lvs", "pierce")]
    return {n for text in said for m in [re.match(r"short: nets (.*) are joined|a wire of net (.*) enters", text)] if m for n in (m[1] or m[2]).split(" and ")}, {m[1] for text in said for m in [re.match(r"open: net (.*) is drawn in", text)] if m}


def _arrange(schema, c, k, hints, loose, looks, lone, apart, search):
    """One go: `loose` nets are routed afresh; `looks` {mark: the way its name goes}, `lone` {pin the router cannot reach: it carries
    its net's name} and `apart` {net the router leaves in pieces: each carries its name} are known from the last. -> (Read, the nets kept from the plain drawing, the marks whose name the router had to
    turn, the pins it named)"""
    got = Read()
    got.before = form.read(schema, c)
    e = _edit(got.before, c, k, hints)
    f = e.form
    kept = {f.net(r) for r in f.runs} - set(e.named)
    turned = {f.nets[p] for p in f.nets if f.pins[p][3:] != got.before.pins.get(p, f.pins[p])[3:]}
    for p in sorted(lone - set(f.said)):
        net, mine = f.nets[p], {"@" + f.nets[p]} & set(f.marks) - e.mine
        if mine and list(f.nets.values()).count(net) == 1:      # its only pin: the port stands at it
            port = mine.pop()
            del f.marks[port]
            e.open.pop(net, None)
            f.runs = {r: (level, ms - {port}) for r, (level, ms) in f.runs.items()}
        f.said[p] = f.kind("@" + net) if not any(f.net(m[1:]) == net for m in f.marks) else "name"
    on = {m for _, ms in f.runs.values() for m in ms}.union(*e.open.values())
    for m in [m for m, k in f.marks.items() if k == "port" and m not in e.mine | on and f.net(m[1:]) in {*e.named, *e.touched} and any(f.nets[p] == f.net(m[1:]) and how == "port" for p, how in f.said.items())]:
        del f.marks[m]                                 # the port stands at a pin already
    f.look.update((m, way) for m, way in looks.items() if m in f.marks)
    for i, (things, words, kind, _) in enumerate(e.words):
        if things:
            f.heads["note %d" % i] = (kind, things, *spread(words, kind))
    s = settle(f, e.orders + draft(got.before, {*e.named, *turned, *loose}), kept, e.even, e.near, kept & (turned | loose), in_the_way(got.before), search)
    for net in s.loose:
        e.open[net] = sorted({m[:-2] + ".g" if m.endswith(".x") and f.devs[f.pins[m][0]].kind == "t" else m for r in f.runs if f.net(r) == net for m in f.runs[r][1] if m not in f.runs})
    f = s.form
    for p in sorted(lone):                             # named from the start, so that room is kept for it
        if p in e.open.get(f.nets[p], ()):
            e.open[f.nets[p]].remove(p)
    got.refused = e.notes + [(o[4], _because(o, why)) for o, why in s.refused if o not in e.meek] + [(t, "one side is held by something its image has not: give the wires or the orders of both sides") for t in s.uneven]
    got.hints = e.hints
    said = {"note %d" % i: "`%s`" % line for i, (*_, line) in enumerate(e.words)}      # a note is called by its own line
    got.bent, got.tight, got.routed, got.named = s.bent, [tuple(said.get(t, t) for t in two) for two in s.tight], {n for n, ps in e.open.items() if ps}, _name(f, apart)
    stamp(f, schema, c, e.asked | e.mine, e.hidden)
    turned, unreached = _join(schema, c, f, e.open)
    got.after = form.read(schema, Ckt(schema))
    form.call_as(got.after, f)
    known = {t for t, _ in got.refused}
    got.refused += [q for q in truth.faults(got.after, e, {p for p, _ in s.bent}) if q[0] not in known] + _uneven(got.after, e)
    got.own = _own(got.after, e, s)
    if e.words:
        notes(schema, c, f, e.words)
        got.refused += truth.notes(f, schema, e.words)
    got.unboxed = {h[:-4] for h in e.hidden if h.endswith(".box")}
    return got, kept, turned, unreached


def _uneven(f, e):
    """[(line, why)]: the rows and columns whose like things do not stand at one pitch after all."""
    out = []
    for h in (h for h in e.hints if h.verb in ("row", "column") and h.text and not h.image):
        axis = h.verb == "column"
        try:
            things = [t for w in h.words for t in e.things(w)]
        except H.Refused:                              # said already
            continue
        for part in form.like(f, things):
            gaps = [f.place(b, axis) - f.place(a, axis) for a, b in zip(part, part[1:])]
            if gaps and max(gaps) - min(gaps) > GRID * (max(gaps) >= WIDE):
                wide = part[gaps.index(max(gaps)):][:2]
                out.append((h.of or h.text, "not at one pitch: other lines hold %s and %s further apart" % tuple(wide)))
    return out


def _own(f, e, s):
    """The lines of the finished drawing that no hint gives: how the plain drawing has it, for the writer to keep or change."""
    faced, out = set(e.faced), []
    netted = {*e.named, *e.touched}
    for line in write(f):
        h = H.Hint(line)
        if h.verb == "face":
            devs = [d for w in h.head for d in e.each(w) if d not in faced]
            out += ["face %s : %s" % (" ".join(H.ranged(devs)), h.tail)] if devs else []
        elif h.verb in H.ORDERS:
            tie, axis = H.ORDERS[h.verb]
            row = [h.words[0]]
            for a, b in [*zip(h.words, h.words[1:]), (None, None)]:
                if a is None or _given(f, s, axis, a, b) and (tie is None or _given(f, s, tie, a, b, True)):
                    out += ["%s %s" % (h.verb, " ".join(row))] if len(row) > 1 else []
                    row = [b]
                else:
                    row.append(b)
        elif h.verb in ("name", "sign", "port") and not h.head:
            pins = [p for w in h.words for p in e.things(w) if f.nets.get(p) not in netted]
            out += ["%s : %s" % (h.verb, " ".join(H.ranged(pins)))] if pins else []
        elif h.verb == "cross":
            out += [line] if not any(q.verb == "cross" and {*q.words} == {*h.words} for q in e.hints) else []
        elif f.net(h.head[0]) not in netted:
            out.append(line)
        elif h.verb == "wire":                         # of a net the hints wire: what the router added
            pins = {w for w in h.words if w in f.pins}
            if pins and not pins <= {p for p, (how, _) in e.claimed.items() if how == "a wire"}:
                out.append(line)
    return out


def _given(f, s, axis, a, b, tie=False):
    """True when the hints alone put b after a (or in line with it)."""
    (a, i), (b, j), ax = form.off(f, a, axis), form.off(f, b, axis), s.hard[axis]
    if a not in ax.i or b not in ax.i:
        return False                                   # a line the router laid
    return ax.least(a, b) == i - j == -ax.least(b, a) if tie else ax.least(a, b) > i - j


def _because(order, why):
    axis, a, b, tie, _ = order
    asks = "%s %s %s" % (a, {(0, True): "in one line with", (1, True): "level with", (0, False): "left of", (1, False): "above"}[axis, tie], b)
    return "it wants %s, against %s" % (asks, "; ".join("`%s`" % w for w in why) if why else "what is said before it")


def _name(f, broken):
    """A net drawn in pieces is joined by its name: write it on each piece that carries none. -> the lines named"""
    out = []
    for net in sorted({f.net(r) for r in f.runs}):
        todo, pieces = [r for r in f.runs if f.net(r) == net], []
        while todo:
            piece, grow = set(), [todo[0]]
            while grow:
                r = grow.pop()
                if r not in piece:
                    piece.add(r)
                    ends = {d + t for pair in f.cross for d in pair if {d + ".g", d + ".x"} & f.runs[r][1] for t in (".g", ".x")}      # an X joins its two
                    grow += [q for q in todo if q in f.runs[r][1] or r in f.runs[q][1] or ends & f.runs[q][1]]
            pieces.append(piece)
            todo = [r for r in todo if r not in piece]
        apart = len(pieces) + any(f.nets[p] == net for p in f.said) + (net in broken) + (net in f.held)
        for piece in pieces:
            tied = {m[:-2] + ".g" for r in piece for m in f.runs[r][1] if m.endswith(".x")}      # the gate at the other end of an X
            if apart > 1 and not tied & set(f.said) and not any(r in f.tags or any(m in f.marks for m in f.runs[r][1]) for r in piece):
                long = lambda r: max(abs(a[0] - b[0]) * 2 + abs(a[1] - b[1]) for a, b in segments(f, r)) if f.at.get(r) else 0
                run = max(piece, key=lambda r: (long(r), r))     # where the name has room, on a level one first
                f.tags[run] = "name"
                out.append(run)
    return out


def _join(schema, c, f, open_):
    """Route the pins of each net the hints leave open, onto its lines where it has some; name what cannot be reached.
    -> ({mark: way}: the names that had to go another way than room was kept for, {pin}: those that got their net's name)"""
    maze, turned, unreached, at = Maze(), {}, set(), {f.spot(p): p for p in f.nets}
    R.stand(c, schema, maze)
    terms = R._terminals(c, schema)
    ways = {(x // CELL + ex * n, y // CELL + ey * n) for pins in terms.values() for x, y, ex, ey, _, _ in pins for n in range(3)}
    maze.blocked |= maze.written - ways               # no wire over a name
    for net, pins in terms.items():
        for x, y, ex, ey, v, p in pins:
            if maze.pins.get((x // CELL, y // CELL), (net,))[0] == net:      # else two symbols overlap: the gates say so
                maze.pin(net, x, y, ex, ey)
    for run in f.runs:
        for a, b in segments(f, run):
            maze.lay(f.net(run), [a, b])
    alone = {}                                         # net -> the ends of its X no line goes on from, and the way one would
    for a, b in f.cross:                               # its slanted wires are none the maze knows: nothing runs between their ends
        (x0, y0), (x1, y1) = f.spot(a + ".g"), f.spot(a + ".x")
        maze.block(min(x0, x1) + CELL, min(y0, y1), max(x0, x1) - CELL, max(y0, y1))
    for pair in f.cross:                               # a wire goes on from the end of an X, not from its gate
        for d, way in zip(sorted(pair, key=lambda d: f.spot(d + ".g")), (1, -1)):
            gate, end = f.spot(d + ".g"), f.spot(d + ".x")
            maze.pins.pop((gate[0] // CELL, gate[1] // CELL), None)
            maze.block(*gate, *gate)
            if (end[0] // CELL, end[1] // CELL) not in maze.tree.get(f.nets[d + ".g"], ()):
                alone.setdefault(f.nets[d + ".g"], []).append((end, way))
            maze.pin(f.nets[d + ".g"], *end, way, 0)
            maze.claim(f.nets[d + ".g"], *gate, end)
    left = {tuple(f.at[m]) for ms in open_.values() for m in ms if m in f.marks}
    for x in schema["markers"] + schema["labels"]:
        if x.get("side") != [0, 0] and tuple(x["at"]) not in left:
            ex, ey = x.get("side") or (0, 1 if x["kind"] == "ground" else -1)
            maze.block(*R._snap(symbols.text_box(*x["at"], ex, ey, x["name"])))
            if x.get("loose"):
                maze.block(*x["at"], *x["at"])
    for l in (l for l in schema["labels"] if l.get("side") == [0, 0]):      # a name on a wire: over it, or beside an upright one
        x, y = l["at"]
        flat = any(a[1] == b[1] == y and min(a[0], b[0]) <= x <= max(a[0], b[0]) for w in schema["wires"] if w["net"] == l["net"] for a, b in w["segments"])
        b = symbols.mark_box("name", l["net"], x, y, (0, 0), f.text, level=flat)
        maze.block(-(-b[0] // CELL) * CELL, -(-b[1] // CELL) * CELL, b[2] // CELL * CELL, b[3] // CELL * CELL)
        maze.block(x, y, x, y)                         # and not where it stands: it would be the name of both
    for x0, y0, x1, y1 in noted(f):
        maze.block(-(-x0 // CELL) * CELL, -(-y0 // CELL) * CELL, x1 // CELL * CELL, y1 // CELL * CELL)
    for p in (p for p in f.said if p not in f.look):
        (x, y), (ex, ey) = f.spot(p), f.pins[p][3:]
        maze.block(min(x + ex * CELL, x + 2 * ex * CELL), min(y + ey * CELL, y + 2 * ey * CELL), max(x + ex * CELL, x + 2 * ex * CELL), max(y + ey * CELL, y + 2 * ey * CELL))
    out = collections.defaultdict(set)                 # the cells just outside a device's own pins: its wires leave there, over its writing or not
    for x, y, ex, ey, v, _ in (t for pins in terms.values() for t in pins):
        out[v.name] |= {(x // CELL + ex * n, y // CELL + ey * n) for n in range(3)}
    for who, _, b in gates.texts({**schema, **{key: [m for m in schema[key] if tuple(m["at"]) not in left] for key in ("markers", "labels")}}, c)[0]:
        for cell in {(i, j) for i in range(int(-(-(b[0] + 3) // CELL)), int((b[2] - 3) // CELL) + 1) for j in range(int(-(-b[1] // CELL)), int(b[3] // CELL) + 1)} - out[who]:
            maze.dear[cell] = max(maze.dear.get(cell, 0), OVER)
    todo = sorted({**dict.fromkeys(alone, ()), **open_}.items(), key=lambda n: (len(n[1]), n[0]))
    for net, ends in todo:                             # where the names stand comes first: no wire goes over one
        for m in (m for m in ends if m in f.marks):
            x, y = f.at[m]                             # a wire leaves a mark on the side its name is not
            way = 1 if sum(q[0] - x for q in terms.get(net, ())) >= 0 else -1
            mark = next(q for q in schema["markers"] + schema["labels"] if q["at"] == [x, y] and q["net"] == net)
            name = lambda: R._snap(symbols.text_box(x, y, -way, 0, net))
            clear = lambda: maze.free(x, y) and maze.free(x + way * CELL, y) and all(
                maze.free(i, j) for b in [name()] for i in range(b[0], b[2] + 1, CELL) for j in range(b[1], b[3] + 1, CELL))
            while not clear() and y > maze.lo[1] * CELL:             # something stands there: beside it
                y -= CELL
            f.at[m] = [x, y]
            turned.update({m: (-way, 0)} if f.look.get(m, (-1, 0)) != (-way, 0) else {})
            mark.update(at=[x, y], side=[-way, 0])
            maze.block(*name())
            maze.pin(net, x, y, way, 0)
    for net, ends in todo:
        points = [(x, y) for m in ends for x, y in [f.at[m] if m in f.marks else f.spot(m)] if maze.pins.get((x // CELL, y // CELL), (None,))[0] == net]
        if not points and net not in alone:
            continue
        laid = bool(maze.edges.get(net)) or net in alone
        before = {tuple(map(tuple, s)) for s in maze.segments(net)}
        parts = maze.connect(net, points) if len(points) > 1 or laid else [points]
        segs = [s for s in maze.segments(net) if tuple(map(tuple, s)) not in before]
        if segs:
            schema["wires"].append({"net": net, "segments": segs})
            schema["junctions"] += [j for j in maze.junctions(net) if j not in schema["junctions"]]
        by = {(t[0], t[1]): t for t in terms.get(net, ())}
        if len(parts) > 1 or not segs or net in f.held or any(f.nets[p] == net for p in f.said):
            for g in parts:
                if not any(f.at.get(m) and tuple(f.at[m]) in g for m in ends if m in f.marks):
                    piece = next((q for q in maze._laid(net) if any((x // CELL, y // CELL) in q for x, y in g)), ())
                    mine = [s for s in maze.segments(net) if all((x // CELL, y // CELL) in piece for x, y in s)]
                    if mine:                           # on its wire; a pin on its own has a stub for it
                        tag(schema, c, f, net, mine)
                        maze.block(*schema["labels"][-1]["at"] * 2)
                    else:
                        R._name_piece(c, schema, maze, net, net, g, by)
                    unreached |= {at[q] for q in g if len(g) == 1 and q in at}
        pieces = maze._laid(net)
        for (x, y), way in alone.get(net, ()) if len(pieces) > 1 or not points else ():       # the end of an X with nothing on it
            if len(next(q for q in pieces if (x // CELL, y // CELL) in q)) == 2:
                schema["labels"].append({"net": net, "name": net, "at": [x, y], "side": [way, 0]})
    for l in schema["labels"]:                         # those the router wrote stand level, too
        l["side"] = list(level(f, "name", l.get("side") or (0, -1)))
    return turned, unreached


def read(schema):
    """The `Form` of a placement, each device with a caller's symbol standing as its rotation and mirror say."""
    schema = copy.deepcopy(schema)
    c = Ckt(schema)
    for d, v in zip(schema["devices"], c.devs):
        if v.sym is not None:
            d["orient"] = symbols.stand(v, (d["rotation"], 1 if d["mirror"] == "x" else 0))
    return form.read(schema, c)
