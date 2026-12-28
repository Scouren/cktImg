"""Do the hints say all of a drawing, and does one of them change only what it names?

usage: python3 -I tools/roundtrip.py deck.sp [deck.sp ...]             each fixture and its drawing
       python3 -I tools/roundtrip.py EXAMPLES [--split test|train]     the corpus of tools/corpus.py
       python3 -I tools/roundtrip.py --still ...                       a title alone: does it leave the drawing as it is?
       python3 -I tools/roundtrip.py --local deck.sp hints.ctl         take each hint out in turn

The round trip: a finished drawing is written as hints (`lines.write`); a drawing is made from those lines
alone, with nothing of the first under it; the two have to be one drawing up to spacing (`form.differ`: how each
symbol stands, what each line of wire joins, what is named, and the order of all of it on both axes), and the
second legal. What does not come back is a hole in the language or in the solver, and is listed by kind.
"""
import argparse, collections, itertools, os, re, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _src  # noqa: E402,F401  (cktimg from ../python)
from cktimg import draw, form, gates, hints, ink, lines, settle
from cktimg.circuit import Ckt


def met(text):
    """What is on what in a sentence of `gates.written`, whichever way round it says it. Two names on each other are the same trouble as
    the wire of one through the other: a name stands at its wire's end."""
    two = re.split(" lies over | runs through ", text)
    names = [re.sub("^(the name|a wire of net) ", "", t) for t in two]
    return frozenset(names if all(a != b for a, b in zip(names, two)) else two)


def trip(schema):
    """-> (the lines, what differs and what is illegal after the round trip) of a finished drawing. Draws over `schema`. A text in
    the way that the drawing itself has is part of it."""
    c = Ckt(schema)
    schema.pop("notes", None)                          # they are no part of the form
    had = {met(t) for _, t in gates.written(schema, c)}
    f = form.read(schema, c)
    said = lines.write(f)
    e = hints.edit(form.blind(f), [hints.Hint(l) for l in said], c)
    s = settle.settle(e.form, e.orders)
    bad = ["refused: %s: %s" % n for n in e.notes] + ["refused: %s" % o[4] for o, _ in s.refused] + ["bent: %s on %s" % b for b in s.bent]
    bad += form.differ(f, s.form)
    ink.stamp(s.form, schema, c)
    again = Ckt(schema)
    return said, bad + ["illegal: %s" % t for _, t in gates.check(schema, again)] + ["text: %s" % t for _, t in gates.written(schema, again) if met(t) not in had]


def local(deck, text, **given):
    """[(line, pairs, devices, nets, faults)] for each hint: how many pairs of devices it does not name stand another way to each
    other without it, how many such devices are turned another way, how many nets it does not name are wired another way, and what is
    faulty in the drawing then that is not with it."""
    lines, out = [l for l in text.splitlines() if l.split("#")[0].strip()], []
    look = lambda r: r.hints.after if r.hints else form.read(r.schema, r.circuit)
    first = draw(deck, text, **given)
    whole = look(first)
    e = hints.Edit(whole, draw(deck, "", **given).circuit)
    sign = lambda f, a, b: [(f.at[a][n] > f.at[b][n]) - (f.at[a][n] < f.at[b][n]) for n in (0, 1)]
    style = lambda f, n: (any(f.net(r) == n for r in f.runs), sum(f.nets[p] == n for p in f.said))
    for line in lines:
        r = draw(deck, "\n".join(l for l in lines if l is not line), **given)
        f = look(r)
        said = {t for w in re.sub(r"^\s*(\*@)?", "", line).lower().replace("/", " ").split() for t in (w, *hints.expand(w))}
        named = {d for d in whole.devs if d in said or any(t.startswith(d + ".") for t in said)}
        nets = {n for n in whole.names if n in said or any(whole.net(t.lstrip("@")) == n for t in said)} | {whole.nets.get(p) for p in whole.pins if whole.pins[p][0] in named}
        rest = [d for d in whole.devs if d not in named]
        out.append((line, sum(sign(whole, a, b) != sign(f, a, b) for a, b in itertools.combinations(rest, 2)),
                    sum(not form.same_ways(whole, f, d) for d in rest), sum(style(whole, n) != style(f, n) for n in whole.names - nets), [t for g, t in r.findings if (g, t) not in first.findings]))
    return out, len(e.form.devs)


def still(deck):
    """-> ([], what is not where it was in the plain drawing, to the pixel, and what is newly faulty, when the hints say nothing about
    places: a title, a heading over one part, all texts hidden)."""
    deck = re.sub(r"(?m)^\*@.*\n", "", deck)
    plain = draw(deck)
    names = [d["name"] for d in plain.schema["devices"]]
    r = draw(deck, "note : a title\nnote over %s : a heading\nhide %s" % (names[len(names) // 2], " ".join(n + ".text" for n in names)))
    at = lambda q: {**{d["name"]: (d["x"], d["y"], d["terminals"]) for d in q.schema["devices"]}, "a wire": q.schema["wires"], "a mark": [(m["net"], m["at"]) for m in q.schema["markers"] + q.schema["labels"]]}
    was, now = at(plain), at(r)
    return [], ["%s moved" % n for n in was if was[n] != now[n]] + ["illegal: %s" % t for _, t in r.findings if (_, t) not in plain.findings]


def decks(args):
    """[(name, deck text)] of the paths given."""
    if os.path.isdir(args.path[0]):
        from corpus_lib import load_all
        folder = {"ag": "analoggenie", "amsnet": "amsnet", "ar": "analogretriever", "ct": "circuitthink"}
        for c in load_all(args.path[0], args.split):
            if c.clean():
                yield c.id, os.path.join(args.path[0], folder[c.id.split("-")[0]], c.id + ".cir")
    else:
        yield from ((os.path.basename(p), p) for p in args.path)


def main():
    """Print the tally. -> the exit status, 1 when a drawing did not come back."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="+")
    ap.add_argument("--split", default="test")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--still", action="store_true")
    ap.add_argument("-v", action="store_true", help="each drawing that did not come back, and why")
    args = ap.parse_args()
    if args.local:
        rows, n = local(*(open(p).read() for p in args.path))
        for line, pairs, turned, nets, faults in rows:
            print("%3d of %d pairs  %d turned  %d nets  %s%s" % (pairs, n * (n - 1) // 2, turned, nets, line, "   FAULTY: %s" % faults[0] if faults else ""))
        return int(any(row[4] for row in rows))
    kinds, total, same, lines = collections.Counter(), 0, 0, 0
    for name, path in decks(args):
        with open(path) as f:
            deck = f.read()
        try:
            r = draw(deck)
        except AssertionError:                         # the plain drawing itself fails: nothing to bring back
            print("%-14s no drawing" % name)
            continue
        total += 1
        try:
            said, bad = still(deck) if args.still else trip(r.schema)
        except Exception as e:                         # a crash is one more way not to come back
            said, bad = [], ["crash: %s in %s" % (type(e).__name__, traceback.extract_tb(e.__traceback__)[-1].name)]
        lines += len(said)
        same += not bad
        kinds.update({b.split(":")[0] if ":" in b[:9] else "order" for b in bad})
        if bad and args.v:
            print("%-14s %s" % (name, "; ".join(bad[:3])))
    print("%d drawings, %d come back the same and legal (%.1f%%), %.0f lines each" % (total, same, 100.0 * same / max(total, 1), lines / max(total, 1)))
    for kind, n in kinds.most_common():
        print("  %-8s %d" % (kind, n))
    return int(same != total)


if __name__ == "__main__":
    sys.exit(main())
