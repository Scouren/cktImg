"""What comes back to the agent, in circuit terms: verdicts, the read-back, the outcome."""
import collections
import re
from . import form
from .hints import ranged, split
from .ink import segments

MANY = 30                                              # pairs in another order that are worth reading


def read_back(result):
    """-> text: refused or adjusted lines, every relation the statements produced, then what
    the drawing does not show and what is illegal in it. With hints, what `of_hints` says."""
    if result.hints:
        return of_hints(result)
    out = []
    lines = [l.strip() for l in result.statements.splitlines() if l.strip() and not l.strip().startswith("#")]
    out.append("%d devices, %d statement lines" % (len(result.schema["devices"]), len(lines)))
    for n in result.notes:
        out.append("  note      %s" % n)
    st = result.start
    if st["mode"] == "added":
        out.append("  start:    kept the devices that were there where they stood; added %s" % (" ".join(st["added"]) or "nothing"))
    elif st["mode"] == "reseeded":
        out.append("  start:    drawn afresh with the gate sides kept (%s); moved: %s" % (st["reason"], " ".join(st["moved"]) or "none"))
    for n, role in sorted(result.contract.view.k.roles.items()):
        if n in result.circuit.net_pins:                  # a role for a net the deck does not have is a note above
            out.append("  N    net %s is %s" % (n, "a bias line" if role == "bias" else "a " + role))
    for rule, shown, text in result.outcome:
        if rule[0] in "MSFN" or rule in ("B1s", "B4", "B5"):
            out.append("  %-4s %s%s" % (rule, text, "" if shown is not False else "   [NOT SHOWN]"))
    missed = [(r, t) for r, s, t in result.outcome if s is False]
    tally = collections.Counter(r for r, s, t in result.outcome if s is not None)
    out.append("outcome: %d of %d relations shown" % (sum(tally.values()) - len(missed), sum(tally.values())))
    for r, t in missed:
        if r[0] == "B" and r not in ("B1s", "B4", "B5"):
            out.append("  %-4s %s   [NOT SHOWN]" % (r, t))
    named = sorted(n for n, k in result.schema["net_pieces"].items() if k > 1)
    if named:
        out.append("drawn by name or symbol: %s" % " ".join(named))
    if result.schema.get("boxes"):
        out.append("in a box of its own: %s" % " ".join(b["name"] for b in result.schema["boxes"]))
    out.append("wire crossings: %d, corners: %d" % (result.schema.get("crossings", 0), result.schema.get("bends", 0)))
    for gate, text in result.findings:
        out.append("ILLEGAL %-8s %s" % (gate, text))
    return "\n".join(out) + "\n"


def of_hints(result):
    """-> text: what became of each hint; the order of the page; which wires cross; and what no hint asked for, as the
    lines that would say it. All in the words of the hints: any line can be copied, changed and given back."""
    got, lines = result.hints, [l for l in result.statements.splitlines() if l.strip()]
    bad = collections.defaultdict(list)
    for text, why in got.refused:
        bad[text].append(why)
    out = ["%d devices, %d lines" % (len(result.schema["devices"]), len(lines))]
    out += ["note      %s" % n for n in result.notes]
    out += ["shown     %s" % h.text for h in split(result.statements)[1] if h.verb in ("bus", "parallel") and not any(h.text in n for n in result.notes)]
    mine = collections.defaultdict(int)                # a hint -> how many core lines it stands for
    for h in got.hints:
        mine[h.of or h.text] += 1
    for text in [*mine, *(t for t in bad if t not in mine)]:
        kind = "shown" if text not in bad else "partly" if len(bad[text]) < mine[text] or all("pitch" in w or w.startswith("only") for w in bad[text]) else "refused"
        out += ["%-9s %s" % (kind, text)] + ["          %s" % w for w in dict.fromkeys(bad.get(text, ()))]
    lost = [t for rule, shown, t in result.outcome if shown is False and rule[0] in "MSFN"]
    out += ["no more   %s: a hint has it another way" % t for t in dict.fromkeys(lost)]
    out += ["bent      %s reaches %s by a bend: it does not look along that line, or something stands in the way" % b for b in got.bent]
    out += ["named     %s: its net is drawn in pieces, so its name is written on it" % r for r in got.named]
    out += ["crowded   %s and %s: %s" % (*p, "the note has no room there; an order for what stands around it makes some" if "`" in p[0] + p[1] else "no order lets them apart; say one with left or above") for p in got.tight]
    f = got.after
    for axis, way in ((0, "left to right"), (1, "top to bottom")):
        rows = [sorted(row, key=lambda t: (f.place(t, 1 - axis) is None, f.place(t, 1 - axis) or 0, t)) for row in form.order(f, axis)]
        out.append("%s:  %s" % (way, " | ".join(" ".join(ranged(row)) for row in rows)))
    ends = [p for d in result.schema["devices"] for p in d["terminals"].values()] + [m["at"] for m in result.schema["markers"] + result.schema["labels"]]
    wide, high = (max(p[n] for p in ends) - min(p[n] for p in ends) + 2 * form.SPAN for n in (0, 1))
    out.append("page:  %.1f times as %s" % (max(wide / high, high / wide), "wide as high" if wide >= high else "high as wide"))
    out.append("crossings: %s" % (", ".join("%s x %s" % p for p in crossings(f)) or "none"))
    if got.own:
        out.append("no hint asked for this; give a line back changed to change it:")
        out += ["  %s" % l for l in got.own]
    for gate, text in result.findings:
        out += ["ILLEGAL %-8s %s" % (gate, text)] + (["          %s" % w for w in _away(got, text)] if gate == "pierce" else [])
    return "\n".join(out) + "\n"


def _away(got, text):
    """What helps when a wire enters the very part whose pin it is to join: the pin looks away from the rest of its line."""
    f, (net, name) = got.after, re.fullmatch(r"a wire of net (.*) enters (.*)", text).groups()
    out = []
    for h in (h for h in got.hints if h.verb == "wire"):
        for p in (p for p in h.words if p in f.pins and f.pins[p][0] == name.lower() and f.nets.get(p) == net and f.devs[name.lower()].kind != "blk"):
            look, axis = f.pins[p][3:], 0 if f.pins[p][3] else 1
            off = lambda ts: [v for t in ts if (t in f.pins or t in f.at) and f.place(t, axis) is not None for v in [f.place(t, axis) - f.place(p, axis)] if v]
            ends = [t for t in h.words if t in f.pins or t[0] == "@"]
            if any(v * look[axis] < 0 for v in off(ends) or off([*h.head[:1], *h.words])):      # what else is on the line; lines of wire where nothing is
                d, _, pin = p.rpartition(".")
                turn = "`face %s : g %s` turns it" % (d, form.WAYS[tuple(-v for v in look)]) if pin == "g" else "turn %s with `face`, its other end has to fit too" % d
                out.append("%s looks %s, away from what `%s` joins it to: %s" % (p, form.WAYS[look], h.of or h.text, turn))
    return list(dict.fromkeys(out))


def changed(result, before):
    """-> text: what of the drawing `before` (a placement, as --json writes it) is another way in this one."""
    from .arrange import read
    now, was = result.hints.after if result.hints else read(result.schema), read(before)
    both = [d for d in now.devs if d in was.devs]
    lines = lambda f, net: sorted((level, sorted(m for m in ms if m in f.pins)) for r, (level, ms) in f.runs.items() if f.net(r) == net)
    marks = lambda f, net: sorted((p, k) for p, k in f.said.items() if f.nets.get(p) == net) + sorted(k for m, k in f.marks.items() if f.net(m[1:]) == net)
    out = ["%s faces another way" % d for d in both if not form.same_ways(now, was, d)] + ["%s is new" % d for d in now.devs if d not in was.devs]
    out += ["net %s is wired another way" % n for n in sorted(now.names) if lines(now, n) != lines(was, n) or marks(now, n) != marks(was, n)]
    side = lambda f, r: [d for d in both if f.place(d, int(f.runs[r][0])) > f.at[r][int(f.runs[r][0])]]       # what lies beyond a line
    kinds = lambda f, net: sorted((level, sorted(m for m in ms if m in f.pins), side(f, r)) for r, (level, ms) in f.runs.items() if f.net(r) == net)
    for n in sorted(n for n in now.names if not any("net %s is" % n in w for w in out)):       # the same lines, on another side of things
        passed = {d for a, b in zip(kinds(now, n), kinds(was, n)) for d in {*a[2]} ^ {*b[2]}}
        out += ["net %s runs on another side of %s" % (n, " ".join(d for d in both if d in passed))] if passed else []
    order = [d for d in form.differ(now, was) if d.split()[0] in form.WORDS and all(t in both for t in d.split()[1:])]
    out += order[:MANY] + (["and %d more pairs in another order" % (len(order) - MANY)] if len(order) > MANY else [])
    return "changed since the last drawing:%s\n" % ("".join("\n  %s" % w for w in out) or " nothing")


def crossings(f):
    """[(line, line)] of two nets that cross."""
    out, segs = [], [(run, s) for run in f.runs for s in segments(f, run)]
    for run, ((x0, y), (x1, y1)) in segs:
        for other, ((x, v0), (x2, v1)) in segs if y == y1 else ():
            if x == x2 and f.net(run) != f.net(other) and min(x0, x1) < x < max(x0, x1) and min(v0, v1) < y < max(v0, v1):
                out.append((run, other))
    return sorted(set(out))
