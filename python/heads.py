"""Where the notes stand among the orders of the solver: a heading over its things, a remark under its device.

    tie(s)      s: a `settle.Settled` with every order in it, and provisional places
"""
from .form import owner
from .ink import GRID, STEP
from .paths import NO
from .room import rectangles


def tie(s):
    """Each heading goes above the things it is over, at their left end, and each remark under its device, beside the wires that
    go on from there. What stood over the things stands over the heading: it makes room."""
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
        under = {run for run, _ in _reached(s, things, at[top][1] + own[top][1]) if kind == "heading" and (run, at[top][1]) in met}
        for run in sorted(under):
            down.add(name, run, high + gap, None)      # it is theirs: the heading goes above, level with those beside it
        things = [t for t in things if t in own]
        wires = _onward(s, things, kind, min([at[t][1] + own[t][1] for t in things] + [at[r][1] for r in under]) if kind == "heading" else max(at[t][1] + own[t][3] for t in things), under)
        for x, (t, i), after in _starts(s, (left, own[left][0] // GRID * GRID), wires):
            if not after or _between(s, (t, i), after[0]) >= wide + gap:
                break
        over.tie(t, name, i, None)
        for u, j in after[:1]:
            over.add(name, u, wide + gap - j, None)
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


def _onward(s, things, kind, edge, under):
    """[(thing, px)]: the wires that go on from these things past their upper edge, past the lower one for a remark, by what they
    move with. `under`: the lines the note stands above."""
    f, out = s.form, set()
    past = (lambda y: y < edge) if kind == "heading" else (lambda y: y > edge)
    for run, (level, ms) in f.runs.items():
        pins = [m for m in ms if m in f.pins and owner(f, m) in things]
        if level and run not in under and past(f.at[run][1]):
            out |= {(f.pins[p][0], f.pins[p][1]) for p in pins if f.pins[p][4] * (1 if kind == "remark" else -1) > 0}
        elif not level and pins and any(past(f.place(m, 1)) for m in ms):
            out.add((run, 0))
    on, way = {m for _, ms in f.runs.values() for m in ms}, 1 if kind == "remark" else -1
    inner = lambda d, x: any(u != d and (f.at[u][1] - f.at[d][1]) * way > 0 and abs(f.at[u][0] - x) < STEP for u in things if u in f.devs)
    out |= {(d, dx) for p, (d, dx, _, _, ey) in f.pins.items() if d in things and p in f.nets and p not in on and p not in f.said and p[-2:] not in (".b", ".x")
            and ey * way > 0 and not inner(d, f.at[d][0] + dx)}                                       # the router will go on from there
    return sorted(out, key=lambda w: f.at[w[0]][0] + w[1])


def _starts(s, first, wires):
    """(x, (thing, px), the wires after it): where a note could start, from the left: at the left end, or beside each wire."""
    at = lambda w: s.form.at[w[0]][0] + w[1]
    wires = [w for w in wires if at(w) >= at(first) and s.axes[0].least(w[0], first[0]) + first[1] - w[1] < 0]
    yield at(first), first, wires
    for n, (t, i) in enumerate(wires):
        yield at((t, i)), (t, i + GRID), wires[n + 1:]


def _between(s, a, b):
    """The px from one point to another there will be at least; what there is now when nothing says."""
    far = s.axes[0].least(a[0], b[0]) if a[0] != b[0] else 0
    return (far if far > NO else s.form.at[b[0]][0] - s.form.at[a[0]][0]) + b[1] - a[1]


def _reached(s, things, edge):
    """[(line, x)]: the level lines above the upper edge of these things that their pins go up to, with nothing else between, and where."""
    f = s.form
    up = [(r, f.place(m, 0)) for r, (level, ms) in f.runs.items() if level and f.at[r][1] < edge for m in ms if m in f.pins and owner(f, m) in things]
    return [(r, x) for r, x in up if not any(f.at[r][1] < f.at[t][1] < edge and abs(f.at[t][0] - x) < STEP for t in f.devs if t not in things)]
