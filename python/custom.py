"""A symbol the caller supplied, turned to whichever way the placer stands the device.

The caller describes a symbol once, in its canonical frame (CONTROLS.md section 5): pin
offsets and a body box in px from the symbol's origin, y down. A `Sym` knows where a wire
leaves each pin (read off the pin's place against the box) and, for an orientation the placer
chose, the one of the eight turns and mirrors that maps the caller's pin directions onto the
directions of the built-in symbol in that orientation. Pins and body in that orientation
are then the caller's, turned. Nothing here decides a position.
"""

# the eight ways to stand a symbol, as (name, matrix): mirror about the vertical axis first
# (x -> -x), then `rot` quarter turns clockwise (y down: (x, y) -> (-y, x)). Rotations come
# first, so where two fit a part with no mirror wins.
def _turns():
    out = []
    for mirror in (0, 1):
        for rot in range(4):
            m = ((-1 if mirror else 1, 0), (0, 1))
            for _ in range(rot):
                m = ((-m[1][0], -m[1][1]), (m[0][0], m[0][1]))
            out.append(((rot * 90, mirror), m))
    return out


TURNS = _turns()


def apply(m, x, y):
    """The point (x, y) under the matrix m."""
    return m[0][0] * x + m[0][1] * y, m[1][0] * x + m[1][1] * y


def leaves(x, y, box, centre):
    """The direction (ex, ey) a wire leaves a pin at (x, y) of a symbol with `box`, or None for
    a pin strictly inside the box. A pin on a corner leaves along the axis it lies furthest
    from `centre` (the middle of the symbol's pins)."""
    x0, y0, x1, y1 = box
    out = {(-1, 0): x0 - x, (1, 0): x - x1, (0, -1): y0 - y, (0, 1): y - y1}
    top = max(out.values())
    if top < 0:
        return None
    best = [d for d, v in sorted(out.items()) if v == top]
    if len(best) > 1:
        wide = abs(x - centre[0]) >= abs(y - centre[1])
        best = [d for d in best if bool(d[0]) == wide] or best
    return best[0]


def turn_shapes(m, shapes):
    """The caller's drawing `shapes` (see `resolve`) under the matrix m."""
    out = []
    for s in shapes:
        t = dict(s)
        if "points" in s:
            t["points"] = [list(apply(m, *p)) for p in s["points"]]
        if "at" in s:
            t["at"] = list(apply(m, *s["at"]))
        out.append(t)
    return out


def turn_box(m, box):
    """The box (x0, y0, x1, y1) under the matrix m, corners sorted."""
    (ax, ay), (bx, by) = apply(m, *box[:2]), apply(m, *box[2:])
    return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


class Sym:
    """pins {role: (x, y)}, box (x0, y0, x1, y1), b the body pin of a MOS (or None), bare those of any
    other device {name: (x, y)}, all px in the caller's frame; dirs {role: (ex, ey)}; clear, the box its writing in the caller's tool
    takes (None: the box), says, the box of each text it writes, and shapes, its drawing (None: a box). `at(base)` -> (pins, body,
    b, turn) for an orientation whose built-in pins are `base` {role: (dx, dy, ex, ey)};
    `matrix(base)` the turn itself."""
    __slots__ = ("pins", "box", "b", "bare", "dirs", "clear", "says", "shapes", "outer", "_at", "_m")

    def __init__(self, raw):
        self.pins = {p: tuple(v) for p, v in raw["pins"].items()}
        self.box, self.b = tuple(raw["box"]), (tuple(raw["b"]) if raw.get("b") else None)
        self.bare = {p: tuple(v) for p, v in (raw.get("bare") or {}).items()}
        self.clear = tuple(raw["clear"]) if raw.get("clear") else None
        self.says = [tuple(b) for b in raw.get("says") or ()]
        self.shapes = raw.get("shapes") or None
        c = self.clear or self.box
        self.outer = (min(c[0], self.box[0]), min(c[1], self.box[1]), max(c[2], self.box[2]), max(c[3], self.box[3]))
        xs, ys = [p[0] for p in self.pins.values()], [p[1] for p in self.pins.values()]
        centre = (sum(xs) / float(len(xs)), sum(ys) / float(len(ys)))
        self.dirs = {p: leaves(x, y, self.box, centre) for p, (x, y) in self.pins.items()}
        self._at, self._m = {}, {}

    def at(self, base):
        """The symbol stood the way the built-in `base` {role: (dx, dy, ex, ey)} stands; for a
        block (empty `base`) as it is. -> ({role: (dx, dy, ex, ey)}, (x0, y0, x1, y1), b, (rotation, mirror))."""
        key = tuple(sorted((p, v[2], v[3]) for p, v in base.items()))
        if key not in self._at:
            roles = [p for p in base if p in self.pins]
            name, m = next(((n, m) for n, m in TURNS if all(apply(m, *self.dirs[p]) == base[p][2:] for p in roles)), (None, None))
            assert m is not None, "no turn puts the caller's pins where this orientation has them"
            pins = {p: apply(m, x, y) + apply(m, *self.dirs[p]) for p, (x, y) in self.pins.items()}
            self._at[key], self._m[key] = (pins, turn_box(m, self.box), apply(m, *self.b) if self.b else None, name), m
        return self._at[key]

    def matrix(self, base):
        """The matrix of the turn `at(base)` makes; no turn for a block (empty `base`)."""
        if not base:
            return ((1, 0), (0, 1))
        self.at(base)
        return self._m[tuple(sorted((p, v[2], v[3]) for p, v in base.items()))]

    def block(self):
        """A block is not turned: the same, whatever the placer does. -> `at` of no turn."""
        if "" not in self._at:
            pins = {p: (x, y) + self.dirs[p] for p, (x, y) in self.pins.items()}
            self._at[""] = (pins, self.box, None, (0, 0))
        return self._at[""]
