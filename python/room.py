"""The room things take on a page: every body, text and piece of wire of a placed form as a box, and what parts two of them.

    rectangles(form) -> [Rect]
    fixes(a, b)      -> [(axis, side, side, gap)]     the ways to part two boxes that stand too near
    hurts(a, b)      -> True when two that found no room really touch
    in_the_way(form) -> {pair | line}                 what touches in a drawing as it stands, and the lines with no room for their names
    nameless(form, rects) -> [(line, ways)]           the lines too short, or too beset, for the name on them
    beside(mine, boxes, kind, size) -> (x, y, near)   a clear place for a note in a drawing as it stands
"""
import copy
from . import symbols
from .form import off, owner
from .ink import GRID, STEP, room, side, stub

NEAR, REACH = 6, 80                                    # px of air around a note in a drawing that stands; how far off it is still beside its things
CLEAR = {"bb": 40, "bw": 20, "ww": 20, "bt": 10, "tw": 10, "tt": 10}     # px between bodies, wires and texts


class Rect:
    """A box of the page. run: the line of wire it is of; own: what each of its four sides moves with, [(thing, px)]; kind b, t or w; of: the things
    it belongs to or starts from, which it may touch."""
    __slots__ = ("box", "own", "kind", "of", "net", "level", "run")

    def __init__(self, at, own, kind, of, net=None, level=None, run=None):
        self.own, self.kind, self.of, self.net, self.level, self.run = own, kind, of, net, level, run
        self.box = [at[t][n % 2] + d for n, (t, d) in enumerate(own)]


def fixes(a, b, search=False):
    """[(axis, side, side, gap)]: the ways to part two boxes that stand too near; [] when they do not. `search`: those that make a detour, too."""
    if a.net == b.net if a.kind == b.kind == "w" else a.of & b.of:
        return []
    gap = CLEAR["".join(sorted(a.kind + b.kind))]
    if a.kind == b.kind == "w" and a.level != b.level:
        return _cross(a, b, search)
    near = [a.box[n] - gap < b.box[n + 2] and b.box[n] - gap < a.box[n + 2] for n in (0, 1)]
    if not all(near) or a.kind == b.kind == "w" and not any(a.box[n] < b.box[n + 2] and b.box[n] < a.box[n + 2] for n in (0, 1)) and a.box[1 - a.level] - 1 > b.box[3 - a.level]:
        return []
    return [(n, p.own[n + 2], q.own[n], gap) for n in (0, 1) for p, q in ((a, b), (b, a))]


def _cross(a, b, search):
    """Two wires at right angles may cross; an end of one may not come near the other. Then the end goes on across it, or stops
    before it, or the other stands beyond either end of the first."""
    out, inside = [], []
    for n, (line, span) in enumerate(((b, a), (a, b)) if a.level else ((a, b), (b, a))):     # n: the axis `line` has its place on
        at, lo, hi = line.box[n], span.box[n], span.box[n + 2]
        if at <= lo - GRID or at >= hi + GRID:
            return []
        inside.append(lo + GRID <= at <= hi - GRID)
        if not inside[-1]:
            low = at < (lo + hi) / 2.0
            end = span.own[n] if low else span.own[n + 2]
            ways = [(n, line.own[n], end, GRID), (n, end, line.own[n], GRID)]
            out += ways
        elif search:
            out += [(n, line.own[n], span.own[n], GRID), (n, span.own[n + 2], line.own[n], GRID)]
    return [] if all(inside) else out


def hurts(a, b):
    """True when two boxes that found no room really touch: closer than they should be is only not pretty."""
    if any(a.box[n] > b.box[n + 2] or b.box[n] > a.box[n + 2] for n in (0, 1)):
        return False
    if "t" in (a.kind, b.kind):                        # as `gates.written` has it: two pixels of a text, a wire well inside it
        far = lambda n: min(a.box[n + 2], b.box[n + 2]) - max(a.box[n], b.box[n])
        thin = [n for r in (a, b) if r.kind == "w" for n in (0, 1) if r.box[n] == r.box[n + 2]]
        text = a if a.kind == "t" else b
        wire = b if text is a else a
        return all(text.box[n] + 2 < wire.box[n] < text.box[n + 2] - 2 if n in thin else far(n) > 2 for n in (0, 1))
    if a.kind == b.kind == "b":
        return all(a.box[n] < b.box[n + 2] and b.box[n] < a.box[n + 2] for n in (0, 1))
    return a.kind != b.kind or a.level == b.level or any(line.box[n] in (span.box[n], span.box[n + 2])
                                                         for line, span in ((a, b), (b, a)) for n in (1 if line.level else 0,))


def rectangles(f):
    """Every body, text and piece of wire of a placed form as a `Rect`."""
    out, at = [], f.at
    box = lambda t, b, *rest: out.append(Rect(at, [(t, v) for v in b], *rest))
    for d, v in f.devs.items():
        o = symbols.stand(v, f.turn[d])
        box(d, symbols.body(v, o), "b", {d})
        for t in symbols.words(v, o, d in f.quiet):
            box(d, t, "t", {d})
    for a, b in f.cross:
        (_, x, y, _, _), (_, x1, y1, _, _) = f.pins[a + ".g"], f.pins[a + ".x"]
        box(a, (x, min(y, y1), x1, max(y, y1)), "b", {a, b, *(r for r, (_, ms) in f.runs.items() if {a + ".x", b + ".x"} & ms)})
    for p in f.said:
        (d, dx, dy, ex, ey), (long, mark) = f.pins[p], stub(f, p)
        if long:                                       # the short wire it stands on
            x, y = dx + long * ex, dy + long * ey
            out.append(Rect(at, [(d, min(dx, x)), (d, min(dy, y)), (d, max(dx, x)), (d, max(dy, y))], "w", {d}, f.nets[p], ex != 0))
        box(d, mark, "t", {d})
    on = {m for _, ms in f.runs.values() for m in ms}.union(f.said, *({a + ".g", b + ".g"} for a, b in f.cross))
    for p, (d, dx, dy, ex, ey) in f.pins.items():      # one the router will wire: it leaves the way it looks
        if p in f.nets and p not in on and p[-2:] not in (".b", ".x"):
            x, y = dx + STEP * ex, dy + STEP * ey
            out.append(Rect(at, [(d, min(dx, x)), (d, min(dy, y)), (d, max(dx, x)), (d, max(dy, y))], "w", {d}, f.nets[p], ex != 0))
    for name, (w, h) in [*f.blocks.items(), *((n, q[2:]) for n, q in f.heads.items())]:
        box(name, (0, 0, w, h), "t", {name})
    for m, kind in f.marks.items():
        box(m, room(f, kind, f.net(m[1:]), 0, 0, side(f, m)), "t", {m})
    for run, (level, members) in f.runs.items():
        n = 0 if level else 1
        ends = sorted((f.place(m, n), off(f, m, n)) for m in members)
        lo, hi, me = ends[0][1], ends[-1][1], (run, 0)
        out.append(Rect(at, [lo, me, hi, me] if level else [me, lo, me, hi], "w",
                         {run} | {owner(f, m) for m in members if m in f.marks or m in f.pins and (not f.pins[m][3 + level] or f.place(m, int(level)) == at[run][int(level)])}, f.net(run), level, run))
        for m in sorted(members):
            if m in f.pins and f.pins[m][3 + level]:   # a leg: from the pin to the line
                d, by, way = f.pins[m][0], f.pins[m][1:3], f.pins[m][3 + level]
                pin, side_ = ((d, by[1 - n]), (d, by[n]))
                a, b = (pin, me) if way > 0 else (me, pin)
                out.append(Rect(at, [side_, a, side_, b] if level else [a, side_, b, side_], "w", {d}, f.net(run), not level, run))
    return out


def pair(a, b):
    """Two boxes as what they are and of what kind, to know them again in another drawing."""
    return frozenset((r.run or min(r.of), r.kind) for r in (a, b))


def in_the_way(form):
    """What a placed form has over a text, or touching, as pairs of what and what kind; and its lines that are `nameless`."""
    bare = copy.copy(form)
    bare.blocks = {}                                   # the caller's texts have no place yet
    rects = rectangles(bare)
    return {pair(a, b) for i, a in enumerate(rects) for b in rects[i + 1:] if fixes(a, b) and hurts(a, b)} | {run for run, _ in nameless(bare, rects)}


def nameless(f, rects):
    """[(line, [(axis, side, side, px)])]: the lines with a name on them that have no clear stretch as long as it, and how each
    stretch they have would be, the longest first."""
    out = []
    for run in (r for r, kind in f.tags.items() if kind == "name"):
        n = 0 if f.runs[run][0] else 1
        b = symbols.mark_box("name", f.net(run), 0, 0, (0, 0), f.text, level=not n)
        need, lo, hi = int(-(-(b[n + 2] - b[n] + STEP) // GRID) * GRID), f.at[run][1 - n] + b[1 - n] + 2, f.at[run][1 - n] + b[3 - n] - 2
        stops = [(at, at, own, own) for m in sorted(f.runs[run][1]) for at, own in [(f.place(m, n), off(f, m, n))]]
        first, last = min(stops)[0], max(stops)[0]
        stops += [(r.box[n], r.box[n + 2], r.own[n], r.own[n + 2]) for r in rects if r.run != run and r.box[1 - n] < hi and r.box[3 - n] > lo and r.box[n] < last and r.box[n + 2] > first]
        gaps, far = [], min(stops, key=lambda q: q[:2])
        for q in sorted(stops, key=lambda q: q[:2])[1:]:
            gaps.append((q[0] - far[1], far[3], q[2]))
            far = max(far, q, key=lambda q: q[1])
        if gaps and max(g[0] for g in gaps) < need:
            out.append((run, [(n, a, b, need) for _, a, b in sorted(gaps, key=lambda g: -g[0]) if a[0] != b[0]]))
    return out


def beside(mine, boxes, kind, size, wrong=lambda box: False):
    """-> (x, y, True when that is right there): the nearest clear place for a note of this size over the boxes `mine`, at their
    left end if it can be, or under them for a remark. `boxes`: all there is on the page; `wrong`: is a place there no good?"""
    w, h = size
    left, top, right, low = (f(b[n] for b in mine) for n, f in enumerate((min, min, max, max)))
    clear = lambda x, y: not any(b[0] - NEAR < x + w and b[2] + NEAR > x and b[1] - NEAR < y + h and b[3] + NEAR > y for b in boxes)
    aside = sorted(range(int(left) - w + GRID, int(right), GRID), key=lambda x: abs(x - left))
    edge = max(b[3] for b in boxes) - low if kind == "remark" else top - min(b[1] for b in boxes)
    places = [(off > REACH, off + abs(x - left), off, x, low + NEAR + off if kind == "remark" else top - NEAR - h - off) for off in range(0, int(edge) + h + 2 * GRID, GRID) for x in aside]
    free = [p for p in sorted(places) if clear(*p[3:])]
    _, _, off, x, y = next((p for p in free if not p[0] and not wrong((p[3], p[4], p[3] + w, p[4] + h))), free[0])
    return int(x), int(y), off <= REACH
