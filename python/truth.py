"""Does the finished drawing show a hint? Judged from its geometry alone, read back as a form, never from what the solver meant.

    faults(f, e, bent) -> [(line, why)]      f: the form of the drawing; e: the `hints.Edit`; bent {pin}: those said to reach their
                                             line by a bend. A `why` that begins with "only" leaves some of the line shown

    notes(f, schema, said) -> [(line, why)]  a heading with a stranger between it and what it is over, a remark nearer to another

A hint made of what a shorthand stands for is judged like one the writer wrote; the image of a line gives way, and is not.
"""
from . import symbols
from .form import SIDES, WAYS
from .hints import Refused

TIE = {"row": 1, "column": 0}
ALONG = {"row": 0, "left": 0, "column": 1, "above": 1}


def faults(f, e, bent=()):
    """See the module header."""
    judge = {**dict.fromkeys(ALONG, _order), "face": _face, "wire": _wire, "name": _said, "sign": _said, "port": _said, "cross": _cross}
    out = []
    for h in (h for h in e.hints if h.verb in judge and h.text and not h.image):
        try:
            words = [t for w in h.words for t in e.things(w)] if h.verb != "face" else h.words
            out += [(h.of or h.text, why) for why in judge[h.verb](f, e, h, words, bent)]
        except Refused:                                # already, for a name that is not there
            continue
    return out


def _at(f, t, axis):
    return f.place(t, axis) if t in f.pins or t in f.at else None


def _order(f, e, h, words, _):
    groups = [e.stages.get(t, [t]) for t in words]
    for a, b in ((a, b) for one, two in zip(groups, groups[1:]) for a in one for b in two):
        (p, q), (u, v) = ([_at(f, t, n) for t in (a, b)] for n in (ALONG[h.verb], TIE.get(h.verb, 0)))
        if None not in (p, q) and p >= q:
            yield "%s does not stand %s %s" % (a, "left of" if ALONG[h.verb] == 0 else "above", b)
        if h.verb in TIE and None not in (u, v) and u != v and len(groups) == len(words):
            yield "%s and %s are not in one line" % (a, b)


def _face(f, e, h, words, _):
    for d in (t for w in h.head for t in e.things(w) if t in f.devs):
        for pin, side in (p.split() for p in " ".join(words).split(",") if len(p.split()) == 2):
            pin = e.pins.get("%s.%s" % (d, pin))
            if pin in f.pins and side in SIDES and f.pins[pin][3:] != SIDES[side]:
                yield "%s looks %s" % (pin, WAYS.get(f.pins[pin][3:], "another way"))


def _wire(f, e, h, words, bent):
    if len(h.head) < 2:
        return                                         # refused already
    run, way = e.line(h.head[0]), h.head[1] == "level"
    named = {f.net(r) for r in f.tags} | {f.nets[p] for p in f.said}           # a mark on a short stub is a name on what it hangs from
    fine = lambda t: t in bent or t[0] == "@" and e.net_of(t[1:]) in named or t not in f.runs and t in e.drawn       # a line that became a pin's leg
    near = lambda ms: ms | {p for q in ms if q in f.runs for p in f.runs[q][1] if p in f.pins}      # by the short wire at a right angle that others share
    if run in f.runs:
        there = near(f.runs[run][1])
        gone = [t for t in words if t not in there and t != run and not fine(t) and not (t in f.runs and run in f.runs[t][1])]
        gone += [run] if f.runs[run][0] != way else []
    else:                                              # it may have become part of another line, or the short leg of a pin
        there = max((near(ms) for r, (level, ms) in f.runs.items() if f.net(r) == e.net_of(run)), key=lambda ms: len(ms & {*words}), default=set())
        gone = [t for t in words if t not in there and not fine(t) and t not in f.runs]
        if len([t for t in words if t in f.pins or t[0] == "@"]) == 1 and not gone:
            return
    if gone:
        left = [t for t in words if t not in gone]
        none = [t for t in gone if t[0] != "@" and t not in f.pins]
        why = "%s has no wire" % none[0] if none else "%s is not on it" % gone[0]
        yield "only %s is on it: %s" % (" ".join(left), why) if left else "not in the drawing: %s" % why


def _said(f, e, h, words, _):
    head = " ".join(h.head)
    for t in words:
        here = f.said.get(t) or f.marks.get(t) or (None if t in f.pins or t[0] == "@" else next((k for r, k in f.tags.items() if f.net(r) == e.net_of(t)), None))
        if here is None or h.verb == "sign" and here != "sign":
            yield "%s carries %s" % (t, "its name, no symbol" if here else "no mark" if h.verb == "sign" else "no name")
    if head and e.net_of(head) is None:
        yield "no net is named %s" % head


def _cross(f, e, h, words, _):
    if {*words} not in [{*p} for p in f.cross]:
        yield "their gate wires are no X"


def notes(f, schema, said):
    """See the module header; `f` is the placed form, `said` the `Edit.words`."""
    body = {d: [f.at[d][n % 2] + v for n, v in enumerate(symbols.body(v, symbols.stand(v, f.turn[d])))] for d, v in f.devs.items()}
    body.update({m: [*f.at[m], *f.at[m]] for m in f.marks})
    out = []
    for (things, words, kind, line), note in zip(said, schema["notes"]):
        if kind == "title":
            continue
        (x, y), size = note["at"], symbols.LETTERS[kind]
        box, rest = (x, y, x + 0.6 * size * max(map(len, words.split("\\n"))), y + 1.4 * size * (1 + words.count("\\n"))), [t for t in body if t not in things]
        if kind == "heading":
            top = min(body[t][1] for t in things)
            stray = [t for t in rest if t in f.devs and body[t][0] < box[2] and body[t][2] > x and box[3] <= body[t][1] and body[t][3] <= top]
            out += [(line, "only there: %s stands between it and what it is over" % stray[0])] if stray else []
        else:
            far = lambda t: max(body[t][0] - box[2], box[0] - body[t][2], 0) + max(body[t][1] - box[3], box[1] - body[t][3], 0)
            near = min((t for t in rest if t in f.devs), key=far, default=None)
            out += [(line, "only there: it stands nearer to %s" % near)] if near and far(near) < min(map(far, things)) else []
    return out
