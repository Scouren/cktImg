"""The solver behind the hints: a normal form and orders in, places out.

    settle(form, orders, kept) -> Settled the places that keep every order that can be kept

An order is (axis, a, b, tie, source): b stands level (axis 1) or plumb (axis 0) with a, or after it. The
earlier in the list wins; one that goes against those before it is refused, and the reason is the chain of
sources that says otherwise. Lengths come from here alone: things are pushed apart only where they would
touch, then everything with room to spare stands in the middle of it.
"""
import copy
from .form import SPAN, flush, like, off, owner, taps
from .ink import GRID, STEP
from .paths import NO, Axis
from .room import fixes, hurts, pair, rectangles

LEAD = 60                                              # px from a port to the first thing on its wire
ROUNDS, TRIES, SWEEPS, MANY = 80, 60, 60, 40
LONGER, SMALLER = 1.3, 0.93                            # a page so much longer than the plain one is worth another order, if it gets so much smaller
WIDE = 40 * GRID                                       # px of a pitch where one step of the grid is nothing to see
NARROW, FLAT = 0.75, 3.0                               # width over height: people's pages lie between


class Settled:
    """form: the `Form`, placed; refused [(order, [sources against it])]; bent [(pin, run)]: pins an order keeps off
    the line of wire they look along; loose {net}: nets of the plain drawing whose wires did not keep; tight
    [(thing, thing)] that found no room."""
    __slots__ = ("form", "refused", "bent", "loose", "tight", "axes", "leads", "crowded", "was", "bends", "even", "near", "uneven", "soft", "flat", "pushed", "gone", "hard", "long", "paced")


def settle(form, orders, kept=(), even=(), near=(), loose=(), had=()):
    """-> Settled, `form` with its places. even [(source, axis, pairs, things, nets)]: pairs at equal distances from an
    axis those things stand on, and {net: the net of its image}; near [(source, tight | loose | even, things)]. `kept`: nets of `form` whose lines are only the plain drawing's: they
    give way as a whole where they do not fit; a line a hint asks for gets bends instead. What does not fit is
    known only once all is placed, so it is tried again with that known. `loose`: those known not to fit. `had`: what was
    `in_the_way` in the plain drawing: parted where there is room, but nothing else gives way for it."""
    loose, bends, gone, best = set(loose), set(), set(), None
    plain = {p for p in form.cross if {form.nets[d + ".g"] for d in p} <= set(kept)}
    undone = set()                                     # the Xs of the plain drawing that are in the way

    def go(gone):
        """One attempt -> (how bad it is, the attempt, what touches in it)"""
        s = _try(form, [o for o in orders if o[4] is not None or not {o[:3], (o[0], o[2], o[1])} & gone], set(kept) - loose, loose, bends, even, near, gone)
        hurt = [(a, b) for a, b, _ in s.crowded if hurts(a, b) and pair(a, b) not in had]
        s.loose, s.tight = set(loose), sorted({(a.run or min(a.of), b.run or min(b.of)) for a, b in hurt})
        return (len(hurt), len(s.crowded)), s, hurt
    for _ in range(TRIES):
        for p in undone & set(form.cross):
            form = _copy(form)
            loose |= form.unpair(form.nets[p[0] + ".g"])
        size = len(loose) + len(bends)
        bad, s, hurt = go(gone)
        squeeze = set().union(*(_squeezing(s, ways, True) for a, b, ways in s.crowded if (a, b) in hurt)) - gone
        meet = {p for p in plain - undone if any("cross %s %s" % p in why for _, why in s.refused) or any(r.kind == "b" and {*p} <= r.of and not o.run for q in hurt for r, o in (q, q[::-1]))}
        if meet:
            undone |= meet
            continue
        if best is None or bad < best[0]:
            best = bad, s, set(gone)
        if squeeze:                                    # an order of the plain drawing, or a push, that leaves something no room
            gone |= squeeze
            continue
        for r in (r for pair in hurt for r in pair if r.run in s.form.runs):
            if s.form.net(r.run) in kept:
                loose.add(s.form.net(r.run))
            elif r.run in form.runs and all(q.kind != "t" for pair in hurt if r in pair for q in pair):       # not for a text
                bends |= {(m, r.run) for m in form.runs[r.run][1] if m in form.pins and not form.pins[m][3 + r.level]}
        if len(loose) + len(bends) == size:
            break
    bad, s, gone = best
    loose = set(s.loose)
    for _ in range(TRIES // 10 if bad[0] else 0):      # what touches because its push was taken back gets it again
        back = {(n, t, u, "push") for a, b, ways in s.crowded if hurts(a, b) for n, (t, _), (u, _), _ in ways} & gone
        worse, t, _ = go(gone - back) if back else (bad, s, ())
        if worse >= bad:
            break
        bad, s, gone = worse, t, gone - back
    was = [max(v) - min(v) if v else 0 for v in ([at[n] for at in form.at.values() if at[n] is not None] for n in (0, 1))]
    for _ in range(TRIES // 10):                       # what makes the page longer than the plain one, for nothing, goes too
        more = {o for o in _stretching(s) if s.long[o[0]] > LONGER * was[o[0]] + 4 * LEAD} - gone
        worse, t, _ = go(gone | more) if more else (bad, s, ())
        if not more or worse > bad or len(t.refused) > len(s.refused) or t.long[0] * t.long[1] >= SMALLER * s.long[0] * s.long[1]:
            break
        bad, s, gone = worse, t, gone | more
    return s


def _try(plain, orders, kept, loose, bends, even, near, gone):
    """One go at it, with the nets already known to be `loose` left out, the pins of `bends` bent and nothing pushed as in `gone`."""
    s = _bare(_copy(plain))
    s.gone, s.pushed = gone, set()
    form = s.form
    for net in loose:
        _drop(form, net)
    s.axes = _axes(form, even)
    s.hard = None
    s.was, s.bends, s.even, s.near = plain.at, bends, even, near
    form.at = {t: [None, None] for t in [*form.devs, *form.marks, *form.blocks, *form.heads]}
    _pairs(s)
    hard, soft = [o for o in orders if o[4] is not None], [o for o in orders if o[4] is None]
    for o in hard:
        if not _put(s, *o):
            s.refused.append((o, _against(s, o)))
    for n, (source, axis, pairs, mids, nets) in enumerate(even):                  # each pair on its own side of its axis
        ax, mid = s.axes[axis], "axis %d" % n
        for t in mids:
            ax.tie(t, mid, _middle(form, t, axis, nets), source) if t in ax.i else None
        reach = lambda t, way: GRID + max([0, *(way * w[1 + axis] for p, w in form.pins.items() if w[0] == t and p != t + ".x")])       # its pins too
        for a, b in pairs:
            ax.add(a, mid, reach(a, 1), source) and ax.add(mid, b, reach(b, -1), source) if a in ax.i and b in ax.i else None
    for run in [r for r in form.runs if form.net(r) not in kept]:
        _join(s, run, "wire " + run)
        for m in [m for m in form.runs[run][1] if form.marks.get(m) == "port"]:      # a port stands well clear of the rest
            axis = 0 if form.runs[run][0] else 1
            for x in form.runs[run][1] - {m}:
                (a, i), (b, j) = off(form, m, axis), off(form, x, axis)
                if a in s.axes[axis].i and b in s.axes[axis].i:
                    s.leads += [(axis, a, b, LEAD - j)] if s.axes[axis].least(a, b) > 0 else [(axis, b, a, LEAD + j)] if s.axes[axis].least(b, a) > 0 else []
    s.hard = [a.copy() for a in s.axes]                # what the hints alone say
    for net in {form.net(r) for r in form.runs} - set(kept):       # a pin no line names has the net's one line on the side it looks, too
        for level in (False, True):
            lines = [r for r in form.runs if form.net(r) == net and form.runs[r][0] == level]
            for p in [p for p, n in form.nets.items() if n == net and p in form.pins and p not in form.said and p[-2:] not in (".b", ".x")] if len(lines) == 1 else ():
                if form.pins[p][3 + level] and not any(p in ms for r, (_, ms) in form.runs.items()):
                    _lead(s, level, (form.pins[p][0], form.pins[p][1 + level]), (lines[0], 0), form.pins[p][3 + level], STEP, None)
    for net in sorted({form.net(r) for r in form.runs} & kept):
        if net in loose:
            continue
        before = [a.copy() for a in s.axes]
        runs = [r for r in form.runs if form.net(r) == net]
        mine = set(runs) | {m for r in runs for m in form.runs[r][1] if m in form.marks}
        if not (all([_join(s, r, None) and _ends(s, r, plain) for r in runs]) and all(_put(s, *o) for o in soft if o[1] in mine and o[2] in mine)):
            s.axes = before
            loose.add(net)
            _drop(form, net)
    for axis, a, b, d in s.leads:
        if a in s.axes[axis].i and b in s.axes[axis].i:
            s.axes[axis].add(a, b, d, None)
    wired = {m for _, ms in form.runs.values() for m in ms}      # a row or a column of marks on no wire goes by its own pitch
    wired |= {m for m in form.marks for p, net in form.nets.items() if net == form.net(m[1:]) and p not in wired | set(form.said) and p[-2:] not in (".b", ".x")}
    free = {(n, t) for _, how, things in near if how == "even" for t in things if t in form.marks and t not in wired for n in (0, 1)
            if all(t in s.axes[n].i for t in things) and s.axes[n].least(things[0], things[1]) > 0}
    for o in sorted(soft, key=lambda o: bool(o[3]) and _passed(s, *o[:3])):       # those the hints made pointless last
        if {(o[0], o[1]), (o[0], o[2])} & free:
            continue
        with_ = [_reflected(s, o, *m) for m in even]
        if any(w and {(w[0], w[1], w[2]), (w[0], w[2], w[1])} & gone for w in with_):
            continue                                   # its image had to go
        if all(w is None or _fits(s, *w) for w in with_) and _put(s, *o):
            for w in [o, *filter(None, with_)]:
                _put(s, *w)
                s.soft |= {(w[0], owner(form, w[1]), owner(form, w[2]))} | ({(w[0], owner(form, w[2]), owner(form, w[1]))} if w[3] else set())
    _head(s)
    _part(s)
    return s


def _head(s):
    """Each heading goes above the things it is over, at their left end, and each remark under its device, as near as the wires
    there let it. What stood over the things stands over the heading: it makes room."""
    if not s.form.heads:
        return
    _place(s, False)
    own, at, wired = {}, s.form.at, {m for _, ms in s.form.runs.values() for m in ms}
    for r in rectangles(s.form):
        (t, *more) = {t for t, _ in r.own}
        if not more:                                   # all that moves with a thing, as far as it reaches from its place
            b, old = [v - at[t][n % 2] for n, v in enumerate(r.box)], own.get(t)
            own[t] = [f(p, q) for f, p, q in zip((min, min, max, max), old, b)] if old else b
    (over, down), gap = s.axes, GRID
    ends = lambda things: (min((t for t in things if t in own), key=lambda t: at[t][n] + own[t][n]) for n in (0, 1))
    met = {(run, at[top][1]) for kind, things, wide, _ in s.form.heads.values() if kind == "heading" for left, top in [tuple(ends(things))]
           for run, x in _reached(s, things, at[top][1] + own[top][1]) if 0 <= x - at[left][0] - own[left][0] <= wide}      # lines that would run through a heading
    for name, (kind, things, wide, high) in s.form.heads.items():
        left, top = ends(things)
        for run in {run for run, _ in _reached(s, things, at[top][1] + own[top][1]) if kind == "heading" and (run, at[top][1]) in met}:
            down.add(name, run, high + gap, None)      # it is theirs: the heading goes above, level with those beside it
        things = [t for t in things if t in own]
        over.tie(left, name, own[left][0] // GRID * GRID, None)
        if kind == "remark":
            down.add(top, name, -(-(own[top][3] + 4) // GRID) * GRID, None)
        else:
            for t in things:
                down.add(name, t, -(-(high + gap - own[t][1]) // GRID) * GRID, None)
        x0 = at[left][0] + own[left][0]
        for t in [t for t in own if t not in things and t not in wired and t not in s.form.heads and t in down.i and at[t][0] + own[t][0] < x0 + wide and at[t][0] + own[t][2] > x0]:
            if kind == "heading" and at[t][1] < at[top][1]:
                down.add(t, name, -(-(own[t][3] + gap) // GRID) * GRID, None)
            elif kind == "remark" and at[t][1] > at[top][1]:       # nearer to its own device than to the next
                down.add(name, t, -(-(high + 4 * gap - own[t][1]) // GRID) * GRID, None)


def _reached(s, things, edge):
    """[(line, x)]: the level lines above the upper edge of these things that their pins go up to, with nothing else between, and where."""
    f = s.form
    up = [(r, f.place(m, 0)) for r, (level, ms) in f.runs.items() if level and f.at[r][1] < edge for m in ms if m in f.pins and owner(f, m) in things]
    return [(r, x) for r, x in up if not any(f.at[r][1] < f.at[t][1] < edge and abs(f.at[t][0] - x) < STEP for t in f.devs if t not in things)]


def _ends(s, run, plain):
    """The marks on a kept line stand at its ends, as they did. A name that cannot goes on the wire. -> False for a port"""
    f, rows = s.form, taps(plain, run)
    axis = 0 if f.runs[run][0] else 1
    for m in sorted(m for m in f.runs[run][1] if m in f.marks):
        rest, here = [x for x in f.runs[run][1] if x != m], [a.copy() for a in s.axes]
        first = m in rows[0]
        if not all(_put(s, axis, *((m, x) if first else (x, m)), False, None) for x in rest):
            s.axes[:] = here
            if f.marks[m] != "name" or len(rest) < 2:
                return False
            del f.marks[m]
            f.runs[run], f.tags[run] = (f.runs[run][0], {*rest}), "name"
    return True


def _passed(s, axis, a, b):
    """True when the hints put a and b, level with each other in the plain drawing, the other way round along their line."""
    ax, (a, b), here = s.hard[1 - axis], (owner(s.form, t) for t in (a, b)), s.was
    if a not in ax.i or b not in ax.i or None in (here.get(a, (None,) * 2)[1 - axis], here.get(b, (None,) * 2)[1 - axis]):
        return False
    before = here[b][1 - axis] - here[a][1 - axis]
    return before > 0 and ax.least(b, a) > 0 or before < 0 and ax.least(a, b) > 0


def _middle(form, t, axis, nets):
    """Where a device that stands on an axis has its middle: at the pins that go to both sides alike and look along the axis,
    or halfway between two whose nets are images of each other."""
    pins = [(form.nets[p], w[1 + axis], w[3 + axis]) for p, w in form.pins.items() if w[0] == t and p in form.nets]
    own = [at for net, at, across in pins if nets.get(net, net) == net and not across]
    both = [(a + b) / 2 for i, (net, a, _) in enumerate(pins) for other, b, _ in pins[i + 1:] if net != other and nets.get(net) == other]
    return int([*both, *own, 0][0] // GRID) * GRID


def _reflected(s, order, source, axis, pairs, mids, nets):
    """What an order says of the images about an axis: None when it says nothing of them."""
    n, a, b, tie, source = order
    swap = {**dict(pairs), **{b: a for a, b in pairs}, **{m: m for m in mids}}

    def image(t):
        if t in swap or t in s.form.devs:
            return swap.get(t)
        at = "@" if t[0] == "@" else ""                # a port or a line of wire: that of the net's image
        net = s.form.net(t[len(at):])
        other = at + nets[net] + t[len(at) + len(net):] if nets.get(net, net) != net else None
        return other if other in s.axes[n].i else None
    a, b = image(a), image(b)
    if None in (a, b) or image(a) == b:
        return None
    return (n, a, b, tie, source) if n != axis else (n, b, a, tie, source)


def _fits(s, axis, a, b, tie, source):
    """True when an order could still be added."""
    (a, i), (b, j), ax = off(s.form, a, axis), off(s.form, b, axis), s.axes[axis]
    if a not in ax.i or b not in ax.i:
        return True
    d = i - j
    return ax.least(a, b) <= d and ax.least(b, a) <= -d if tie else ax.least(b, a) + GRID + d <= 0


def _copy(form):
    new = copy.copy(form)
    new.runs, new.tags, new.marks, new.at, new.nets = dict(form.runs), dict(form.tags), dict(form.marks), dict(form.at), dict(form.nets)
    return new


def _drop(form, net):
    """Take the lines of a net out; an X it is in stays, for the router to go on from."""
    for r in [r for r in form.runs if form.net(r) == net]:
        del form.runs[r]
        form.tags.pop(r, None)


def _bare(form):
    s = Settled()
    s.form, s.refused, s.bent, s.crowded, s.leads, s.was, s.bends = form, [], [], [], [], form.at, set()
    s.even, s.near, s.uneven, s.soft, s.flat = (), (), [], set(), ()
    s.axes = _axes(form)
    return s


def _axes(form, even=()):
    return [Axis([*form.devs, *form.marks, *form.blocks, *form.heads, *(r for r, (level, _) in form.runs.items() if level == bool(n)),
                  *("axis %d" % i for i, m in enumerate(even) if m[1] == n)]) for n in (0, 1)]


def skeleton(form):
    """What the faces and the wires of a form alone say of its orders: a `Settled` that is not placed."""
    s = _bare(_copy(form))
    s.flat = {*flush(form)}
    _pairs(s)
    for run in list(form.runs):
        _join(s, run, "wire " + run)
    return s


def _pairs(s):
    """The two of an X stand in one row, a fixed way apart."""
    for a, b in s.form.cross:
        s.axes[1].tie(a, b, s.form.pins[a + ".g"][2] - s.form.pins[b + ".g"][2], "cross %s %s" % (a, b))
        s.axes[0].tie(a, b, SPAN + s.form.pins[a + ".g"][1] - s.form.pins[b + ".g"][1], "cross %s %s" % (a, b))


def _put(s, axis, a, b, tie, source):
    """Add one order; True when it holds (or says nothing on this axis)."""
    (a, i), (b, j), ax = off(s.form, a, axis), off(s.form, b, axis), s.axes[axis]
    if a not in ax.i or b not in ax.i:
        return True
    return ax.tie(a, b, i - j, source) if tie else ax.add(a, b, GRID + i - j, source)


def _against(s, order):
    axis, a, b, tie, _ = order
    a, b, ax = owner(s.form, a), owner(s.form, b), s.axes[axis]
    return ax.chain(b, a) or ax.chain(a, b)


def _join(s, run, source):
    """The rules of a line of wire: a pin that looks across it has it on the side it looks, one that looks along it lies on it
    and ends it. One that cannot gets a bend. -> False when a rule of a kept line does not hold"""
    f, (level, members) = s.form, s.form.runs[run]
    over, along, ok = s.axes[level], s.axes[1 - level], True
    for m in sorted(members):
        if m in f.runs:
            continue
        if m in f.marks:
            ok &= over.tie(m, run, 0, source)
            continue
        dev, way, by = f.pins[m][0], f.pins[m][3 + level], f.pins[m][1 + level]
        if way and (run, m) not in s.flat:
            ok &= _lead(s, level, (dev, by), (run, 0), way, STEP, source)
    for m in sorted(m for m in members if m in f.pins and not f.pins[m][3 + level]):
        dev, way, by = f.pins[m][0], f.pins[m][4 - level], f.pins[m][1 + level]
        level_with = lambda x, d: x in along.i and along.least(dev, x) == f.pins[m][2 - level] - d == -along.least(x, dev)      # a hint has them so
        rest = [(off(f, x, 1 - level), LEAD if f.marks.get(x) == "port" else STEP) for x in members if x != m and way and not level_with(*off(f, x, 1 - level))]
        here = [a.copy() for a in s.axes]
        if not ((m, run) not in s.bends and not any(source and _behind(s, m, x, way, 1 - level) for x in members if x != m and f.pins.get(x, (0,) * 5)[4 - level] == way)
                and over.tie(dev, run, by, source) and all(_lead(s, 1 - level, (dev, f.pins[m][2 - level]), x, way, lead, source) for x, lead in rest)):
            s.axes[:] = here
            over, along, ok = s.axes[level], s.axes[1 - level], False
            if source is not None:
                _bend(s, run, m, source)
                over, along = s.axes[level], s.axes[1 - level]
    return ok


def _behind(s, pin, x, way, axis):
    """Two pins that look the same way along one line cannot both end it: True when x stands behind the pin in the plain
    drawing, and no hint says anything of the two."""
    f, (a, i), (b, j) = s.form, off(s.form, pin, axis), off(s.form, x, axis)
    here = [s.was.get(t, (None, None))[axis] for t in (a, b)]
    if None in here or here[0] == here[1] or max(s.axes[axis].least(a, b), s.axes[axis].least(b, a)) > NO // 2:
        return False
    return way * (here[1] + j - here[0] - i) < 0


def _lead(s, axis, pin, to, way, lead, source):
    """A wire goes from a pin the way it looks: GRID at the least, `lead` where there is room in the end."""
    (a, i), (b, j) = (pin, to) if way > 0 else (to, pin)
    s.leads.append((axis, a, b, lead + i - j))
    return s.axes[axis].add(a, b, (2 * STEP if lead == LEAD else GRID) + i - j, source)


def _bend(s, run, pin, source):
    """Give the pin a line of its own, across the way it looks, that brings it to `run`."""
    f, level = s.form, s.form.runs[run][0]
    own = "%s.%s" % (f.net(run), pin.replace(".", "_"))
    while own in f.runs:                               # the drawing read back has one already
        own += "_"
    f.runs[own] = (not level, {pin, run})
    f.runs[run] = (level, f.runs[run][1] - {pin} | {own})
    ax = s.axes[1 - level]
    ax.i[own] = len(ax.i)
    for row in ax.far:
        row.append(NO)
    ax.far.append([NO] * (len(ax.i) - 1) + [0])
    s.bent.append((pin, run))
    _join(s, own, source)


# ---------------------------------------------------------------- room
def _part(s):
    """Place, find what touches, push it apart, until nothing touches."""
    even, airy = False, False                          # first room at all, then the room shared out
    s.paced = [[p for _, how, things in s.near if how == "even" for p in _like(s, s.axes, n, things)] for n in (0, 1)]
    for _ in range(ROUNDS):
        _place(s, even)
        s.crowded = []
        pushed = False
        rects = rectangles(s.form)
        rects.sort(key=lambda r: r.box[0])
        for n, a in enumerate(rects):
            for b in rects[n + 1:]:
                if b.box[0] >= a.box[2] + 40:
                    break
                ways = fixes(a, b)
                if ways:
                    pushed |= _push(s, ways, (a, b))
        for run, kind in s.form.tags.items():          # a level line as long as the name on it
            level, members = s.form.runs[run]
            if level and kind == "name":
                y, need = s.form.at[run][1], int(-(-(s.form.text * len(s.form.net(run)) + STEP) // GRID) * GRID)
                stops = sorted({(s.form.place(m, 0), *off(s.form, m, 0)) for m in members})
                stops += [(r.box[0], *r.own[0]) for r in rects if r.kind == "w" and not r.level and r.box[1] < y and r.box[3] > y - 14 and stops[0][0] < r.box[0] < stops[-1][0]]      # what crosses it
                gaps = [(b[0] - a[0], a[1:], b[1:]) for a, b in zip(sorted(stops), sorted(stops)[1:])]
                if gaps and max(g[0] for g in gaps) < need:
                    for _, (a, i), (b, j) in sorted(gaps, reverse=True):
                        if a != b and s.axes[0].least(a, b) < need + i - j and s.axes[0].add(a, b, need + i - j, None):
                            pushed = True
                            break
        if not pushed:
            if even and not airy:
                airy = True
                pushed = _air(s)
            if even and not pushed:
                return
            even = True


def _air(s):
    """A page much narrower than it is high, or much flatter, gets longer wires that way. -> True when it has"""
    w, h = s.long
    axis, want = (0, NARROW * h) if w < NARROW * h else (1, w / FLAT)
    if want <= s.long[axis] or not any(a == axis for a, *_ in s.leads):
        return False
    ax = s.axes[axis]
    a, b = max(((a, b) for a in ax.i for b in ax.i), key=lambda p: ax.least(*p))
    more = min(3 * STEP, int((want - s.long[axis]) / max(1, len(ax.steps(a, b)))) // GRID * GRID)
    return more > 0 and any([ax.add(a, b, d + more, None) for n, a, b, d in s.leads if n == axis and a in ax.i and b in ax.i])


def _place(s, even):
    axes = [a.copy() for a in s.axes] if s.even or s.near else s.axes
    s.uneven = _regular(s, axes) if s.even or s.near else []
    s.long = [max(map(max, a.far), default=0) for a in axes]
    x, y = (a.spread(a.places(), SWEEPS if even else SWEEPS // 5, {h: q[0] == "heading" for h, q in s.form.heads.items()} if a is axes[1] else {}) for a in axes)
    f = s.form
    f.at = {t: [x.get(t), y.get(t)] for t in [*f.devs, *f.marks, *f.blocks, *f.heads, *f.runs]}


def _regular(s, axes):
    """Equal distances: pairs about an axis, from the inside out; and things in a line at the one pitch they all have room
    in, or `loose`, at more. -> the sources that could not have it"""
    out = []
    for n, (source, axis, pairs, mids, _) in enumerate(s.even):
        ax, mid, before = axes[axis], "axis %d" % n, axes[axis].copy()
        pairs, ok = [(a, b) for a, b in pairs if a in ax.i and b in ax.i], True
        half = lambda a, b: (ax.least(a, mid), ax.least(mid, b), -(-ax.least(a, b) // (2 * GRID)) * GRID)
        for _ in range(4 * len(pairs)):                # a side that grows may push another pair apart
            short = [(a, b) for a, b in pairs if min(half(a, b)[:2]) < max(half(a, b))]
            if not short or not all([ax.add(a, mid, max(half(a, b)), None) and ax.add(mid, b, max(half(a, b)), None) for a, b in short]):
                break
        for a, b in pairs:
            d = max(half(a, b))
            ok &= ax.tie(a, mid, d, None) and ax.tie(mid, b, d, None)
        if not ok:                                     # as it was: half of it would only stretch the page
            axes[axis] = before
            out.append(source)
    before = list(axes)
    missed, best = _pace(s, axes, 0), list(axes)
    for floor in sorted({p for _, p, _ in missed})[-2:] if missed else ():    # lines that lie between each other: all at the wider pitch
        axes[:] = before
        again = _pace(s, axes, floor)
        if len(again) < len(missed):
            missed, best = again, list(axes)
    axes[:] = best
    return out + [source for source, _, how in missed if how == "tight"]


def _pace(s, axes, floor):
    """Tie the things of each `tight`, `loose`, `row` and `column` line at one pitch, `floor` px or more. -> [(source, pitch, how)] missed"""
    out = []
    for source, how, things in sorted(s.near, key=lambda q: (q[1] == "even", -len(q[2]))):       # what is asked for, then the longest: it has the least choice
        for n in (0, 1):
            for part in _like(s, axes, n, things) if how == "even" else [things]:
                pairs, before = [(owner(s.form, a), owner(s.form, b)) for a, b in zip(part, part[1:])], axes[n]
                pairs = [(a, b) for a, b in pairs if a in before.i and b in before.i and before.least(a, b) > 0]
                pitch = max([floor * (how == "even" and part[0] in s.form.devs), *(before.least(a, b) for a, b in pairs)]) + (2 * STEP if how == "loose" else 0)
                tries = [(more, 0) for more in range(0, 200, 2 * GRID)] + [(0, GRID)] * (pitch >= WIDE)      # tied to things that are not at one pitch: a wider one, or nearly
                for more, less in tries if pairs else ():
                    ax = axes[n] = before.copy()
                    if all([ax.add(a, b, pitch + more - less, None) and (how == "loose" or ax.add(b, a, -pitch - more, None)) for a, b in pairs]):
                        break
                else:
                    axes[n] = before
                    out += [(source, pitch, how)] if pairs else []
    return out


def _like(s, axes, n, things):
    """`form.like`, where another device that stands in the line between two of them counts too."""
    f, here, over = s.form, axes[n], axes[1 - n]
    if any(t not in here.i for t in things) or here.least(things[0], things[1]) <= 0:
        return []
    return like(f, things, lambda a, b: tuple(d for d in f.devs if d not in things and here.least(a, d) > 0 and here.least(d, b) > 0
                                              and over.least(a, d) == 0 == over.least(d, a)))


def _before(s, axis, t, u):
    """True when what is said so far puts t before u, each where it stands: a transistor at its channel."""
    return s.axes[axis].least(t, u) + s.form.lean(u, axis) - s.form.lean(t, axis) > 0


def _push(s, ways, pair):
    """Take the cheapest of the ways to part two boxes, one the orders already ask for before any other. -> True when something moved"""
    best = None
    for axis, (t, i), (u, j), gap in ways:             # u's side stands `gap` after t's
        if t == u or (axis, t, u, "push") in s.gone:
            continue
        d, ax = -(-(gap + i - j) // GRID) * GRID, s.axes[axis]
        if ax.least(u, t) + d > 0:
            continue
        also = [w[1:3] for w in (_reflected(s, (axis, t, u, False, None), *m) for m in s.even) if w]
        if any(ax.least(b, a) + d > 0 for a, b in also if a in ax.i and b in ax.i):
            continue                                   # its image about an axis has no such room
        if d <= s.form.at[u][axis] - s.form.at[t][axis]:
            continue
        before = _before(s, axis, t, u)
        cost = (axis and not before and s.form.heads.get(t, " ")[0] == "heading", not before, _growth(s, axis, t, u, d) * (1 + axis), (d - (s.form.at[u][axis] - s.form.at[t][axis])) * (1 + axis))      # nothing goes between a heading and its own; a page is wide
        if best is None or cost < best[0]:
            best = (cost, ax, [(t, u), *also], d, axis)
    if best is None:
        s.crowded.append((*pair, ways))
        return False
    s.pushed |= {(best[4], a, b, "push") for a, b in best[2]}
    return any([best[1].add(a, b, best[3], None) for a, b in best[2] if a in best[1].i and b in best[1].i])


def _growth(s, axis, t, u, d):
    """How much longer the page gets with u at least d after t; a gap of things at one pitch is as many gaps as they have."""
    ax, i, j = s.axes[axis], s.axes[axis].i[t], s.axes[axis].i[u]
    more = max(0, max(row[i] for row in ax.far) + d + max(ax.far[j]) - s.long[axis])
    for part in s.paced[axis] if more else ():
        for a, b in zip(part, part[1:]):
            if ax.least(a, t) >= 0 and ax.least(u, b) >= 0:
                return more * (len(part) - 1)
    return more


def _stretching(s):
    """{(axis, thing, thing)}: the orders of the plain drawing on the longest chain of an axis between things that do not face
    each other, one beside the other: they cost length and show nothing."""
    out, span = set(), {}
    for r in rectangles(s.form):
        for t in [r.run] if r.run else r.of:
            old = span.get(t, r.box)
            span[t] = [min(old[0], r.box[0]), min(old[1], r.box[1]), max(old[2], r.box[2]), max(old[3], r.box[3])]
    free = {(n, u, v) for n, u, v in s.soft if (n, v, u) not in s.soft and u in span and v in span and not {u, v} & set(s.form.blocks)
            and (span[u][3 - n] < span[v][1 - n] or span[v][3 - n] < span[u][1 - n])}
    for axis, ax in enumerate(s.axes):
        a, b = max(((a, b) for a in ax.i for b in ax.i), key=lambda p: ax.least(*p))
        long = {t for u, _, v, _ in ax.steps(a, b) if (axis, u, v) in free for t in (u, v)}
        out |= {o for o in free if o[0] == axis and long & {*o[1:]}}
    return out


def _squeezing(s, parting, hurt):
    """{(axis, thing, thing)}: the order of the plain drawing that keeps two boxes from being parted, on the way with the fewest
    such: one of two things the hints have put the other way round, else of those that stood farthest from each other. Where there are none and the two really touch
    (`hurt`), a push, as (axis, thing, thing, "push")."""
    far = lambda o: (_passed(s, *o[:3]), sum(abs(p - q) for p, q in zip(*(s.was.get(t, (0, 0)) for t in o[1:3])) if None not in (p, q)))
    ways = []
    for axis, (t, i), (u, j), gap in parting:
        if t != u:
            on = {(axis, a, b) for a, d, b, source in s.axes[axis].steps(u, t) if source is None}
            there = on & s.soft or hurt and {(*o, "push") for o in on} & s.pushed
            ways += [(not on & s.soft, not _before(s, axis, t, u), len(there), sorted(there))] if there else []
    return {max(min(ways)[3], key=lambda o: (far(o), o))} if ways else set()
