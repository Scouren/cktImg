"""`start=`: a previous placement given back, so devices that are still there stay where they stood.

    plan(schema, start) -> Plan     read and classify the start against the deck's schema
    moved(schema, plan) -> [name]   the kept devices the new drawing put somewhere else

Two modes. `added`: every device the start has that the deck still has is unchanged (same
type and master), nothing the deck lost or gained is a transistor; the kept devices are put on
the board where they stood and only the new two-pin parts and blocks are attached
(`place.place`), then everything is routed afresh. `reseeded`: anything else; every device is
placed afresh, each kept transistor keeping the gate side it had. `mode` is None when no device
of the start is in the deck. A start is plain data (what `place` returned); no statement
carries a coordinate.

A program that draws with its own symbols may give a kept device as its own drawing has it
(`public`): `x`, `y` the symbol's origin and `rotation`, `mirror` its turn, the placement's
public fields, with no `orient` and no `type`.
"""
from .resolve import kind_of, GRID
from .custom import TURNS, apply
from .symbols import pins


class Cannot(Exception):
    """The kept devices leave no room for an `added` drawing; draw them afresh."""


class Plan:
    """mode, reason (why not `added`), kept {name: (x, y, orientation, band)}, new [names] the deck added."""
    __slots__ = ("mode", "reason", "kept", "new", "moved")


def _same(a, b):
    return a["type"] == b["type"] and (a.get("master") or None) == (b.get("master") or None)


def _orients(kind):
    """Every orientation the placer gives a device of `kind` (symbols.py's header)."""
    if kind == "t":
        return [{"upright": True, "gate": g} for g in ("left", "right")] + \
               [{"upright": False, "gate": g, "flip": f} for g in ("up", "down") for f in (False, True)]
    if kind == "blk":
        return [{}]
    return [{"upright": u, "flip": f} for u in (False, True) for f in (False, True)]


def public(start, schema, c):
    """`start` with each device that gives `rotation` and `mirror` instead of `orient` (a
    program's own drawing) given the orientation whose caller's pins land where that turn
    puts them, else the nearest one (the least distance its pins move: a turn the placer
    never gives, an n-transistor upside down, keeps its place), and the deck's type and
    master. A device of no caller's symbol is left out: it is placed afresh. Raises
    ValueError for a turn that is not one, or a place off the grid."""
    devs = start.get("devices") if isinstance(start, dict) else None
    if not isinstance(devs, list):
        return start
    turns, cur = dict(TURNS), {d["name"]: (d, v) for d, v in zip(schema["devices"], c.devs)}
    out = []
    for d in devs:
        if not isinstance(d, dict) or "orient" in d or "rotation" not in d:
            out.append(d)
            continue
        m = turns.get((d.get("rotation"), {"x": 1, "none": 0}.get(d.get("mirror"))))
        if m is None or not all(isinstance(d.get(k), (int, float)) for k in "xy"):
            raise ValueError("start: %s needs x, y, rotation 0/90/180/270 and mirror none/x" % d.get("name"))
        if d["x"] % GRID or d["y"] % GRID:
            raise ValueError("start: %s at (%s, %s) is off the %d px grid" % (d["name"], d["x"], d["y"], GRID))
        if d.get("name") not in cur or cur[d["name"]][1].sym is None:
            continue
        sd, v = cur[d["name"]]
        want = {p: apply(m, x, y) for p, (x, y) in v.sym.pins.items()}
        best = None
        for o in _orients(v.kind):
            try:
                got = pins(v, o)
            except AssertionError:                  # no turn of the caller's symbol stands so
                continue
            far = sum(abs(got[p][0] - w[0]) + abs(got[p][1] - w[1]) for p, w in want.items() if p in got)
            if best is None or far < best[0]:
                best = (far, o)
        if best is not None:
            out.append({**d, "orient": best[1], "type": sd["type"], "master": sd.get("master")})
    return {**start, "devices": out}


def plan(schema, start):
    """Classify `start` against the deck's `schema`. Raises ValueError for a start that is not a placement."""
    devs = start.get("devices") if isinstance(start, dict) else None
    ok = isinstance(devs, list) and all(isinstance(d, dict) and isinstance(d.get("name"), str) and isinstance(d.get("type"), str)
                                        and isinstance(d.get("orient"), dict) and all(isinstance(d.get(k), (int, float)) for k in "xy") for d in devs)
    if not ok:
        raise ValueError("start: not a placement (the dict `place` returned, with its `devices`)")
    old, cur = {d["name"]: d for d in devs}, {d["name"]: d for d in schema["devices"]}
    p = Plan()
    p.kept = {n: (int(old[n]["x"]), int(old[n]["y"]), dict(old[n]["orient"]), old[n].get("band", 0)) for n in cur if n in old and _same(cur[n], old[n])}
    p.new, p.moved = [n for n in cur if n not in old], []
    why = ["%s is not what it was" % n for n in cur if n in old and n not in p.kept]
    why += ["%s is a new transistor" % n for n in p.new if kind_of(cur[n]["type"]) == "t"]
    why += ["%s, a transistor, is gone" % n for n in old if n not in cur and kind_of(old[n]["type"]) == "t"]
    p.mode = None if not p.kept else "reseeded" if why else "added"
    p.reason = "; ".join(why[:3]) + (" ..." if len(why) > 3 else "")
    return p


def moved(schema, p):
    """The kept devices whose place or orientation in `schema` is not the one they had."""
    now = {d["name"]: (d["x"], d["y"], d["orient"]) for d in schema["devices"]}
    return [n for n, (x, y, o, band) in p.kept.items() if now[n] != (x, y, o)]
