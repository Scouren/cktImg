"""Shorthands: statements of what a thing is, each defined by the core hints it stands for and nothing else.

    expand(hints, e, copies) -> [Hint]     the written core hints first, then those the shorthands stand for

    string r[14..0]                 parts in series: one tight column, first on top, each joint a wire with its name
    tree x : t[15..0]               switches that join these nets, two by two, on the way to x
    grid a b / c d                  rows of things, a slash between rows
    match a/b c/d e                 b is the image of a about an upright axis, d of c, and e stands on it
    mirror a/b c/d e                the same about a level axis, the first of each above
    match s1 s2 s3                  of stages: what the hints say inside s1 holds inside the others; a line of a net
                                    they share, `x.a` in s1, is `x.a_s2` in s2, and `x.s2` when s1 has one

A hint written by hand beats one a shorthand stands for. `python -m cktimg --expand` prints them, as `core` gives them.
"""
from .hints import Hint, Refused, expand as spread, facing

FLIP = {"match": {"left": "right", "right": "left"}, "mirror": {"up": "down", "down": "up"}}
BACK = {"match": ("row", "left"), "mirror": ("column", "above")}       # the orders an image turns round


def expand(hints, e, copies=()):
    """See the module header. `e` is the `hints.Edit` the names are read in; `copies` [[stage, stage, ...]] the matched stages."""
    out, more = [h for h in hints if h.verb not in SHORT and not _pairs(h)], []
    said = {_key(h) for h in out} - {None}

    def add(h, text, line=None):
        """One core line, unless one by hand says it; the image of a `line` of wire on that same wire goes on with it."""
        new = Hint(text, of=h.text, image=line is not None)
        if _key(new) not in said or line and new.verb == "wire" and new.head == line.head:
            said.add(_key(new)) if new.verb in ("wire", "face") else None
            more.append(new)
    for h in hints:
        try:
            for text in SHORT[h.verb](h, e) if h.verb in SHORT else ():
                add(h, text)
        except Refused as why:
            e.notes.append((h.text, str(why)))
    maps = []
    for h in (h for h in hints if _pairs(h)):
        try:
            maps.append((h, h.verb, _image(h, e), [t for w in _axis(h, e)[1] for t in e.things(w)], None))
            pairs, mids = _axis(h, e)
            for a, b in pairs:
                add(h, "%s %s %s" % (BACK[h.verb][0], a, b))
            e.even.append((h.text, 0 if h.verb == "match" else 1, [(e.things(a)[0], e.things(b)[0]) for a, b in pairs], [t for w in mids for t in e.things(w)],
                           {n: m for n, m in maps[-1][2].items() if n in e.nets}))
        except Refused as why:
            e.notes.append((h.text, str(why)))
    for first, *rest in copies:
        for other in rest:
            a, b = e.stages.get(first, ()), e.stages.get(other, ())
            if len(a) == len(b) and a:
                maps.append((Hint("match %s %s" % (first, other)), None, _nets(e, dict(zip(a, b))), (), other))
    for h, verb, pairs, mids, stage in maps:
        shared = [l for l in out if stage and l.verb == "wire" and l.head and _shared(l, pairs, e)]
        wired = {t for l in shared for w in l.words for t in e.each(w)}
        told = {e.pins.get(t, t) for l in out if l.verb in ("wire", "name", "sign", "port") for w in l.words for t in e.each(w)}
        mine = set(e.nets) - {n for p, n in e.form.nets.items() if p not in told and not p.endswith((".b", ".x"))} - {n for n in e.form.ports if "@" + n not in told}
        for line in sorted((p for l in out + more for p in _parts(l, e)), key=lambda l: l.verb != "wire"):
            if line.verb in COPIED and not _pairs(line):
                text = _copy(line, verb, pairs, mids, e)
                if text and line.verb == "wire" and e.net_of(text.split()[1]) in mine - {e.net_of(line.head[0])}:
                    continue                           # the writer says where every pin of that net goes, and its port
                lines = {l.head[0] for l in out + more if l.verb == "wire" and l.head}
                lines |= {r for r in e.form.runs if e.form.net(r) not in {e.net_of(l) for l in lines}}
                if text and any(w[0] == "@" and w not in e.form.marks and not any(w in l.words for l in out) for w in text.split()[1:]) and line.verb in ("row", "column", "left", "above"):
                    continue                           # by a mark the other side has not
                if text and line.verb != "wire" and any(e.net_of(w) and w not in e.form.pins and w not in lines and w not in e.nets for w in text.split()[1:]):
                    continue                           # it goes by a line of wire the copy has not
                if text and line in shared:            # a line of its own, unless the writer has one for those pins
                    head, colon, tail = text.partition(" : ")
                    if any(w in wired for w in tail.split() if w in e.form.pins):
                        continue
                    run, net = line.head[0], e.net_of(line.head[0])
                    alone = len({t for l in shared if e.net_of(l.head[0]) == net for w in l.words for t in e.each(w) if t in e.form.pins and t.rpartition(".")[0] in pairs}) == 1
                    word = stage if alone else "%s_%s" % (run[len(net) + 1:] or "line", stage)
                    text = "wire %s.%s %s : %s" % (net, word, line.head[1] if len(line.head) > 1 else "", tail)
                if text:
                    add(h, text, line)
        for a, b in e.even[[m[0] for m in maps if m[1]].index(h)][2] if verb else ():      # no word on how they stand: b as the image of a
            if not any(l.verb == "face" and {a, b} & {t for w in l.head for t in e.each(w)} for l in out + more) and {a, b} <= {*e.form.devs}:
                how = ", ".join("%s %s" % (p, FLIP[verb].get(w, w)) for p, w in (q.split() for q in facing(e.form, a).split(", ")))
                add(h, "face %s : %s" % (b, how))
    return out + more


def _parts(line, e):
    """A line that says the same of several things, as a line of each: one may have an image and another none."""
    if line.verb == "face" and len(line.head) and line.words:
        return [Hint("face %s : %s" % (t, line.tail), of=line.of) for w in line.head for t in e.each(w)]
    if line.verb in ("name", "sign", "port", "hide"):
        return [Hint("%s %s%s" % (line.verb, " ".join([*line.head, ": "]) if line.verb != "hide" else "", t), of=line.of) for w in line.words for t in e.each(w)]
    return [line]


def core(hints):
    """The lines that draw the same without a shorthand. A `match` or `mirror` stays, for one thing only: that its pairs stand
    at equal distances from the axis, which no other line says."""
    return list(dict.fromkeys([h.text for h in hints if h.text] + [h.of for h in hints if h.of and "/" in h.of and h.of.split()[0] in FLIP]))


def _pairs(h):
    return h.verb in FLIP and any("/" in w for w in h.words)


def _key(h):
    """What a line settles alone: a face or a line of wire."""
    return (h.verb, h.head[0]) if h.verb == "wire" and h.head else (h.verb, tuple(h.head)) if h.verb == "face" else None


# ---------------------------------------------------------------- what they stand for
def _string(h, e):
    devs = [d for w in h.words for d in e.things(w)]
    f, joints = e.form, []
    if len(devs) < 2:
        raise Refused("string takes two parts or more")
    for d in devs:
        if d not in f.devs or f.devs[d].kind in ("t", "blk"):
            raise Refused("%s has no two ends to string it by" % d)
    for a, b in zip(devs, devs[1:]):
        shared = [(p, q) for p in (a + ".1", a + ".2") for q in (b + ".1", b + ".2") if f.nets[p] == f.nets[q] and f.nets[p] not in f.rails]
        if len(shared) != 1:
            near = [d for d in f.devs if d != a and f.devs[d].kind not in ("t", "blk") and any(f.nets.get(d + p) in (f.nets[a + ".1"], f.nets[a + ".2"]) and f.nets.get(d + p) not in f.rails for p in (".1", ".2"))]
            raise Refused("%s is not in series with %s: they share %s%s" % (a, b, "no net of their own" if not shared else "both ends", "; %s is with %s" % (a, " and ".join(near)) if near else ""))
        joints.append(shared[0])
    out = ["column " + " ".join(devs), "tight " + " ".join(devs)]
    for i, d in enumerate(devs):
        top = joints[i - 1][1] if i else (d + (".2" if joints[0][0].endswith(".1") else ".1"))
        out.append("face %s : %s up" % (d, top[len(d) + 1:]))
    for p, q in joints:
        n = f.nets[p]
        out.append("wire %s upright : %s %s" % (n, p, q))
        elsewhere = sum(m == n for m in f.nets.values()) > 2 or n in f.ports or n in f.held
        out += ["wire %s.tap level : %s @%s" % (n, n, n)] if elsewhere else ["name %s : %s" % (n, n)]
    return out


def _tree(h, e):
    f, root = e.form, " ".join(h.head)
    if e.net_of(root) != root:
        raise Refused("say it as tree net : nets, the net the switches lead to first")
    nets = [n for w in h.words for n in spread(w)]
    ends = {}
    for d, v in f.devs.items():
        if v.kind == "t":
            for p, q in (("d", "s"), ("s", "d")):
                ends.setdefault(f.nets["%s.%s" % (d, p)], []).append((d, p, f.nets["%s.%s" % (d, q)], q))
    out, level, came = [], [(n, None) for n in nets], {}
    for n, _ in level:
        if e.net_of(n) != n:
            raise Refused("%s is not a net" % n)
    columns = []
    while len(level) > 1:
        up, col = [], []
        for n, gone in level:
            ways = [w for w in ends.get(n, ()) if w[0] not in came]
            if len(ways) != 1:
                raise Refused("%d switches lead on from %s: a tree has one" % (len(ways), n))
            d, p, on, q = ways[0]
            came[d] = n
            col.append((d, p, on, q, n, gone))
        for i, (d, p, on, q, n, gone) in enumerate(col):
            mate = [c for c in col if c[2] == on]
            if len(mate) != 2:
                raise Refused("%s is joined by %s, not by two" % (on, " ".join(c[0] for c in mate)))
            first = mate[0][0] == d
            out.append("face %s : %s left, g %s" % (d, p, "up" if first else "down"))
            out.append("name %s : %s.g" % (f.nets[d + ".g"], d))
            if first:
                up.append((on, d))
                out.append("wire %s upright : %s.%s %s.%s" % (on, d, q, mate[1][0], mate[1][3]))
                out.append("above %s %s %s" % (d, on + (".on" if len(level) > 2 else ".out"), mate[1][0]))      # what goes on starts between the two
            out.append("%s %s : %s.%s" % ("port" if n in f.ports else "name", n, d, p) if gone is None else "wire %s.on level : %s %s.%s" % (n, n, d, p))
            out += [] if gone is None else ["name %s : %s.on" % (n, n)]
        columns.append([c[0] for c in col])
        level = up
    if level[0][0] != root:
        raise Refused("they lead to %s, not to %s" % (level[0][0], root))
    out += ["column " + " ".join(c) for c in columns] + ["left %s %s" % (a[0], b[0]) for a, b in zip(columns, columns[1:])]
    out.append("wire %s.out level : %s @%s" % (root, root, root))
    return out


def _grid(h, e):
    rows = [r.split() for r in " ".join(h.words).split("/")]
    rows = [[t for w in r for t in e.each(w)] for r in rows]
    if len({len(r) for r in rows}) != 1:
        raise Refused("its rows are not of one length: %s" % ", ".join(str(len(r)) for r in rows))
    return ["row " + " ".join(r) for r in rows] + ["column " + " ".join(c) for c in zip(*rows) if len(c) > 1]


SHORT = {"string": _string, "tree": _tree, "grid": _grid}
COPIED = ("row", "column", "left", "above", "face", "wire", "name", "sign", "port", "hide", "tight", "loose")


# ---------------------------------------------------------------- images and copies
def _image(h, e):
    """{thing: its image} of a line `match a/b c/d e`, the nets their pins are on with them; one on the axis is its own."""
    pairs, mids = _axis(h, e)
    swap = {}
    for a, b in pairs + [(m, m) for m in mids]:
        (s,), (t,) = e.things(a), e.things(b)
        if s in e.form.pins or t in e.form.pins:
            raise Refused("%s is a pin: it takes devices, ports and names" % (s if s in e.form.pins else t))
        swap[s], swap[t] = t, s
    return _nets(e, swap)


def _shared(line, pairs, e):
    """True for a line of wire whose net the copy is on too."""
    net = e.net_of(line.head[0])
    return net is not None and pairs.get(net, net) == net


def _nets(e, devs):
    """`devs` and the nets that go with them: the net of a pin with that of its image."""
    f, out = e.form, dict(devs)
    for a, b in devs.items():
        if a in f.devs and b in f.devs and f.devs[a].type != f.devs[b].type:
            raise Refused("%s and %s are not alike" % (a, b))
        for p in [p for p in f.pins if f.pins[p][0] == a]:
            q = b + p[len(a):]
            if q in f.pins and f.nets.get(p) and f.nets.get(q):
                out.setdefault(f.nets[p], f.nets[q])
    return out


def _axis(h, e):
    """The pairs a line `match a/b c/d e` names, and the things on its axis."""
    pairs, mids = [], []
    for w in h.words:
        a, slash, b = w.partition("/")
        if slash:
            pairs += zip(e.each(a), e.each(b))
        else:
            mids += e.each(w)
    return pairs, mids


def _copy(line, verb, pairs, mids, e):
    """The line said of the images: None when it speaks of something that has none, or says the same."""
    def one(w):
        at = "@" if w[0] == "@" else ""
        core = e.pins.get(w, w[len(at):])
        if core in pairs:                              # a port has an image only where the other net has a port too
            return at + pairs[core] if not at or core not in e.form.ports or pairs[core] in e.form.ports else None
        head, _, tail = core.rpartition(".")
        if head not in pairs:
            return None
        new, nets = at + pairs[head] + "." + tail, e.form.nets
        want = pairs.get(nets.get(core), nets.get(core))
        if new in e.form.pins and nets.get(new) != want:       # a block on the axis: its other pin of the two
            other = [p for p, n in nets.items() if n == want and e.form.pins[p][0] == pairs[head]]
            return other[0] if len(other) == 1 else None
        return new
    words = line.words if line.verb == "face" else [t for w in line.words for t in e.each(w)]
    head = line.head[:1] if line.verb == "wire" else [t for w in line.head for t in e.each(w)]
    if line.verb == "wire" and verb and (line.head[1:] == ["level"]) == (verb == "match"):       # it runs the way an image is turned round
        words = [w for w in words[::-1] if w[0] != "@" or one(w) != w]
    new = [one(w) or (w if verb is None and w in e.nets else None) for w in head]
    if line.verb == "face":                            # pin side, pin side: the sides are turned over; not of what stands on the axis
        new = [n for n, w in zip(new, head) if n != w] or [None]
        flip = FLIP.get(verb, {})
        said = [w if i % 2 == 0 else flip.get(w.rstrip(","), w.rstrip(",")) + "," * w.endswith(",") for i, w in enumerate(words)]
    else:
        said = [one(w) for w in words]
    if None in new or None in said or sorted(new + said) == sorted(head + words):
        return None
    if line.verb in ("row", "left", "column", "above", "tight", "loose"):
        if any(t == w and t not in mids for t, w in zip(said, words)):
            return None                                # it goes by something beside the axis
        if verb and set(said) & set(words) - set(mids):
            return None                                # it orders the two halves: its image would be its opposite
        said = said[::-1] if verb and line.verb in BACK[verb] else said
    if line.verb == "wire":
        new += line.head[1:]
    return "%s %s" % (line.verb, " ".join(new + [":"] * bool(new) + said))
