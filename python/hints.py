"""Hints: the statements that say how a drawing is arranged, never in lengths.

    split(text)            -> (the lines of `controls`, [Hint])
    edit(form, hints, c)   -> Edit    the normal form of the plain drawing with what the hints name replaced
    write(form)            -> [line]  the hints that say all of a drawing

    row a b c          level with each other, from the left        left a b c      order only
    column a b c       in one line, from the top                   above a b c     order only
                       (like things in a row or a column stand at one pitch)
    face d e : pin side, pin side                                  sides are left right up down; `face @out m1.g : right`: which
                                                                   way the name of a port on no wire, or at a pin, goes
    wire net[.word] level|upright : members                        one straight line of wire and what it joins
    name net : pins    sign net : pins    port net : pins          a name, a rail's symbol, the port at each;
                                                                   `name : pins`: each pin its own net's
    cross a b                                                      the two gate wires of a latch as an X; `a.x` is the end of a's
    parallel m[0..5]                                               equal devices in parallel as one symbol, `m[0..5]`
    hide m1.b r1.text bias.box                                     a body pin, all a part writes but its name, a stage's box
    note : words       note over a b : words                       a title over the page; a heading over things
    note a : words                                                 small, under one device
    bus [word :] nets                                              nets drawn as one thick wire, and a word for it
    tight a b c        loose a b c                                 as near as they go, at one pitch; more room than they need

A thing is a device `m1`, a pin `m1.d` `r1.2`, a mark at a wire's end `@out`, a line of wire by its net `out`
(a second one `out.word`), a stage; `r[1..4]` is four of them. Case does not matter.
"""
import re
from .form import SIDES, WAYS, pin_name

VERBS = ("row", "column", "left", "above", "face", "wire", "name", "sign", "port", "cross", "parallel", "hide", "tight", "loose",
         "string", "tree", "grid", "note", "bus")
ORDERS = {"row": (1, 0), "column": (0, 1), "left": (None, 0), "above": (None, 1)}      # (the axis they tie, the one they order)


class Hint:
    """One statement: verb, head (the words before the colon), words (those after it, or all), text as written; of, the
    shorthand it stands for; image: it is a line of the writer's said of the other side, and gives way to what is written there."""
    __slots__ = ("verb", "head", "words", "text", "of", "tail", "image")

    def __init__(self, text, of=None, image=False):
        self.of, self.image = of, image
        self.text = " ".join(text.split())
        self.verb, _, rest = self.text.partition(" ")
        head, colon, tail = ("", ":", rest[1:].strip()) if rest[:1] == ":" else rest.partition(" : ")
        self.tail = tail                               # as written: a note's words
        self.verb, self.head, self.words = self.verb.lower(), head.lower().split() if colon else [], (tail if colon else rest).lower().split()


class Refused(Exception):
    """A hint that cannot be shown: why, in circuit terms."""


def split(text):
    """The lines `controls.parse` reads, and the hints."""
    old, new = [], []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        line = line[2:].strip() if line.startswith("*@") else line
        verb = line.split(" ")[0].lower()
        (new if verb in VERBS or verb in ("match", "mirror") and "/" in line else old).append(raw)
    return "\n".join(old), [Hint(re.sub(r"^\s*\*@", "", raw).split("#", 1)[0]) for raw in new]


def expand(word):
    """The things a word stands for: `r[2..0]` is r2 r1 r0, `x[0..1].in` is x0.in x1.in."""
    m = re.fullmatch(r"(.*?)\[(\d+)\.\.(\d+)\](.*)", word)
    if not m:
        return [word]
    a, b = int(m[2]), int(m[3])
    return [w for i in (range(a, b + 1) if a <= b else range(a, b - 1, -1)) for w in expand(m[1] + str(i) + m[4])]


class Edit:
    """What the hints make of a form: asked {pin or mark} by a name, a sign or a port line, hidden {body pin}, mine {mark}: those the hints speak of, touched {net} by a name line, words [(things, note, title | heading | remark, line)], faced {device: [({pin: way}, hint)]}, claimed
    {pin: (a wire | a name | a sign | a port, hint)}, drawn {run: (level | upright, hint)},
    orders for
    `settle`, even [(hint, axis, pairs, things on it, nets)] at equal distances, near [(hint, tight | loose | even, things)], `named` {net} the hints wire, `open` {net: [pins and marks]}
    the router still has to join, was {net: {mark: kind}} what the plain drawing had at its wires' ends, notes [(hint text, why it is refused)]."""

    def __init__(self, form, c, stages=()):
        self.form, self.c, self.stages = form, c, dict(stages)
        self.orders, self.named, self.open, self.notes, self.was = [], {}, {}, [], {}
        self.nets = {n for n in form.nets.values() if n} | set(c.port_nets)
        self.pins, self.asked, self.hidden = {}, set(), set()
        self.words, self.faced, self.claimed, self.drawn = [], {}, {}, {}
        self.even, self.near, self.hints, self.mine, self.touched, self.meek = [], [], [], set(), set(), set()
        for d, v in zip(c.h["devices"], c.devs):
            name, keys = v.name.lower(), list(d["terminals"])
            given = (d.get("symbol") or {}).get("names") or {}
            own = list("ab") if v.kind not in ("t", "blk") else {"D": "d", "G": "g", "S": "s", "B": "b", "C": "d", "E": "s"} if v.kind == "t" else None
            for i, k in enumerate(keys):
                p = (own[i] if i < 2 else k.lower()) if isinstance(own, list) else ("g" if d["type"] in ("npn", "pnp") and k == "B" else own.get(k, k.lower())) if own else k.lower()
                pin = pin_name(v, p) if p in ("a", "b") and i < 2 or v.kind in ("t", "blk") else "%s.%s" % (name, p)
                for alias in (k, given.get(k, k), k.split("[")[0]):
                    self.pins.setdefault("%s.%s" % (name, alias.lower()), pin)
                self.pins[pin] = pin
        self.pins.update({p: p for p in form.pins})

    # ---------------------------------------------------------------- names
    def things(self, word):
        """The things a word names. Raises Refused for one that is not there."""
        out = []
        for w in self.each(word):
            if not self.knows(w):
                raise Refused("nothing is named %s%s" % (w, self._near(w)))
            t = self.pins.get(w, w) if w not in self.form.devs else w
            if t in self.pins and t not in self.form.pins and t not in self.nets:
                raise Refused("%s is not drawn: the symbol has no such pin%s" % (w, self._near(w)))
            out.append(t)
        return out

    def knows(self, w):
        """True for the name of one thing."""
        return w in self.form.devs or w in self.form.blocks or w in self.stages or w in self.pins or self.net_of(w) or w[:1] == "@" and self.net_of(w[1:])

    def each(self, word):
        """The names a word stands for: itself when a thing has it (`m[0..5]`, one symbol), else its range."""
        return [word] if self.knows(word) else expand(word)

    def net_of(self, thing):
        """The net a line of wire or a mark (without its @) belongs to, or None."""
        head, dot, tail = thing.rpartition(".")
        return thing if thing in self.nets else head if dot and head in self.nets and thing not in self.pins else None

    def line(self, word):
        """The name of a line of wire: that of its net, or `r1.wire` when a device has that name."""
        return word + ".wire" if word in self.nets and (word in self.form.devs or word in self.form.blocks) else word

    def _near(self, w):
        head = w.rpartition(".")[0]
        if head in self.form.devs:
            return "; the pins of %s are %s" % (head, " ".join(sorted({p.rsplit(".", 1)[1] for p in self.form.pins if self.form.pins[p][0] == head})))
        return ""

    # ---------------------------------------------------------------- what stands how
    def face(self, h):
        """Turn devices so that their pins look the ways said, or the names of marks on no wire."""
        for d in (t for w in h.head for t in self.things(w)):
            if d[0] == "@" and " ".join(h.words) in SIDES:
                self.mark(d, self.net_of(d[1:]))
                self.form.look[d], self.faced[d] = SIDES[h.words[0]], []
            elif d in self.form.pins and " ".join(h.words) in SIDES:
                self.form.look[d], self.faced[d] = SIDES[h.words[0]], []
            else:
                self._turn(d, h)

    def _turn(self, d, h):
        if d not in self.form.devs:
            raise Refused("%s is not a device" % d)
        want = {}
        for pair in " ".join(h.words).split(","):
            pin, side = (pair.split() + ["", ""])[:2]
            pin = self.pins.get("%s.%s" % (d, pin))
            pin = pin if pin in self.form.pins else None
            if pin is None or side not in SIDES:
                raise Refused("say it as pin side, pin side" + (self._near(d + ".") if pin is None else "; a side is left, right, up or down"))
            want[pin] = SIDES[side]
        said = self.faced.setdefault(d, [])
        for before, text in said:                      # both hold, or the later is refused; a shorthand's just gives way
            if not any(all(ways[p] == w for p, w in [*before.items(), *want.items()]) for o in self.form.ways(d) for ways in [self.form.looks(d, o)]):
                if h.of:
                    return None
                raise Refused("against `%s`: no way to turn %s has both" % (text, d))
        said.append((dict(want), h.of or h.text))
        want.update((p, w) for before, _ in said for p, w in before.items())
        now = self.form.looks(d, self.form.ways(d)[0])
        fit = [(o, ways) for o, ways in ((o, self.form.looks(d, o)) for o in self.form.ways(d)) if all(ways[p] == w for p, w in want.items())]
        if fit:                                        # the other pins go on looking as they did where they can
            return self.form.stand(d, max(fit, key=lambda q: sum(q[1][p] == w for p, w in now.items()))[0])
        raise Refused("no way to turn %s has %s" % (d, ", ".join("%s %s" % (p, WAYS[w]) for p, w in want.items())))

    def _clear(self, net):
        """The first hint that wires a net takes the plain drawing's lines of it away."""
        f = self.form
        if net not in self.named:
            for other in f.unpair(net) - {net}:        # an X is of two nets: both are drawn anew
                self._clear(other)
            self.was[net] = {m: f.marks.pop(m) for m in list(f.marks) if f.net(m[1:]) == net and m not in self.mine}
            self.named[net] = {p for p, n in f.nets.items() if n == net and p not in f.said and not p.endswith(".b")}
            for r in [r for r in f.runs if f.net(r) == net]:
                del f.runs[r]
                if r not in self.asked:
                    f.tags.pop(r, None)

    def _pins_on(self, net, words):
        out = []
        for t in (t for w in words for t in self.things(w)):
            if t in self.form.pins:
                if self.form.nets.get(t) != net:
                    raise Refused("%s is on %s, not on %s" % (t, self.form.nets.get(t), net))
            elif self.line(t) != t:
                t = self.line(t)
            elif t in self.form.devs or t in self.stages:
                raise Refused("%s is a device: say which of its pins" % t)
            elif self.net_of(t.lstrip("@")) != net:
                raise Refused("%s is not of net %s" % (t, net))
            out.append(t)
        return out

    def wire(self, h):
        """One line of wire: what the plain drawing had for these pins goes."""
        run, way = (h.head + ["", ""])[:2]
        run, net = self.line(run), self.net_of(run)
        if net is None or way not in ("level", "upright"):
            raise Refused("say it as wire net level : members, or upright" if net else "no net is named %s" % run)
        members = self._pins_on(net, h.words)
        for other, (before, text) in self.drawn.items():
            if other != run and before == way and (other in members or run in self.form.runs.get(other, (0, ()))[1]):
                if h.of:
                    h.text = ""
                    return
                raise Refused("against `%s`: %s and %s are both %s, and only a level and an upright line join" % (text, other, run, way))
        if self.drawn.get(run, (way,))[0] != way or not self._claim("a wire", [m for m in members if m in self.form.pins], h):
            if h.of:
                h.text = ""
                return
            raise Refused("against `%s`: a line is level or upright; another line of the net is %s.word" % (self.drawn[run][1], net))
        self.drawn[run] = (way, h.of or h.text)
        self._clear(net)
        for m in members:
            if m in self.form.pins:
                gate = {m[:-2] + ".g"} - self.asked if m.endswith(".x") else set()
                for p in {m, *gate}:                   # the end of an X is wired: so is its gate, unless a line names it
                    self.form.said.pop(p, None)
                    self.named[net].discard(p)
            elif m[0] == "@":
                self.mark(m, net)
        level, before = self.form.runs.get(run, (way == "level", set()))
        self.form.runs[run] = (way == "level", before | set(members) - {run})
        for q in members:                              # a line that joins a line is joined by it
            if self.net_of(q) == net and q not in self.form.pins and q[0] != "@":
                level, before = self.form.runs.get(q, (way != "level", set()))
                self.form.runs[q] = (level, before | {run})
        for i, m in enumerate(members):                # a mark stands at the end of the line it is written at
            if m[0] == "@" and i in (0, len(members) - 1):
                self.orders += [(0 if way == "level" else 1, *((m, x) if i == 0 else (x, m)), False, h.of or h.text) for x in members if x[0] != "@"]

    def _claim(self, how, pins, h):
        """Each pin is on a wire, or carries one kind of mark, by the first line that says so. -> False for a shorthand that
        says otherwise: it gives way; a written line is refused."""
        for p in pins:
            before, text = self.claimed.get(p, (how, None))
            if before != how:
                if h.of:
                    return False
                raise Refused("against `%s`: %s has %s there" % (text, p, before))
        self.claimed.update((p, (how, h.of or h.text)) for p in pins)
        return True

    def mark(self, m, net, kind=None):
        """A mark at a wire's end, or on its own: the port of the net when it has one and this is the first."""
        f = self.form
        if m not in self.mine:                         # the plain drawing's own way with it does not count
            self.mine.add(m)
            f.look.pop(m, None)
            f.marks.pop(m, None) if net in f.rails else None       # a rail's sign there: the port, if it is one
        f.marks[m] = kind or f.marks.get(m) or f.kind(m)

    def cross(self, h):
        """The X of a cross-coupled pair."""
        if len(h.words) != 2 or any(d + ".g" not in self.form.pins for d in h.words):
            raise Refused("cross takes two transistors")
        for d in h.words:
            self._clear(self.form.nets[d + ".g"])
        why = self.form.pair(*h.words)
        if why:
            raise Refused(why)
        for d in h.words:
            self.pins[d + ".x"] = d + ".x"
            self.named[self.form.nets[d + ".g"]].discard(d + ".g")

    def said(self, h):
        """name, sign, port: the pins carry it and no wire; with no net said, each pin that of its own."""
        if not h.head:
            every, left = [t for w in h.words for t in self.things(w)], []
            for p in every:
                net = self.form.nets.get(p) if p in self.form.pins else self.net_of(p.lstrip("@"))
                if not net:
                    raise Refused("%s is not a pin with a net" % p)
                one = Hint("%s %s : %s" % (h.verb, net, p), of=h.of)
                self.said(one)
                left += one.words
            if len(left) < len(every):                 # what a written line says otherwise it says no more
                h.text = "%s : %s" % (h.verb, " ".join(left)) if left else ""
            return
        net = self.net_of(" ".join(h.head))
        if net is None:
            raise Refused("no net is named %s" % " ".join(h.head))
        self.touched.add(net)
        for t in self._pins_on(net, h.words):
            f = self.form
            if t in f.pins and not self._claim("a " + h.verb, [t], h):
                h.words = [w for v in h.words for w in self.things(v) if w != t]
                h.text = "%s %s : %s" % (h.verb, net, " ".join(h.words)) if h.words else ""
                continue
            self.asked.add(t)
            if t in f.pins:
                if any(t in ms for r, (_, ms) in f.runs.items() if f.net(r) == net):
                    self._clear(net)
                self.named.get(net, set()).discard(t)
                f.said[t] = h.verb
                f.snug |= {t} if h.verb == "sign" else set()
            elif t[0] == "@":
                self.mark(t, net, h.verb)
            else:
                f.tags[t] = h.verb

    def note(self, h):
        """Words over the page; over stages, several devices or `over` one; or small under one device."""
        over = h.head[:1] == ["over"]
        devs = [d for w in h.head[over:] for t in self.things(w) for d in self.stages.get(t, [t])]
        for d in devs:
            if d[0] == "@":
                self.mark(d, self.net_of(d[1:]))
            elif d not in self.form.devs:
                raise Refused("a note is about devices, ports, stages or the page, and %s is none" % d)
        self.words.append((devs, h.tail, "title" if not devs else "heading" if over or len(devs) > 1 or h.head[0] in self.stages else "remark", h.text))

    def hide(self, h):
        """`m1.b`: the body of a transistor is not drawn, its symbol has three terminals; `r1.text`: all it writes but its
        name; `bias.box`: the box of a stage."""
        for w in list(h.words):
            for d in (d for d in expand(w.rpartition(".")[0]) if w.endswith((".text", ".box"))):
                if d not in (self.form.devs if w.endswith(".text") else self.stages):
                    raise Refused("nothing is named %s" % d)
                self.hidden.add(d + w[w.rindex("."):])
                self.form.quiet |= {d} if w.endswith(".text") else set()
        for t in (self.pins.get(t, t) for w in h.words if not w.endswith((".text", ".box")) for t in self.each(w)):
            net, d = self.form.nets.get(t), t.rpartition(".")[0]
            if t not in self.form.pins and t.endswith(".b") and d in self.form.devs and self.form.devs[d].kind == "t":
                continue                               # the symbol draws no body: nothing to hide
            if t not in self.form.pins or not t.endswith(".b") or self.form.devs[self.form.pins[t][0]].kind != "t":
                raise Refused("%s is not the body of a transistor" % t)
            if net not in self.c.rails:
                raise Refused("the body of %s is on %s, no rail: a reader has to see it" % (t[:-2], net))
            self.form.said.pop(t, None)
            self.hidden.add(t)

    def spacing(self, h):
        """tight, loose: things in a row or a column."""
        self.near.append((h.text, h.verb, [t for w in h.words for t in self.things(w)]))

    # ---------------------------------------------------------------- order
    def order(self, h):
        """row, column, left, above."""
        tie, axis = ORDERS[h.verb]
        rows, before = [self.stages.get(t, [t]) for w in h.words for t in self.things(w)], len(self.orders)
        for t in (t for r in rows for t in r):
            net = self.net_of(t.lstrip("@")) if t not in self.form.pins and t not in self.form.devs and t not in self.form.blocks else None
            if t[0] == "@":
                self.mark(t, net)
            elif net is not None and (t not in self.form.runs or tie is None and self.form.runs[t][0] != (axis == 1)):
                raise Refused("%s has no wire: `wire %s level : ...` draws one" % (t, t) if t not in self.form.runs else
                              "%s runs %s: it is %s a thing, not %s of one" % (t, "level" if self.form.runs[t][0] else "upright",
                                                                             "above or under" if axis == 0 else "left or right", h.verb))
        if tie is not None and all(len(r) == 1 for r in rows):
            self.near.append((h.of or h.text, "even", [r[0] for r in rows]))
        for a, b in zip(rows, rows[1:]):
            self.orders += [(axis, s, t, False, h.of or h.text) for s in a for t in b]
            if tie is not None:
                self.orders.append((tie, a[0], b[0], True, h.of or h.text))
        self.meek |= set(self.orders[before:]) if h.image else set()


def edit(form, hints, c, stages=(), copies=(), shorthands=lambda hints, e, copies: hints):
    """Apply the hints to the form of the plain drawing: faces, then wires and names, then orders. `shorthands`: `short.expand`,
    where there may be some. -> `Edit`"""
    e = Edit(form, c, stages)
    hints = shorthands(hints, e, copies)
    e.hints = hints
    doing = {"face": e.face, "wire": e.wire, "name": e.said, "sign": e.said, "port": e.said, "cross": e.cross, "hide": e.hide, "tight": e.spacing, "loose": e.spacing, "note": e.note}
    for verbs in (("face", "hide", "note"), ("cross",), ("wire", "name", "sign", "port"), (*ORDERS, "tight", "loose")):
        for h in (h for h in hints if h.verb in verbs):
            try:
                if h.verb in (*ORDERS, "tight", "loose") and len([t for w in h.words for t in e.things(w)]) < 2 or not h.words:
                    raise Refused("%s takes two things or more" % h.verb if h.words and h.verb != "face" else "it names nothing")
                doing.get(h.verb, e.order)(h)
            except Refused as why:
                h.text = "" if h.image else h.text
                e.notes += [] if h.image else [(h.of or h.text, str(why) if h.of is None else "it stands for `%s`: %s" % (h.text, why))]
    bare = True
    while bare:                                        # a line that joins nothing is none
        bare = [r for r, (_, ms) in form.runs.items() if len(ms) < 2]
        for r in bare:
            for h in (h for h in hints if h.verb == "wire" and e.line(h.head[0] if h.head else "") == r):
                e.notes.append((h.of or h.text, "%s joins nothing: say two things or more on it" % r))
            alone = {m for m in form.runs.pop(r)[1] if not any(m in ms for _, ms in form.runs.values())}
            e.named.setdefault(form.net(r), set()).update(m for m in alone if m in form.pins)      # it is the router's again
            e.drawn.pop(r, None)
            form.runs.update({q: (level, ms - {r}) for q, (level, ms) in form.runs.items() if r in ms})
    for r in [r for r in form.tags if r not in form.runs]:
        del form.tags[r]
        e.notes.append(("name %s : %s" % (form.net(r), r), "no line of wire is called %s" % r))
    form.look = {t: way for t, way in form.look.items() if t not in form.pins or t in form.said}
    on = {m for _, ms in form.runs.values() for m in ms}
    for m in [m for m, k in form.marks.items() if k == "name" and m not in e.mine | on and form.net(m[1:]) in e.touched]:
        del form.marks[m]                              # a name that marked what the hints now name
    for net, left in e.named.items():
        e.open[net] = sorted(m for m in left if m not in form.said)
        port = next((m for m, k in e.was[net].items() if k == "port"), None)
        there = [k for m, k in form.marks.items() if form.net(m[1:]) == net] + [k for p, k in form.said.items() if form.nets[p] == net]
        if port and port not in form.marks and "port" not in there:
            form.marks[port] = "port"                  # the port no hint speaks of stays, and is joined to what there is
            e.open[net].append(port)
    return e


def ranged(words):
    """The words with three or more that count up or down as one: `r[2..0]` for r2 r1 r0, `m[1..3].g`."""
    out, i, cut = [], 0, [re.fullmatch(r"([^\[\]]*?)(0|[1-9]\d*)((?:\.[a-z]+)?)", w) for w in words]
    while i < len(words):
        n = i
        step = int(cut[i + 1][2]) - int(cut[i][2]) if i + 1 < len(words) and cut[i] and cut[i + 1] else 0
        while step in (1, -1) and n + 1 < len(words) and cut[n + 1] and cut[n + 1].group(1, 3) == cut[i].group(1, 3) and int(cut[n + 1][2]) - int(cut[n][2]) == step:
            n += 1
        out += ["%s[%s..%s]%s" % (cut[i][1], cut[i][2], cut[n][2], cut[i][3])] if n > i + 1 else words[i:n + 1]
        i = n + 1
    return out


def facing(form, d):
    """How a device stands, as a line of `face` has it: a pin that looks sideways and one that looks up or down."""
    ways, seen = {p: w[3:] for p, w in form.pins.items() if w[0] == d and not (form.devs[d].kind == "t" and p == d + ".x")}, {}
    for p in sorted(ways, key=lambda p: (p.endswith(".b"), p)):
        if not any((w[0] == 0) == (ways[p][0] == 0) for w in seen.values()):
            seen[p] = ways[p]
    return ", ".join("%s %s" % (p[len(d) + 1:], WAYS[w]) for p, w in seen.items())
