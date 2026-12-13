"""`mirror a b`: stage b drawn as the image of stage a below one level axis.

    halves(c, k) -> what `place.place` returns

The drawing without stage b is placed as a whole (`place.place` on that smaller circuit, under
the statements with b left out), then each device of b is put where the image of its twin in a
stands (`mirror`): a fully differential path with its + half above and its - half below the
op-amp, as a textbook draws it. What the halves share stands where the upper drawing put it.
"""
import collections
import copy
from . import symbols
from .circuit import Ckt
from .contract import derive
from .place import Board, place, _margin


def halves(c, k):
    """`mirror`: the drawing without the lower stage is placed as a whole, then the lower stage
    is added as its image (`_mirror`); what the halves share stands as the upper half has it."""
    lower = {w for a, b, pairs in k.below for u, w in pairs}
    ks = copy.deepcopy(k.view.k)
    ks.mirrors = []
    ks.stages = collections.OrderedDict((n, [d for d in ds if d not in {w.lower() for w in lower}]) for n, ds in ks.stages.items())
    ks.stages = collections.OrderedDict((n, ds) for n, ds in ks.stages.items() if ds)
    gone = {w.lower() for w in lower} | {b for a, b, pairs in k.below}
    gone |= {n for n in c.net_pins if all(v.name in lower for v, q in c.net_pins[n])}
    flows = []
    for chain in ks.flows:
        chain = [[n for n in e if n not in gone] for e in chain]
        flows.append([e for e in chain if e])
    ks.flows = [f for f in flows if len(f) > 1]
    ks.matches = [m for m in ks.matches if not set(m) & gone]
    cs = Ckt(dict(c.h, devices=[d for d in c.h["devices"] if d["name"] not in lower]))
    placement, groups, notes, bands = place(cs, derive(cs, ks))
    board = Board(c, k)
    for name, (x, y, o) in placement.items():
        board.add(c.by[name], x, y, o)
    notes = notes + mirror(c, k, board)
    return _margin(c, board.at, groups), groups, notes, {n: 0 for n in board.at}



def mirror(c, k, board):
    """M5: each stage a `mirror` line names second stands as the image of the first below one
    level axis: the middle of the pins a device outside both stages has on a net and on that
    net's image (the op-amp between the halves of a differential path), else just below the
    first stage. A part keeps its turn where flipping it would turn a rail end or a source
    away from its rail; a part whose image is taken moves on down."""
    notes = []
    for a, b, pairs in k.below:
        upper, lower = {u for u, w in pairs}, {w for u, w in pairs}
        image = {}
        for u, w in pairs:
            for p, n in c.by[u].nets.items():
                if n is not None and c.by[w].net(p) is not None:
                    image[n] = c.by[w].net(p)
        ys = []
        for v in c.devs:
            if v.name in upper or v.name in lower or v.name not in board.at:
                continue
            x, y, o = board.at[v.name]
            pins = symbols.pins(v, o)
            ys += [y + (pins[p][1] + pins[q][1]) / 2.0 for p in pins for q in pins
                   if p != q and v.net(p) != v.net(q) and image.get(v.net(p)) == v.net(q)]
        boxes = [(board.at[u][1] + symbols.body(c.by[u], board.at[u][2])[3]) for u in upper if u in board.at]
        axis = ys[0] if ys else max(boxes, default=0) + 40
        for u, w in pairs:
            x, y, o = board.at[u]
            v, o2 = c.by[w], dict(o)
            if o.get("upright") and v.kind != "t" and not ({v.net("a"), v.net("b")} & k.view.rails):
                o2["flip"] = not o.get("flip")
            if "upright" in o and not o["upright"] and v.kind != "t":
                o2["under"] = True                        # its name under it, as the upper one's is over it
            b0, b1 = symbols.body(c.by[u], o)[1::2], symbols.body(v, o2)[1::2]
            y2 = 2 * axis - y - b0[1] - b1[0]             # the image of its box
            sig = [p for p in v.nets if v.net(p) not in k.view.rails and not (v.kind == "t" and p in ("g", "b"))]
            if o2.get("flip") == o.get("flip") and o.get("upright") and sig:     # kept its turn: hangs from the image of what it hangs from
                pu, pw = symbols.pins(c.by[u], o)[sig[0]], symbols.pins(v, o2)[sig[0]]
                at = y + pu[1]
                side = [a[1] for a in board.anchors(c.by[u], sig[0]) if a[2]]
                lane = min(side, key=lambda ay: (abs(ay - at), ay)) if side else at
                y2 = 2 * axis - lane + (at - lane) - pw[1]
            y2 = int(round(y2 / 10.0)) * 10
            box = symbols.body(c.by[u], o)
            for _ in range(3):                            # a part reaching across the axis: up, to make room for its image
                if y + box[3] + 10 <= y2 + b1[0] or not board.free(c.by[u], x, y - 10, o, pad=0):
                    break
                board.lift(c.by[u])
                y, y2 = y - 10, y2 + 10
                board.add(c.by[u], x, y, o)
            if not board.free(v, x, y2, o2):
                notes.append("%s moved down: the image of %s was taken" % (w, u))
            board.settle(v, x, y2, o2, (0, 20))
        notes += on_axis(c, k, board, image, upper, lower, axis)
    return notes


def on_axis(c, k, board, image, upper, lower, axis):
    """M4 for a level axis: a two-pin part outside the halves on a net that is its own image
    (the resistor both halves' switches reach a common-mode level through) lies flat on the
    axis, that net's end under the halves' pins on it. -> notes"""
    notes = []
    for v in c.devs:                                  # a block outside the halves on a net and its image: centred on the axis
        if v.kind != "blk" or v.name in upper or v.name in lower or v.name not in board.at:
            continue
        x, y, o = board.at[v.name]
        pins = symbols.pins(v, o)
        mids = [(pins[p][1] + pins[q][1]) / 2.0 for p in pins for q in pins
                if p < q and v.net(p) != v.net(q) and image.get(v.net(p)) == v.net(q)]
        if mids and y + mids[0] != axis:
            board.lift(v)
            y2 = int(round((axis - mids[0]) / 10.0)) * 10
            board.add(v, x, y2 if board.free(v, x, y2, o) else y, o)
    for v in c.devs:
        if v.kind in ("t", "blk") or v.name in upper or v.name in lower or v.name not in board.at:
            continue
        named = k.view.rails | {n for n, r in k.view.k.roles.items() if r in ("bias", "clock")}
        mid = [p for p in ("a", "b") if v.net(p) not in named and v.net(p) is not None and image.get(v.net(p)) == v.net(p)]
        if len(mid) != 1:
            continue
        xs = [board.at[d.name][0] + symbols.pins(d, board.at[d.name][2])[q][0] for d, q in c.net_pins[v.net(mid[0])]
              if d is not v and d.name in board.at and (d.name in upper or d.name in lower)]
        if not xs:
            continue
        old = board.lift(v)
        o = {"upright": False, "flip": mid[0] == "a"}  # the shared end on the right, toward the halves
        x = min(xs) - symbols.pins(v, o)[mid[0]][0]
        y = int(round(axis / 10.0)) * 10
        if board.free(v, x, y, o):
            board.add(v, x, y, o)
        else:
            board.add(v, *old)
            notes.append("%s stays off the axis: its place there was taken" % v.name)
    return notes
