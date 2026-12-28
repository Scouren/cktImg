"""How near is a drawing to the one a person laid out by hand?  Two xschem schematics of one cell.

usage: python3 tools/compare.py hand.sch ours.sch --sym DIR [--sym DIR ...] [--svg hand.svg ours.svg] [-v]

Read from the files alone, so whatever wrote them is judged as a whole:

    order       device pairs that stand the same way to each other: left of, right of or in one
                column, above, below or in one row, a transistor at its channel. Positions then agree up to spacing
    turn        devices whose pins point the same way
    nets        nets whose pins are gathered the same way: which are on one wire, which joined by
                name, which run in a bus
    ports       ports that look the same way, and are wired in both or in neither
    signs       pieces of wire (or lone pins) with a rail's own symbol on them in both, not its name
    notes       the hand sheet's own texts that are there, by their words, over the part or the group they stand over there.
                It knows the pins of a part, not what the part writes: a short heading that starts at the left end of
                such writing can end before the first pin, and then a wrong place may pass, or a right one not
    on end      names that stand on end
    crossings   wires of two nets that cross
    stray       names that hold nothing (on no pin, and on no wire that has one) and wires that join nothing
    uneven      sets of three or more like parts in one row or column that do not stand at one pitch
    texts       texts written over another text or over a symbol's strokes, from the SVGs `xschem --svg` wrote
    page        width over height
"""
import argparse
import collections
import itertools
import os
import re
import sys

COMPONENT = re.compile(r"^C \{(.*?)\} (\S+) (\S+) (\d) (\d) \{((?:\\.|[^\\}])*)\}", re.M | re.S)
WIRE = re.compile(r"^N (\S+) (\S+) (\S+) (\S+) \{([^}]*)\}", re.M)
PIN = re.compile(r"^B 5 (\S+) (\S+) (\S+) (\S+) \{([^}]*)\}", re.M)
STROKE = re.compile(r'<path class="l4" d="M([-\d.]+) ([-\d.]+)L([-\d.]+) ([-\d.]+)"/>')
TEXT = re.compile(r'<text [^>]*font-size="([\d.]+)" transform="translate\(([-\d.]+), ([-\d.]+)\)(?: rotate\((\d+)\))?"[^>]*>([^<]*)<')
NOTE = re.compile(r"^T \{((?:\\.|[^\\}])*)\} (\S+) (\S+) \S+ \S+ (\S+)", re.M | re.S)
MARKS = ("label", "ipin", "opin", "iopin")
SAME = 5                 # px: two devices this near on an axis stand in one column or row
SMALL, TITLE = 0.25, 0.5  # the size of a note up to which it is a remark, and from which it is a title


def expand(label):
    """The nets of an xschem label, a bus or not: `t[0..2],vdd` is t0 t1 t2 vdd."""
    out = []
    for item in label.lower().split(","):
        bus = re.fullmatch(r"(.*)\[(\d+)\.\.(\d+)\]", item)
        a, b = (int(bus[2]), int(bus[3])) if bus else (0, 0)
        out += [bus[1] + str(i) for i in (range(a, b + 1) if a <= b else range(a, b - 1, -1))] if bus else [item]
    return out


def attribute(text, name):
    """The value of `name=` in an attribute list, or None."""
    m = re.search(r'(?:^|\s)%s=("(?:[^"]*?)(?<!\\)"|\S+)' % name, text)
    return m[1].strip('"') if m else None


class Sheet:
    """One schematic: parts {name: (x, y, {pin: (x, y)})}, marks [(kind, net, (x, y), way)] (names,
    rails, ports), wires [((x, y), (x, y), is a bus)] and, from them, `groups`."""

    def __init__(self, path, dirs):
        with open(path) as f:
            text = f.read()
        self.parts, self.marks, self.wires, self.alike = {}, [], [], collections.defaultdict(list)
        rails = set()
        for sym, x, y, rot, flip, attrs in COMPONENT.findall(text):
            kind, pins = symbol(sym, dirs)
            at = lambda px, py: (float(x) + turn(int(rot), int(flip), px, py)[0], float(y) + turn(int(rot), int(flip), px, py)[1])
            if os.path.basename(sym) in ("vdd.sym", "gnd.sym"):
                rails.add((float(x), float(y)))
            if kind in MARKS:
                out = turn(int(rot), int(flip), -1 if kind == "ipin" else 1, 0)       # where its text goes
                self.marks.append((kind, attribute(attrs, "lab"), (float(x), float(y)), "right" if out[0] > 0 else "left" if out[0] < 0 else "down" if out[1] > 0 else "up"))
            elif pins:
                self.alike[sym, rot, flip].append(attribute(attrs, "name").lower())
                self.parts[attribute(attrs, "name").lower()] = (float(x), float(y), {n: at(px, py) for n, (px, py) in pins.items()})
        for x0, y0, x1, y1, attrs in WIRE.findall(text):
            self.wires.append(((float(x0), float(y0)), (float(x1), float(y1)), len(expand(attribute(attrs, "lab") or "")) > 1 or "bus=" in attrs))
        self.notes = [(re.sub(r"\\([{}])", r"\1", t), float(x), float(y), float(size)) for t, x, y, size in NOTE.findall(text) if t.lower() not in self.parts
                      and "m" + t.lower() not in self.parts and "v" + t.lower() not in self.parts]
        self.signs = set()
        self.group = self._groups(rails)

    def _groups(self, rails):
        """{(part, pin): (the pins on one wire with it, joined by a bus)}: what is wired, names apart."""
        parent = list(range(len(self.wires)))

        def find(i):
            while parent[i] != i:
                i = parent[i]
            return i
        for (i, a), (j, b) in itertools.combinations(enumerate(self.wires), 2):
            if on(a[0], b) or on(a[1], b) or on(b[0], a) or on(b[1], a):
                parent[find(i)] = find(j)
        points = collections.defaultdict(list)
        for name, (_, _, pins) in self.parts.items():
            for pin, p in pins.items():
                points[next((find(i) for i, w in enumerate(self.wires) if on(p, w)), p)].append((name, pin))
        piece = lambda p: next((find(i) for i, w in enumerate(self.wires) if on(p, w)), p)
        self.signs = {" ".join("%s.%s" % t for t in sorted(points.get(piece(p), []))) for p in rails}
        bus = {find(i) for i, w in enumerate(self.wires) if w[2]}
        named = [(k, net, next((find(i) for i, w in enumerate(self.wires) if on(p, w)), p)) for k, net, p, _ in self.marks]
        self.stray = sorted({net for k, net, at in named if k == "label" and at not in points})
        self.stray += ["a wire" for i in {find(i) for i in range(len(parent))} if i not in points and i not in {at for k, _, at in named}]
        return {t: (frozenset(ts), key in bus and len(ts) > 1) for key, ts in points.items() for t in ts}

    def box(self):
        """(x0, y0, x1, y1) of the parts, marks and wires."""
        at = [p for _, _, pins in self.parts.values() for p in pins.values()] + [m[2] for m in self.marks] + [p for w in self.wires for p in w[:2]]
        return min(p[0] for p in at), min(p[1] for p in at), max(p[0] for p in at), max(p[1] for p in at)

    def crossings(self):
        """How many times two wires cross without joining."""
        n = 0
        for a, b in itertools.combinations(self.wires, 2):
            h, v = (a, b) if a[0][1] == a[1][1] else (b, a)
            if h[0][1] == h[1][1] and v[0][0] == v[1][0]:
                x, y = v[0][0], h[0][1]
                n += min(h[0][0], h[1][0]) < x < max(h[0][0], h[1][0]) and min(v[0][1], v[1][1]) < y < max(v[0][1], v[1][1])
        return n

    def uneven(self):
        """[names]: like parts in one line, three or more, whose gaps differ by more than a quarter."""
        out = []
        for names in self.alike.values():
            for axis in (0, 1):
                lines = collections.defaultdict(list)
                for n in names:
                    lines[self.parts[n][1 - axis]].append((self.parts[n][axis], n))
                for line in lines.values():
                    line.sort()
                    gaps = [b[0] - a[0] for a, b in zip(line, line[1:])]
                    if len(gaps) > 1 and max(gaps) > 1.25 * min(gaps):
                        out.append(" ".join(n for _, n in line))
        return out

    def place(self, n):
        """(x, y) of a part: a transistor stands where its channel runs."""
        x, y, pins = self.parts[n]
        if {"D", "S"} <= pins.keys():
            x, y = (pins["D"][i] if pins["D"][i] == pins["S"][i] else v for i, v in enumerate((x, y)))
        return x, y

    def spans(self):
        """{part: [x0, y0, x1, y1]}: how far its pins reach."""
        return {n: [f(p[i] for p in pins.values()) for f in (min, max) for i in (0, 1)] for n, (_, _, pins) in self.parts.items() if pins}

    def about(self, note):
        """The part a note stands at: the nearest to a remark; under a heading the first from the left with nothing between, else the
        nearest, what lies left of its start or above it last."""
        words, x, y, size = note
        spans, end = self.spans(), x + (20 * size * max(map(len, words.split("\n"))) if size > SMALL else 0)
        here = sorted((b[0], n) for n, b in spans.items() if b[0] <= end and b[2] >= x - SAME and b[3] > y) if size > SMALL else []
        for _, n in here:
            if not any(m != n and spans[m][3] <= spans[n][1] and spans[m][0] <= spans[n][2] + SAME and spans[m][2] >= spans[n][0] - SAME for _, m in here):
                return n
        far = lambda b: max(b[0] - end, 0) * 2 + max(x - b[2], 0) * (4 if size > SMALL else 2) + max(b[1] - y, (y - b[3]) * (4 if size > SMALL else 1), 0)
        return min(spans, key=lambda n: (far(spans[n]), n), default=None)

    def headed(self, part):
        """What the heading a part belongs to stands at: the parts of one group have it in common. A heading starts at the left end of
        its group, over it."""
        x0, y0, x1, y1 = self.spans().get(part, (0, 0, 0, 0))
        far = lambda x, y: max(x0 - x, (x - x0) * 2) * 2 + max(y0 - y, (y - y1) * 2, 0)
        heads = [(far(x, y), self.about((w, x, y, size))) for w, x, y, size in self.notes if SMALL < size < TITLE]
        return min(heads)[1] if heads else None

    def ports(self):
        """{port name: (the way it looks, is it on a wire or a pin)}."""
        pins = {p for _, _, pins in self.parts.values() for p in pins.values()}
        return {net.lower(): (way, p in pins or any(on(p, w) for w in self.wires)) for kind, net, p, way in self.marks if kind != "label"}


def on(p, w):
    """True when the point p lies on the wire w."""
    (x0, y0), (x1, y1) = w[:2]
    return (x1 - x0) * (p[1] - y0) == (y1 - y0) * (p[0] - x0) and min(x0, x1) <= p[0] <= max(x0, x1) and min(y0, y1) <= p[1] <= max(y0, y1)


def turn(rot, flip, x, y):
    """A symbol's point as xschem stands it: mirrored about the vertical axis, then turned clockwise."""
    x = -x if flip else x
    return [(x, y), (-y, x), (-x, -y), (y, -x)][rot]


def symbol(name, dirs, seen={}):
    """-> (the symbol's type, {pin: (x, y)}) from the first of `dirs` that has it. A MOS body is no pin here:
    whether it is drawn depends on the symbol."""
    if name not in seen:
        path = next((os.path.join(d, name) for d in dirs if os.path.exists(os.path.join(d, name))), None)
        if path is None:
            raise SystemExit("%s: not in %s" % (name, " ".join(dirs)))
        with open(path) as f:
            text = f.read()
        pins = {attribute(p, "name"): ((float(x0) + float(x1)) / 2, (float(y0) + float(y1)) / 2) for x0, y0, x1, y1, p in PIN.findall(text)}
        seen[name] = (attribute(text[text.index("K {") + 3:], "type"), {n: p for n, p in pins.items() if n != "B" or "D" not in pins})
    return seen[name]


def overlaps(path):
    """[(text, text or "a symbol")] written over each other in an SVG of xschem's. A letter is taken as 0.5 of the font size wide."""
    with open(path) as f:
        svg = f.read()
    found, strokes = TEXT.findall(svg), [tuple(map(float, s)) for s in STROKE.findall(svg)]
    boxes = []
    for size, x, y, rot, text in found:
        text = re.sub(r"&\w+;", "x", text).strip()
        s, x, y, w = float(size), float(x), float(y), 0.5 * float(size) * len(text)
        if text:
            boxes.append((text, {"": (x, y - 0.6 * s, x + w, y), "90": (x, y, x + 0.6 * s, y + w), "180": (x - w, y, x, y + 0.6 * s),
                                 "270": (x - 0.6 * s, y - w, x, y)}[rot]))
    hits = [(s, t) for (s, a), (t, b) in itertools.combinations(boxes, 2) if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]]
    inner = lambda b: (b[0] + 0.05 * (b[2] - b[0]), b[1] + 0.05 * (b[3] - b[1]), b[2] - 0.05 * (b[2] - b[0]), b[3] - 0.05 * (b[3] - b[1]))
    return hits + [(t, "a symbol") for t, b in ((t, inner(b)) for t, b in boxes)
                   if any(min(x0, x1) < b[2] and b[0] < max(x0, x1) + 0.01 and min(y0, y1) < b[3] and b[1] < max(y0, y1) + 0.01 for x0, y0, x1, y1 in strokes)]


def sign(d):
    """-1, 0 or 1: 0 for a difference that is no more than scatter."""
    return (d > SAME) - (d < -SAME)


def compare(hand, ours):
    """-> {measure: (matching, all, [what differs])} of two `Sheet`s."""
    both = sorted(hand.parts.keys() & ours.parts.keys())
    place = lambda s, a, b: tuple(sign(q - p) for p, q in zip(s.place(a), s.place(b)))
    way = lambda s, n: {p: (sign(x - s.parts[n][0]), sign(y - s.parts[n][1])) for p, (x, y) in s.parts[n][2].items()}
    ph, po = hand.ports(), ours.ports()
    pairs = [("%s %s" % p, place(hand, *p), place(ours, *p)) for p in itertools.combinations(both, 2)]
    out = {"order": pairs, "turn": [(n, way(hand, n), way(ours, n)) for n in both],
           "nets": [("%s.%s" % t, *(sorted(" ".join(x) for x in s.group[t][0]) + ["bus"] * s.group[t][1] if t in s.group else None for s in (hand, ours)))
                    for t in sorted(hand.group.keys() & ours.group.keys())],
           "signs": [(p, p in hand.signs, p in ours.signs) for p in sorted(hand.signs | ours.signs)],
           "notes": [(words[:40].replace("\n", " "), about, now) for words, about, now in _notes(hand, ours)],
           "ports": [(n, ph.get(n), po.get(n)) for n in sorted(ph.keys() | po.keys())]}
    return {k: (sum(a == b for _, a, b in rows), len(rows), ["%s: %s, not %s" % (n, b, a) for n, a, b in rows if a != b]) for k, rows in out.items()}


def _notes(hand, ours):
    """[(words, the part the note is about by hand, in ours: None when it is not there)], a title about none."""
    for note in hand.notes:
        bare = lambda t: " ".join(t.split())
        same, about = [q for q in ours.notes if bare(q[0]) and (bare(q[0]) == bare(note[0]) or bare(note[0]).endswith(bare(q[0])))], hand.about(note)
        fits = lambda q: ours.about(q) == about or note[3] > SMALL and hand.headed(ours.about(q)) == about      # its own part, or one of its group
        same = min(same, key=lambda q: not fits(q), default=None)      # of several with these words the one that fits
        yield (note[0], "the page" if note[3] >= TITLE else about, "nowhere" if same is None else "the page" if same[3] >= TITLE else about if fits(same) else ours.about(same))


def main():
    """Print the measures, one line; with -v what differs. -> the exit status, 0 when nothing does."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hand")
    ap.add_argument("ours")
    ap.add_argument("--sym", action="append", required=True, help="a folder xschem looks for symbols in")
    ap.add_argument("--svg", nargs=2)
    ap.add_argument("-v", action="store_true")
    args = ap.parse_args()
    hand, ours = Sheet(args.hand, args.sym), Sheet(args.ours, args.sym)
    found = compare(hand, ours)
    page = lambda s: (lambda b: (b[2] - b[0]) / max(b[3] - b[1], 1))(s.box())
    line = ["%s %d/%d" % (k, n, of) for k, (n, of, _) in found.items()]
    line += ["on end %d (hand %d)" % tuple(sum(k == "label" and way in ("up", "down") for k, _, _, way in s.marks) for s in (ours, hand))]
    line += ["crossings %d (hand %d)" % (ours.crossings(), hand.crossings())]
    for what, of in (("stray", lambda s: s.stray), ("uneven", lambda s: s.uneven())):
        line.append("%s %d (hand %d)" % (what, len(of(ours)), len(of(hand))))
        found[what] = (0, 0, of(ours))
    line += ["page %.2f (hand %.2f)" % (page(ours), page(hand))]
    if args.svg:
        texts = [overlaps(p) for p in args.svg]
        line.append("texts %d (hand %d)" % (len(texts[1]), len(texts[0])))
        found["texts"] = (0, 0, ["%s | %s" % t for t in texts[1]])
    print("  ".join(line))
    if args.v:
        for k, (_, _, rows) in found.items():
            print("".join("    %s  %s\n" % (k, r) for r in rows[:12]), end="")
    return int(any(n != of for n, of, _ in found.values()))


if __name__ == "__main__":
    sys.exit(main())
