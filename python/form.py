"""What a drawing says, its lengths apart: the normal form that hints edit and that two drawings are compared by.

    read(schema, c) -> Form        of a finished drawing
    differ(a, b)    -> [sentence]  empty when the two are one drawing up to spacing

A drawing of straight wires is: how each symbol is turned; which pins only carry a name or a rail's
sign; the lines of wire (`runs`), each level or upright, with what each joins; and, on either axis,
the order in which devices, marks and lines stand. Every choice of lengths that keeps those gives the
same joints, sides, bends and crossings.

Things are named as a hint names them, in lower case: a device `m1`, its pin `m1.d` (a two-pin part's
`r1.1` and `r1.2`, in the deck's order), a mark at the end of a wire `@out`, a line of wire by its net, `out`;
a net's second line or mark has a word behind a dot, `out.2`.
"""
import collections
from . import symbols
from .custom import TURNS

PINS = {"a": "1", "b": "2"}                            # a two-pin part's, as a hint names them
SIDES = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
WAYS = {v: k for k, v in SIDES.items()}
WORDS = ("column", "left", "row", "above")             # in line, or only before, on x; then on y


class Form:
    """turn {device: (degrees, mirrored)}; said {pin: name | sign | port}, the pins that carry a mark and no
    wire; marks {mark: name | sign | port}; runs {run: (is level, {member})}, a member being a pin, a mark or
    another run; tags {run: name | sign | port}: the mark on a line itself, not at an end of its own; text the px a character of a name takes; quiet {device} that write only their name; blocks {name: (px, px)}: texts of the caller's
    own, by width and height; heads {name: (heading | remark, [thing], px, px)}: the notes that stand over or under things; grounds {net}; snug {pin}: a rail's sign that sits on the pin, no wire between; cross [(device, device)]: pairs whose
    gate wires are drawn as an X: the end of m1's is its point `m1.x`; at {thing: [x, y]}, None on the axis a run has no place on; pins {pin: (device, dx, dy, ex, ey)};
    nets {pin: net}; look {mark on no wire, or pin: the way the name there goes, if not left, or not the
    way the pin looks}; names, ports, rails, held (in a bus) {net}; devs {device: Dev}."""
    __slots__ = ("turn", "said", "marks", "runs", "tags", "cross", "at", "pins", "nets", "devs", "names", "ports", "rails", "held", "look", "text", "quiet", "blocks", "heads", "grounds", "snug")

    def __init__(self, devs, ports=(), rails=(), held=()):
        self.ports, self.rails, self.held = set(ports), set(rails), set(held)
        self.devs, self.turn, self.said, self.marks, self.runs, self.tags = devs, {}, {}, {}, {}, {}
        self.look, self.text, self.quiet = {}, symbols.TEXT, set()
        self.blocks, self.heads, self.grounds, self.snug = {}, {}, set(), set()
        self.cross, self.at, self.pins, self.nets, self.names = [], {}, {}, {}, set(self.ports)

    def stand(self, name, o):
        """Give the device the orientation `o`; its pins move with it."""
        v = self.devs[name]
        self.turn[name] = symbols.turn_of(v, o)
        for p, (dx, dy, ex, ey) in symbols.pins(v, o).items():
            self.pins[pin_name(v, p)] = (name, dx, dy, ex, ey)
        for p, (dx, dy, ex, ey) in symbols.bodies(v, o).items():
            self.pins["%s.%s" % (name, p)] = (name, dx, dy, ex, ey)

    def ways(self, name):
        """The orientations a device can have, the one it has first."""
        v = self.devs[name]
        return [symbols.stand(v, t) for t in [self.turn[name], *(t for t, _ in TURNS)]]

    def looks(self, name, o):
        """{pin: the way it looks} of a device in the orientation `o`."""
        v = self.devs[name]
        return {**{pin_name(v, p): w[2:] for p, w in symbols.pins(v, o).items()}, **{"%s.%s" % (name, p): w[2:] for p, w in symbols.bodies(v, o).items()}}

    def net(self, run):
        """The net of a line of wire: `out.2` is out."""
        if run in self.names:
            return run
        return run.rpartition(".")[0]

    def kind(self, mark):
        """What a mark is when nothing says: the first of a port's net the port, a rail's its sign, else a name."""
        net = self.net(mark[1:])
        return "port" if net in self.ports and mark[1:] == net else "sign" if net in self.rails else "name"

    def pair(self, a, b):
        """Draw the gate wires of a and b, which face each other in one row, as an X. -> why not, or None"""
        a, b = (a, b) if self.pins[a + ".g"][3] > 0 else (b, a)
        (ga, gb), (da, db) = ([self.pins[d + p] for d in (a, b)] for p in (".g", ".d"))
        if self.nets[a + ".g"] != self.nets[b + ".d"] or self.nets[b + ".g"] != self.nets[a + ".d"]:
            return "the gate of each has to be on the drain of the other"
        if (ga[3], gb[3]) != (1, -1) or not da[4] or da[4] != db[4]:
            return "their gates have to look at each other and their drains the same way"
        for d, g, way in ((a, ga, 1), (b, gb, -1)):
            self.pins[d + ".x"] = (d, g[1] + way * SPAN, g[2] + da[4] * SPAN, 0, 0)     # a wire goes on from it any way
            self.nets[d + ".x"] = self.nets[d + ".g"]
        self.cross.append((a, b))

    def unpair(self, net):
        """Take away the X a net is in. -> the nets that were"""
        gone = [p for p in self.cross if net in (self.nets[p[0] + ".g"], self.nets[p[1] + ".g"])]
        self.cross = [p for p in self.cross if p not in gone]
        self.pins = {p: v for p, v in self.pins.items() if not (p.endswith(".x") and any(v[0] in q for q in gone))}
        nets = {self.nets.pop(d + ".x") for q in gone for d in q}
        return nets

    def spot(self, pin):
        """(x, y) of a pin."""
        d, dx, dy, ex, ey = self.pins[pin]
        return self.at[d][0] + dx, self.at[d][1] + dy

    def place(self, thing, axis):
        """Where a pin, a device, a mark or a run stands on an axis (0: x, 1: y); None for a run along it."""
        return self.spot(thing)[axis] if thing in self.pins else self.at[thing][axis] if self.at[thing][axis] is None else self.at[thing][axis] + self.lean(thing, axis)

    def lean(self, thing, axis):
        """How far from its middle a transistor's channel runs: it stands in a column where its current does, not its symbol."""
        if thing not in self.devs or self.devs[thing].kind != "t":
            return 0
        d, s = self.pins[thing + ".d"], self.pins[thing + ".s"]
        return d[1 + axis] if not d[3 + axis] and d[1 + axis] == s[1 + axis] else 0


STUB = 20                                              # px: a mark no further from its pin or its wire stands at it
SPAN = 60                                              # px between the two gates of an X, and its height


def pin_name(v, p):
    """A pin as a hint names it: `m1.d`, `r1.2`, `x1.out`."""
    return "%s.%s" % (v.name.lower(), p if v.kind in ("t", "blk") else PINS[p])


def lines_of(segments):
    """[(level, at, lo, hi)]: the straight lines that touching pieces of one net make up."""
    by = collections.defaultdict(list)
    for (x0, y0), (x1, y1) in segments:
        level = y0 == y1
        by[level, y0 if level else x0].append(tuple(sorted((x0, x1) if level else (y0, y1))))
    out = []
    for (level, at), spans in sorted(by.items()):
        spans.sort()
        lo, hi = spans[0]
        for a, b in spans[1:]:
            if a > hi:
                out.append((level, at, lo, hi))
                lo, hi = a, b
            hi = max(hi, b)
        out.append((level, at, lo, hi))
    return out


def _on(line, x, y):
    level, at, lo, hi = line
    return (y if level else x) == at and lo <= (x if level else y) <= hi


def read(schema, c):
    """The `Form` of a drawing: a schema `draw` filled, `c` its `Ckt`."""
    f = Form({v.name.lower(): v for v in c.devs}, c.port_nets, c.rails, c.members)
    f.text, f.grounds = schema.get("text") or symbols.TEXT, set(c.ground)
    for name, block in (schema.get("asides") or {}).items():
        f.blocks[name] = tuple(block[-2:])
        if len(block) == 4:
            f.at[name] = list(block[:2])
    for d, v in zip(schema["devices"], c.devs):
        name = v.name.lower()
        f.at[name] = [d["x"], d["y"]]
        f.stand(name, d["orient"])
        for p, n in v.nets.items():
            if pin_name(v, p) in f.pins if v.kind in ("t", "blk") or p in PINS else False:
                f.nets[pin_name(v, p)] = n
        for p, n in {**d["nets"], **(d.get("bare") or {})}.items():
            f.nets.setdefault("%s.%s" % (name, p.lower()), n) if "%s.%s" % (name, p.lower()) in f.pins else None
    marks = [(m["net"], {"port": "port"}.get(m["kind"], "sign"), tuple(m["at"])) for m in schema["markers"]]
    marks += [(l["net"], "name", tuple(l["at"])) for l in schema["labels"]]
    looks = {(m["net"], tuple(m["at"])): tuple(m["side"]) for m in schema["markers"] + schema["labels"] if m.get("side")}
    pieces = collections.defaultdict(list)
    slanted = []
    for w in schema["wires"]:
        for a, b in w["segments"]:
            if a[0] != b[0] and a[1] != b[1]:
                slanted.append((w["net"], tuple(a), tuple(b)))
            elif a != b:
                pieces[w["net"]].append((a, b))
    gates = {f.spot(p): p[:-2] for p in f.nets if p.endswith(".g")}
    facing = sorted({gates[q] for _, a, b in slanted for q in (a, b) if q in gates}, key=lambda d: f.at[d])
    for a in facing:
        b = next((d for d in facing if f.at[d][1] == f.at[a][1] and f.spot(d + ".g")[0] - f.spot(a + ".g")[0] == SPAN), None)
        if b is not None:
            f.pair(a, b)
    spots = collections.defaultdict(list)
    for p in f.nets:
        spots[f.spot(p)].append(p)
    for net in sorted({n for n in f.nets.values() if n} | {m[0] for m in marks}):
        _net(f, net, lines_of(pieces.get(net, ())), sorted((m for m in marks if m[0] == net), key=lambda m: (m[1] != "port", m[2][1], m[2][0])),
             {q: [p for p in ps if f.nets[p] == net] for q, ps in spots.items() if any(f.nets[p] == net for p in ps)}, looks)
        f.names.add(net)
    on = {m for _, ms in f.runs.values() for m in ms}
    f.look = {**f.look, **{m: looks[f.net(m[1:]), tuple(f.at[m])] for m in f.marks if m not in on and looks.get((f.net(m[1:]), tuple(f.at[m])), (-1, 0)) not in ((-1, 0), (0, 0))}}
    return f


def blind(f):
    """The circuit of a form with nothing of its drawing: every symbol as it is drawn in its own frame, no wire, no order."""
    g, far = Form(f.devs, f.ports, f.rails, f.held), {d + ".x" for pair in f.cross for d in pair}
    g.nets, g.names, g.text, g.blocks, g.grounds = {p: n for p, n in f.nets.items() if p not in far}, set(f.names), f.text, dict(f.blocks), set(f.grounds)
    for d, v in f.devs.items():
        g.at[d] = [0, 0]
        g.stand(d, symbols._still(v) if v.sym is None else {"turn": (0, 0)})
    return g


def _net(f, net, lines, marks, spots, looks):
    """Read one net: its marks, and its lines with what each joins."""
    joins = {r: {("run", q) for q in lines if q[0] != r[0] and _on(r, *((q[1], r[1]) if r[0] else (r[1], q[1]))) and q[2] <= r[1] <= q[3]} for r in lines}
    for q, ps in spots.items():
        for r in lines:
            if _on(r, *q):
                joins[r] |= {("pin", p) for p in ps}
    for r in lines:                                    # a wire that leaves sideways at a pin joins the one that leaves it straight
        for p in [p for k, p in joins[r] if k == "pin" and f.pins[p][4 if r[0] else 3]]:
            if any(q[0] != r[0] and ("pin", p) in joins[q] for q in lines if ("run", q) in joins[r]):
                joins[r].discard(("pin", p))
    tagged, items = {}, []
    for _, kind, q in marks:
        here = [r for r in lines if _on(r, *q)]
        if not here:
            if q in spots:
                f.said[spots[q][0]] = kind
                way = looks.get((net, q))
                if way and kind != "sign" and any(way) and way != f.pins[spots[q][0]][3:]:
                    f.look[spots[q][0]] = way
            else:
                items.append((kind, q, None))
            continue
        r = next((r for r in here if len(joins[r]) == 1), here[0])
        other = next(iter(joins[r])) if len(joins[r]) == 1 else None
        free = (q[0] if r[0] else q[1]) in r[2:] and len(here) == 1 and q not in spots       # at an end that is only its own
        again = [x for x in lines if x is not r and other in joins[x]] if other else []
        if free and other and other[0] == "pin" and not again and (kind != "port" or r[3] - r[2] <= STUB):
            f.said[other[1]] = kind                    # a pin's own mark, on a stub
        elif free and kind == "name" and other and (other[0] == "run" or again) and r[3] - r[2] <= STUB and (other[0] != "run" or len(joins[other[1]]) > 2):
            tagged[other[1] if other[0] == "run" else again[0]] = kind      # a wire's name, on a stub of its own
            for j in joins.values():
                j.discard(("run", r))
        elif free:
            items.append((kind, q, r))
            joins[r].add(("mark", len(items) - 1))
            continue
        else:
            tagged[r] = kind
            continue
        del joins[r]
        lines = [x for x in lines if x is not r]
    for r in sorted(lines, key=lambda r: not r[0]):    # a leg: a line that only brings a pin to another one. Level ones first,
        if len(joins[r]) == 2 and {k for k, _ in joins[r]} == {"pin", "run"}:        # so that an L has one spelling
            pin, host = next(x for k, x in joins[r] if k == "pin"), next(x for k, x in joins[r] if k == "run")
            if f.pins[pin][3 if r[0] else 4] and host in joins:
                del joins[r]
                joins[host].discard(("run", r))
                joins[host].add(("pin", pin))
                tagged = {host if t == r else t: k for t, k in tagged.items()}
    while any(len(ms) < 2 for ms in joins.values()):   # an end that leads nowhere is no line
        gone = {r for r, ms in joins.items() if len(ms) < 2}
        joins = {r: {m for m in ms if m[0] != "run" or m[1] not in gone} for r, ms in joins.items() if r not in gone}
    names = {}
    for i, (kind, q, r) in enumerate(items):
        names["mark", i] = "@" + net + (".%d" % (i + 1) if i else "")
        f.marks[names["mark", i]], f.at[names["mark", i]] = kind, list(q)
    plain = lambda r: sorted(names.get(m, m[1]) for m in joins[r] if m[0] != "run")
    keep = sorted((r for r in joins if len(joins[r]) > 1), key=lambda r: (-len(joins[r]), not r[0], plain(r), r))
    for i, r in enumerate(keep):
        names["run", r] = net + (".wire%s" % (i + 1 if i else "") if net in f.devs or net in f.blocks else ".%d" % (i + 1) if i else "")     # never a pin's name
    for r in keep:
        run = names["run", r]
        f.runs[run] = (r[0], {names.get(m, m[1]) for m in joins[r] if m[0] != "run" or m in names})
        f.at[run] = [None, r[1]] if r[0] else [r[1], None]
        if r in tagged:
            f.tags[run] = tagged[r]


def owner(form, thing):
    """The device a pin is of; any other thing itself."""
    return form.pins[thing][0] if thing in form.pins else thing


def off(form, thing, axis):
    """(what a pin or a thing moves with on an axis, how far it is from that)"""
    return (form.pins[thing][0], form.pins[thing][1 + axis]) if thing in form.pins else (thing, form.lean(thing, axis))


def order(f, axis):
    """[[things]]: what stands on the axis, first to last, things at one place together."""
    by = collections.defaultdict(list)
    for t in f.at:
        by[f.place(t, axis)].append(t)
    by.pop(None, None)
    return [sorted(by[v]) for v in sorted(by)]


def taps(f, run):
    """[[members]] of a run in the order they come along it, those at one place together."""
    level, members = f.runs[run]
    by = collections.defaultdict(list)
    for m in members:
        by[f.place(m, 0 if level else 1)].append(m)
    return [sorted(by[v]) for v in sorted(by)]


def like(f, things, inside=lambda a, b: ()):
    """[[things]]: those of a line that stand at one pitch: like devices turned the same way, three or more, with the same between
    each two; and marks on no wire, two or more. `inside(a, b)`: what else stands between two."""
    wired = {m for _, ms in f.runs.values() for m in ms}
    kind = lambda t: (f.devs[t].type, f.turn[t]) if t in f.devs else "mark" if t in f.marks and t not in wired else None
    kinds, out = [kind(t) for t in things], []
    for k in dict.fromkeys(k for k in kinds if k):
        mine = [i for i, q in enumerate(kinds) if q == k]
        between = [(*kinds[i + 1:j], *inside(things[i], things[j])) for i, j in zip(mine, mine[1:])]
        part = mine[:1]
        for n, i in enumerate(mine[1:]):
            if n and between[n] != between[n - 1]:
                out.append(part)
                part = part[-1:]
            part.append(i)
        out.append(part)
    return [[things[i] for i in part] for part in out if len(part) > 2 or len(part) == 2 and kinds[part[0]] == "mark"]


def flush(f):
    """[(line of wire, pin)]: pins that look across a line and lie on it, with no short wire between."""
    return sorted((r, p) for r, (level, ms) in f.runs.items() for p in ms if p in f.pins and f.pins[p][3 + level] and f.place(p, int(level)) == f.at[r][int(level)])


def call_as(f, g):
    """Give the lines and the marks of `f` the names they have in `g`, a form of the same drawing."""
    new, taken = {}, {*g.runs, *g.marks}
    ends = lambda q, r: {m for m in q.runs[r][1] if m in q.pins or m in q.marks}
    for near in (True, False):                         # by a pin they share, then by where they run
        for r in g.runs:
            for q in f.runs if r not in new.values() else ():
                if q not in new and f.net(q) == g.net(r) and f.runs[q][0] == g.runs[r][0] and f.at[q] == g.at[r] and (not near or ends(f, q) & ends(g, r)):
                    new[q] = r
                    break
    new.update((q, m) for q in f.marks for m in g.marks if f.net(q[1:]) == g.net(m[1:]) and f.at[q] == g.at[m])
    for q in [*f.runs, *f.marks]:
        if q not in new:
            names = [q, *("%s.%d" % ("@" * (q[0] == "@") + f.net(q.lstrip("@")), i) for i in range(2, 99))]
            new[q] = next(n for n in names if n not in taken and n not in new.values())
    f.runs = {new[r]: (level, {new.get(m, m) for m in ms}) for r, (level, ms) in f.runs.items()}
    f.marks, f.tags, f.at, f.look = ({new.get(k, k): v for k, v in table.items()} for table in (f.marks, f.tags, f.at, f.look))


def beside(f):
    """[(axis, pin, mark)]: marks on no wire that stand level with a pin that looks sideways, or plumb with one that looks up or down."""
    wired, spots = {m for _, ms in f.runs.values() for m in ms}, collections.defaultdict(list)
    for p in f.pins:
        axis = 1 if f.pins[p][3] else 0
        spots[axis, f.spot(p)[axis]].append(p)
    out = []
    for m in sorted(f.marks):
        for axis in (1, 0) if m not in wired else ():
            near = spots.get((axis, f.at[m][axis]))
            if near:
                out.append((axis, min(near, key=lambda p: (abs(f.spot(p)[1 - axis] - f.at[m][1 - axis]), p)), m))
    return out


def differ(a, b, seen=None):
    """What of the drawing `a` the drawing `b` does not have, one sentence each: empty when they are one drawing up
    to spacing. `seen` (a set of pairs) limits the order to those."""
    out = ["%s stands another way" % d for d in a.turn if not same_ways(a, b, d)]
    for what, x, y in (("carries", a.said, b.said), ("is a mark", a.marks, b.marks), ("has on it", a.tags, b.tags), ("looks", a.look, b.look), ("joins", a.runs, b.runs)):
        out += ["%s %s: %s, not %s" % (k, what, _say(x.get(k)), _say(y.get(k))) for k in sorted({*x, *y}) if x.get(k) != y.get(k)]
    out += ["the X of %s and %s" % p for p in a.cross if p not in b.cross]
    out += ["along %s: %s, not %s" % (r, taps(a, r), taps(b, r)) for r in a.runs if a.runs[r] == b.runs.get(r) and taps(a, r) != taps(b, r)]
    lie, lay = ({(p, f.net(r)) for r, p in flush(f)} for f in (a, b))
    out += ["%s lies on its line, not beside it" % p for p, _ in sorted(lie - lay)] + ["%s stands off its line, not on it" % p for p, _ in sorted(lay - lie)]
    out += ["%s %s %s" % (WORDS[2 * axis], p, m) for axis, p, m in beside(a) if b.at.get(m) and p in b.pins and b.spot(p)[axis] != b.at[m][axis]]
    sign = lambda v: (v > 0) - (v < 0)
    for axis in (0, 1):
        both = [t for t in a.at if a.at[t][axis] is not None and b.at.get(t, (None, None))[axis] is not None]
        for i, s in enumerate(both):
            for t in both[i + 1:]:
                was, now = (sign(f.place(t, axis) - f.place(s, axis)) for f in (a, b))
                if was != now and (seen is None or (s, t) in seen or (t, s) in seen):
                    first, then = (s, t) if was >= 0 else (t, s)
                    out.append("%s %s %s" % (WORDS[2 * axis + (was != 0)], first, then))
    return out


def same_ways(a, b, d):
    """True when the device's pins look the same ways in both."""
    return all(b.pins.get(p, (0,) * 5)[3:] == v[3:] for p, v in a.pins.items() if v[0] == d)


def _say(x):
    return "nothing" if x is None else x if isinstance(x, str) else WAYS[x] if isinstance(x[1], int) else "%s: %s" % ("level" if x[0] else "upright", " ".join(sorted(x[1])))
