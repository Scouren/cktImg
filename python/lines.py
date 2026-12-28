"""A placed form as the core hints that say all of it: the inverse of `hints.edit`.

    write(form) -> [line]      drawn from these alone it is the same drawing up to spacing
"""
import re
from .form import WAYS, beside, flush, like, off, order, taps
from .hints import ORDERS, expand, facing, ranged
from .settle import _put, skeleton


def write(form, given=(), orders=()):
    """The lines that say the whole of a placed form: how each device faces, what is wired and named, both orders. `given`: core
    hints, and `orders` as an `Edit` has them, that shorthands say already: only what they leave."""
    says = lambda *verbs: {t for h in given if h.verb in verbs for w in h.words for t in expand(w)}
    faced = {t: h.tail for h in given if h.verb == "face" for w in h.head for t in expand(w)}
    marked, wires = says("name", "sign", "port"), {}
    for h in (h for h in given if h.verb == "wire"):
        for r, m in ((h.head[0], w) for w in h.words):
            wires.setdefault(r, set()).add(m)
            wires.setdefault(m, set()).add(r)
    counted = lambda t: [(0, int(q), "") if q.isdigit() else (1, 0, q) for q in re.split(r"(\d+)", t) if q]
    faces = {}
    for d in (d for d in form.devs if faced.get(d) != facing(form, d)):      # one that is said in part only is said in full
        faces.setdefault(facing(form, d), []).append(d)
    for m, way in sorted(form.look.items(), key=lambda q: counted(q[0])):
        faces.setdefault(WAYS[way], []).append(m)
    out = ["face %s : %s" % (" ".join(ds), how) for how, ds in faces.items()]
    for kind in ("name", "sign", "port"):
        nets = {}
        for p in sorted((p for p, k in form.said.items() if k == kind and p not in marked), key=counted):
            nets.setdefault(form.nets[p], []).append(p)
        few = [p for ps in nets.values() if len(ps) < 3 for p in ps]
        out += ["%s %s : %s" % (kind, n, " ".join(ps)) for n, ps in sorted(nets.items()) if len(ps) > 2]
        out += ["%s : %s" % (kind, " ".join(sorted(few, key=counted)))] if few else []
    for r, (level, members) in ((r, v) for r, v in form.runs.items() if wires.get(r) != v[1]):
        out.append("wire %s %s : %s" % (r, "level" if level else "upright", " ".join(m for row in taps(form, r) for m in row)))
    out += ["cross %s %s" % pair for pair in form.cross]
    said = {}
    for t, kind in sorted(form.tags.items()) + [(m, k) for m, k in sorted(form.marks.items()) if k == "sign" or k != form.kind(m)]:
        if t in marked:
            continue
        said.setdefault((kind, form.net(t.lstrip("@"))), []).append(t)
    out += ["%s %s : %s" % (*k, " ".join(ts)) for k, ts in said.items()]
    s, pairs = skeleton(form), {v: [] for v in ORDERS}
    at = lambda t, axis: form.place(t, axis)
    for axis, a, b, tie, _ in orders:
        _put(s, axis, a, b, tie, "x")

    def need(axis, a, b, tie):
        """Say it unless what is said already gives it."""
        s_, (u, i), (v, j) = s.axes[axis], off(form, a, axis), off(form, b, axis)
        if u not in s_.i or v not in s_.i or u == v:
            return
        if (s_.least(u, v) == i - j == -s_.least(v, u)) if tie else s_.least(u, v) > i - j:
            return
        other = 1 - axis
        if tie:
            first = [at(t, other) for t in (a, b)]
            if None not in first and first[0] > first[1]:
                a, b = b, a
            pairs[("column", "row")[axis]].append((a, b))
            if None not in first:
                _put(s, other, a, b, False, "x")
        else:
            pairs[("left", "above")[axis]].append((a, b))
        _put(s, axis, a, b, tie, "x")
    for line in paced(form):                           # like things at one pitch: a line of their own says so
        out.append(" ".join(line))
        axis = ORDERS[line[0]][1]
        for a, b in zip(line[1:], line[2:]):
            _put(s, 1 - axis, a, b, True, "x")
            _put(s, axis, a, b, False, "x")
    for axis, p, m in [*beside(form), *((int(form.runs[r][0]), p, r) for r, p in flush(form))]:
        need(axis, p, m, True)
    for axis in (0, 1):
        rows = order(form, axis)
        for row in rows:
            row.sort(key=lambda t: (at(t, 1 - axis) is None, at(t, 1 - axis) or 0, t))
            for a, b in zip(row, row[1:]):
                need(axis, a, b, True)
    for axis in (0, 1):
        rows = order(form, axis)
        for a, b in zip(rows, rows[1:]):
            s_, (u, v) = s.axes[axis], min(((u, v) for u in a for v in b), key=lambda p: (p[0] in form.runs, p[1] in form.runs))
            need(axis, u, v, False)
    for r, (level, _) in form.runs.items():
        rows = taps(form, r)
        for row in rows:
            for a, b in zip(row, row[1:]):
                need(0 if level else 1, a, b, True)
        for a, b in zip(rows, rows[1:]):
            need(0 if level else 1, a[0], b[0], False)
    for verb, (tie, axis) in ORDERS.items():
        out += ["%s %s" % (verb, " ".join(part)) for chain in chains(pairs[verb]) for part in ([chain] if tie is None else _unpaced(form, axis, chain))]
    return [" ".join(ranged(l.split())) if not l.startswith("cross") else l for l in out]


def _unpaced(form, axis, chain):
    """The line, cut where it would say that things stand at one pitch which do not."""
    out, part = [], []
    for t in chain:
        part.append(t)
        for q in like(form, part) if len(part) > 2 else ():
            gaps = [form.at[b][axis] - form.at[a][axis] for a, b in zip(q, q[1:])]
            if len(set(gaps)) > 1:
                out.append(part[:-1])
                part = part[-2:]
                break
    return out + [part]


def paced(form):
    """[[row | column, thing, ...]]: three like devices or more, turned the same way, and marks on no wire, that stand in one line at
    one pitch."""
    wired, sets, out = {m for _, ms in form.runs.values() for m in ms}, {}, []
    for t, at in form.at.items():
        if t in form.devs or t in form.marks and t not in wired:
            for axis, verb in ((0, "row"), (1, "column")):
                sets.setdefault((verb, (form.devs[t].type, form.turn[t]) if t in form.devs else "mark", at[1 - axis]), []).append((at[axis], t))
    for (verb, kind, _), line in sets.items():
        line.sort()
        gaps, i = [b[0] - a[0] for a, b in zip(line, line[1:])], 0
        while i < len(gaps):
            n = next((j for j in range(i, len(gaps)) if gaps[j] != gaps[i]), len(gaps))
            if n - i > 1:
                out.append([verb, *(t for _, t in line[i:n + 1])])
            i = n
    return out


def chains(pairs):
    """Pairs as the fewest long lines, greedily."""
    after, into, out = {}, {}, []
    for a, b in dict.fromkeys(pairs):
        after.setdefault(a, []).append(b)
        into[b] = into.get(b, 0) + 1
    while any(after.values()):
        at = next((a for a in after if after[a] and not into.get(a)), None) or next(a for a in after if after[a])
        line = [at]
        while after.get(line[-1]):
            nxt = after[line[-1]].pop(0)
            into[nxt] -= 1
            line.append(nxt)
        out.append(line)
    return out
