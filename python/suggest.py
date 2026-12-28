"""Advice: the shorthands that fit a deck, for the writer of hints to take or leave. Nothing is drawn from it.

    suggest(deck_text, ...) -> [line]        what `python -m cktimg --suggest deck.sp` prints
    draft(deck_text, ...)   -> [line]        those lines, and all the drawing under them has that they do not say
    describe(schema)        -> text          a finished drawing as hints, in shorthand where that says it
"""
import copy
import re
from .arrange import read
from .buses import _run, spell
from .circuit import Ckt, mates_from
from .draw import draw
from .form import blind, differ
from .hints import Hint, edit, expand as each, ranged
from .lines import write
from .netlist import read_netlist
from .settle import settle
from .short import expand

FEW = 3                                                # so many of a kind make a pattern


def suggest(deck_text, statements_text="", **given):
    """The shorthands the netlist bears out, each on a line of its own."""
    out = _parallel(deck_text, given.get("devices"))
    r = draw(deck_text, "\n".join([statements_text, *out]), **given)
    c, f = r.circuit, r.hints.after if r.hints else None
    tries = [*_strings(c), *_trees(c), *_grids(c), *_pairs(c), *_buses(r.schema)]
    for line in tries:                                 # only what the statement itself takes
        got = draw(deck_text, "\n".join([statements_text, *out, line]), **given)
        if not got.hints.refused and not got.findings and not any(line in n for n in got.notes):
            out.append(line)
    return out


def draft(deck_text, statements_text="", **given):
    """The suggestions, then a line for all else the drawing they give has: a file to edit, which draws that same drawing. Those
    that no such file can hold are a comment on top."""
    lines = suggest(deck_text, statements_text, **given)
    for keep in (lines, [l for l in lines if not l.startswith("match")], []):
        r = draw(deck_text, "\n".join([statements_text, *keep, "note : draft"]), **given)
        again = draw(deck_text, "\n".join([statements_text, *keep, *r.hints.own]), **given)
        if not again.hints.refused and not differ(r.hints.after, again.hints.after):
            break
    return ["# %s" % l for l in lines if l not in keep] + keep + r.hints.own


def describe(schema):
    """The hints that say all of a finished drawing: drawn from them it is the same up to spacing. `schema` is `place`'s
    placement, or that with the devices (`x`, `y`, `rotation`, `mirror`), wires, markers and labels of another drawing."""
    c, f, said = Ckt(schema), read(schema), []
    lines = write(f)
    for line in [v for l in [*_strings(c), *_trees(c)] for v in (l, _back(l))] + [*_grids(c), *_pairs(c)]:
        rest = _beside(f, c, [*said, line])
        if rest is not None and len(said) + 1 + len(rest) < len(lines):
            said, lines = [*said, line], [*said, line, *rest]
    return "\n".join(lines) + "\n"


def _back(line):
    """A string or a tree from its other end."""
    head, words = line.split(" : ") if " : " in line else line.split(" ", 1)
    words = " ".join(ranged([t for w in words.split() for t in each(w)][::-1]))
    return "%s : %s" % (head, words) if " : " in line else "%s %s" % (head, words)


def _beside(f, c, said):
    """The lines a form needs beside these shorthands; None when it does not come back from the two."""
    g = copy.deepcopy(f, {id(c): c, **{id(v): v for v in c.devs}})
    e = edit(copy.deepcopy(g, {id(c): c, **{id(v): v for v in c.devs}}), [Hint(l) for l in said], c, shorthands=expand)
    if e.notes:
        return None
    for h in (h for h in e.hints if h.verb == "wire"):     # the lines of wire by the names the shorthands give them
        h.head[0], h.words = e.line(h.head[0]), [e.line(w) for w in h.words]
        run = next((r for r, (level, ms) in g.runs.items() if level == (h.head[1] == "level") and g.net(r) == e.net_of(h.head[0])
                    and {w for w in h.words if w in g.pins} <= ms and (r == h.head[0] or h.head[0] not in g.runs)), None)
        if run is not None:
            _rename(g, run, h.head[0])
    legs = {h.head[0]: next(w for w in h.words if w not in g.pins) for h in e.hints if h.verb == "wire" and len(h.words) == 2 and sum(w in g.pins for w in h.words) == 1
            and h.head[0] not in g.runs}               # a line that only brings one pin to another line is that pin's leg
    given = []
    for h in e.hints:
        if h.verb == "wire" and h.head[0] in legs:
            given.append(Hint("wire %s %s : %s" % (legs[h.head[0]], "upright" if h.head[1] == "level" else "level", next(w for w in h.words if w in g.pins))))
        else:
            words = [legs.get(w, w) for w in h.words if not (h.verb == "wire" and w in legs)]
            given.append(Hint(" ".join([h.verb, *h.head, ":"] if h.head else [h.verb]) + " " + " ".join(words) if h.verb != "face" else h.text))
    rest = write(g, given, e.orders)
    b = edit(blind(f), [Hint(l) for l in [*said, *rest]], c, shorthands=expand)
    s = settle(b.form, b.orders, (), b.even, b.near)
    for leg, host in ((l, q) for l, q in legs.items() if l in s.form.runs):
        level, members = s.form.runs[host]
        s.form.runs[host] = (level, members - {leg} | s.form.runs.pop(leg)[1] - {host})
        s.form.tags.update({host: s.form.tags.pop(leg)} if leg in s.form.tags else {})
    return None if b.notes or s.refused or s.bent or s.uneven or differ(g, s.form) else rest


def _rename(f, run, name):
    """Call a line of wire another way."""
    if run != name:
        f.runs = {name if r == run else r: (level, {name if m == run else m for m in ms}) for r, (level, ms) in f.runs.items()}
        f.at[name] = f.at.pop(run)
        f.tags.update({name: f.tags.pop(run)} if run in f.tags else {})


def _parallel(text, devices):
    devs, out = read_netlist(text, devices=devices)[0]["devices"], []
    while devs:
        same = [d["name"] for d in devs if d["text"] == devs[0]["text"]]
        n = _run(same)[0]
        out += ["parallel %s" % spell(same[:n]).lower()] if n > 1 else []
        devs = [d for d in devs if d["name"] not in same]
    return out


def _strings(c):
    """Chains of parts of one kind, each joint a net of the two alone or a tap."""
    out, seen = [], set()
    two = [v for v in c.devs if v.kind not in ("t", "blk")]
    after = lambda v, net: [w for w in two if w is not v and w.type == v.type and net in (w.net("a"), w.net("b"))]
    for v in two:
        ends = [n for n in (v.net("a"), v.net("b")) if len(after(v, n)) == 1 and n not in c.rails]
        if v.name in seen or len(ends) != 1:
            continue
        chain, net = [v], ends[0]
        while net not in c.rails and len(after(chain[-1], net)) == 1 and after(chain[-1], net)[0] not in chain:
            chain.append(after(chain[-1], net)[0])
            net = chain[-1].net("b") if chain[-1].net("a") == net else chain[-1].net("a")
        seen |= {w.name for w in chain}
        if len(chain) >= FEW:
            down = net in c.ground or net not in c.supply and v.net("a" if ends[0] == v.net("b") else "b") not in c.ground
            out.append("string " + _short([w.name for w in (chain if down else chain[::-1])]))
    return out


def _trees(c):
    """Nets two switches lead to, each on from a net two more lead to."""
    ts = c.ts()
    into = lambda net, but=None: [(v, v.net(q)) for v in ts for p, q in (("d", "s"), ("s", "d")) if v.net(p) == net and v is not but and v.net("g") != net]

    def leaves(net, by, seen):
        two = into(net, by)
        if len(two) != 2 or net in c.rails or net in seen:     # a net met twice: a ring, no tree
            return [net]
        return [n for v, on in two for n in leaves(on, v, seen | {net})]
    out = []
    for net in c.net_pins:
        two = into(net)
        if len(two) == 2 and net not in c.rails:
            ends = leaves(net, None, frozenset())
            if len(ends) >= 4 and len(set(ends)) == len(ends):
                out.append((len(ends), "tree %s : %s" % (net, _short(ends))))
    return [max(out)[1]] if out else []


def _grids(c):
    """Like blocks, one for each crossing of two sets of nets."""
    out, kinds = [], {}
    for v in c.devs:
        kinds.setdefault(v.type, []).append(v)
    for vs in kinds.values():
        pins = sorted(set.intersection(*(set(v.nets) for v in vs)))
        for p in pins:
            for q in pins:
                rows, cols = ([*dict.fromkeys(v.net(x) for v in vs)] for x in (p, q))
                at = {(v.net(p), v.net(q)): v.name for v in vs}
                if p != q and len(rows) > 1 and len(cols) > 1 and len(at) == len(vs) == len(rows) * len(cols) and not {*rows, *cols} & c.rails:
                    out.append("grid " + " / ".join(" ".join(at[r, s].lower() for s in cols) for r in rows))
                    break
            if out and out[-1].split()[1] in [v.name.lower() for v in vs]:
                break
    return out


def _pairs(c):
    """A pair on one source node with its own gates, and all that goes with each."""
    out, used = [], set()
    for i, a in enumerate(c.ts()):
        for b in c.ts()[i + 1:]:
            if a.type == b.type and a.net("s") == b.net("s") and a.net("s") not in c.rails and a.net("g") != b.net("g") and a.net("d") != b.net("d") and not {a.name, b.name} & used:
                mates = mates_from(c, a, b)
                pairs = [(a.name, b.name)] + [(u, w) for u, w in mates.items() if u != w and u not in (a.name, b.name) and list(mates).index(u) < list(mates).index(w)]
                used |= {n for p in pairs for n in p}
                tail = [v.name for v, p in c.net_pins[a.net("s")] if v.name not in used and p in ("d", "a", "b")]
                out.append("match " + " ".join(["%s/%s" % p for p in pairs] + tail[:1]).lower())
    return out


def _buses(schema):
    """Pins of a box that count up, on nets that do too."""
    out = []
    for d in schema["devices"]:
        if d["symbol_from"] == "box":
            pins, nets = list(d["nets"]), list(d["nets"].values())
            i = 0
            while i < len(pins):
                n = min(_run(pins[i:])[0], _run([x or "" for x in nets[i:]])[0])
                out += ["bus " + spell(nets[i:i + n])] if n > FEW else []
                i += max(n, 1)
    return list(dict.fromkeys(out))


def _short(names):
    """Names that count up or down as ranges: `r[3..0]`."""
    return re.sub(",", " ", spell([n.lower() for n in names]))
