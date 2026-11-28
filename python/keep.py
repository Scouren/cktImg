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
"""
from .resolve import kind_of


class Cannot(Exception):
    """The kept devices leave no room for an `added` drawing; draw them afresh."""


class Plan:
    """mode, reason (why not `added`), kept {name: (x, y, orientation, band)}, new [names] the deck added."""
    __slots__ = ("mode", "reason", "kept", "new", "moved")


def _same(a, b):
    return a["type"] == b["type"] and (a.get("master") or None) == (b.get("master") or None)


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
