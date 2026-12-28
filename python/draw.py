"""The spine: a deck and its statements in, a judged drawing out.

    result = draw(deck_text, statements_text)

Each line below is one stage; every stage is importable on its own and takes plain data.
"""
from .netlist import read_netlist
from .arrange import arrange as rearrange
from .hints import split
from .resolve import resolve
from .controls import parse
from .circuit import Ckt
from .contract import derive
from .place import place as arrange
from .symbols import stamp, stamp_bare
from .route import route
from .boxes import boxes
from . import buses, gates, judge, keep
from .report import read_back
import json


class Result:
    """What `draw` returns.
    schema    the drawing, in the corpus's schema (devices, wires, markers, labels), px
    circuit   `Ckt` of the finished drawing
    contract  the relations the statements and the baseline ask for, and the notes on refused lines
    notes     what the reader, the placer and the router had to adjust, as sentences
    outcome   [(rule, shown, sentence)]: does the drawing show each relation (None: cannot be judged)
    findings  [(gate, sentence)]: what makes the drawing illegal; empty for a legal drawing
    hints     what became of the hints (`arrange.Read`), None for a deck with none
    start     {mode: added | reseeded | None, reason, moved: kept devices that moved, added: new devices}"""
    __slots__ = ("schema", "circuit", "contract", "notes", "outcome", "findings", "statements", "start", "hints")


def draw(deck_text, statements_text="", *, devices=None, symbols=None, start=None, captions=None, ports=None, asides=None):
    """Draw a SPICE deck under its statements. Raises ValueError when the deck holds no device,
    or when `symbols` or `start` is not what it should be. `devices` {master: object with cls,
    polarity, terminals, roles, tags} says what the caller's masters are; `symbols` {unit,
    masters, classes} are the symbols to draw with; `start` is a placement `place` returned,
    to keep its devices where they stood (CONTROLS.md section 5). `Result.start` says what
    became of it. `captions` {device name: text or [lines]} is written by each device, small,
    under its name (a value, a size; a switch's phase): text, never geometry. `ports`: the pins of
    the cell's own symbol where some of them are buses (`t[0..15]`). `asides` {name: (px, px)}: the
    width and height of texts of the caller's own, things a hint can order; a drawing with hints says where they go."""
    r = _draw(deck_text, statements_text, devices, symbols, start, True, captions, ports, asides)
    if r.start["mode"] == "added" and r.findings:        # the kept devices leave no legal drawing: afresh
        r = _draw(deck_text, statements_text, devices, symbols, start, False, captions, ports, asides)
    return r


def _draw(deck_text, statements_text, devices, symbols, start, add, captions=None, ports=None, asides=None):
    schema, inline, notes = read_netlist(deck_text, devices=devices)
    if not schema["devices"]:
        raise ValueError("no device card in the deck" + ("; " + notes[0] if notes else ""))
    cap = {str(k).lower(): [v] if isinstance(v, str) else [str(t) for t in v] for k, v in (captions or {}).items()}
    for d in schema["devices"]:
        if cap.get(d["name"].lower()):
            d["caption"] = cap[d["name"].lower()]
    text = "\n".join(t for t in (inline, statements_text) if t)
    old, new = split(text)
    for h in [h for h in new if h.verb == "parallel"]:
        why = buses.merge(schema, [d for w in h.words for d in buses.expand(w)])
        notes += ["refused `%s`: %s" % (h.text, why)] if why else []
    for d in schema["devices"]:
        del d["text"]
    notes = notes + resolve(schema, symbols)
    names = {}                                         # a bus's own word -> the bus
    for h in [h for h in new if h.verb == "bus"]:
        why = buses.bundle(schema, h.head, h.words, names)
        notes += ["refused `%s`: %s" % (h.text, why)] if why else []
    new = [buses.said(h, names) for h in new if h.verb not in ("bus", "parallel")]
    if buses.held(schema):
        schema["buses"] = buses.held(schema)
    c = Ckt(schema)
    k = derive(c, parse(old))
    plan = keep.plan(schema, keep.public(start, schema, c)) if start is not None else None
    if plan is not None and plan.mode == "added" and not add:
        plan.mode, plan.reason = "reseeded", "the drawing around the kept devices was not legal"
    try:
        placement, groups, more, bands = arrange(c, k, plan)
    except keep.Cannot as e:
        plan.mode, plan.reason = "reseeded", str(e)
        placement, groups, more, bands = arrange(c, k, plan)
    stamp(schema, c, placement, bands)
    routed = more + route(c, k, schema, groups)
    if ports and any(len(buses.expand(p)) > 1 for p in ports) and buses.rename(schema, [p.lower() for p in ports]):
        c = Ckt(schema)
        k = derive(c, parse(old))
    had = {t for _, t in gates.written(schema, c)} if new else ()
    if asides and new:
        schema["asides"] = {n.lower(): list(wh) for n, wh in asides.items()}
    r = Result()
    r.hints = rearrange(schema, c, k, new) if new else None
    notes += [] if new else routed                     # what the plain drawing could not do is no news of this one
    schema["net_pieces"] = gates.pieces(schema)
    schema["boxes"] = [b for b in boxes(schema, c, k) if not r.hints or b["name"].lower() not in r.hints.unboxed]
    r.schema, r.contract, r.statements = schema, k, text
    r.circuit = Ckt(schema)
    r.outcome, _ = judge.check(r.circuit, old)
    texts = gates.written(schema, r.circuit) if r.hints else []
    r.findings = gates.check(schema, r.circuit) + [f for f in texts if f[1] not in had]
    notes += ["as without hints: %s" % t for _, t in texts if t in had]
    stamp_bare(schema)
    r.notes = k.notes + notes
    r.start = {"mode": plan.mode if plan else None, "reason": plan.reason if plan else "",
               "moved": keep.moved(schema, plan) if plan else [], "added": plan.new if plan else []}
    return r


def place(deck_text, statements_text="", *, devices=None, symbols=None, start=None, captions=None, ports=None, asides=None):
    """`draw`, as plain data: -> (placement, report). The placement is the drawing's schema
    (CONTROLS.md section 5: devices with position, turn and every pin's point, wires, labels,
    markers); the report holds `legal`, `findings`, `outcome`, `notes` and the `read_back` text."""
    r = draw(deck_text, statements_text, devices=devices, symbols=symbols, start=start, captions=captions, ports=ports, asides=asides)
    report = {"legal": not r.findings, "findings": [list(f) for f in r.findings], "notes": list(r.notes),
              "outcome": [list(o) for o in r.outcome], "read_back": read_back(r),
              "start": r.start["mode"], "moved": r.start["moved"]}
    return json.loads(json.dumps(r.schema)), report
