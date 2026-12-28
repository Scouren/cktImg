"""usage: python3 -m cktimg deck.sp [statements.ctl] [-o out.svg] [--json out.json] [-q]
       ... --since old.json     and what changed since that drawing (one that --json wrote)
       python3 -m cktimg --expand deck.sp [statements.ctl]     the core hints the shorthands stand for
       python3 -m cktimg --suggest deck.sp [statements.ctl]    the shorthands this netlist bears out, to take or leave
       python3 -m cktimg --draft deck.sp [statements.ctl]      those, and a line for all else: a file to edit
       python3 -m cktimg --describe out.json                   a finished drawing (from --json) as hints

Draws the deck. Statements come from `*@` lines in the deck and from the optional file.
Prints the read-back. Exit status: 0 legal drawing, 1 the drawing breaks a gate, 2 bad input.

Without hints the tool draws the deck by rules of its own. A hint changes what it names and leaves the rest.
The core hints:
%s
Shorthands, each standing for core hints (--expand shows them):
%s
docs/CONTROLS.md has all of it, with net, stage, match, mirror and flow."""
import json, sys
from . import describe, draw, hints, render_svg, read_back, short
from .report import changed
from .suggest import draft, suggest

__doc__ %= tuple("\n".join(l for l in m.__doc__.splitlines() if l.startswith("    ") and "->" not in l) for m in (hints, short))
MODES = {"--expand": lambda *t: short.core(getattr(draw(*t).hints, "hints", ())), "--suggest": suggest, "--draft": draft}


def main(argv):
    """Run the command line on `argv` (without the program name). -> the exit status."""
    args, out, js, quiet, mode, old = [], None, None, False, None, None
    it = iter(argv)
    for a in it:
        if a == "-o":
            out = next(it, None)
        elif a == "--json":
            js = next(it, None)
        elif a == "--since":
            old = next(it, None)
        elif a == "-q":
            quiet = True
        elif a in MODES or a == "--describe":
            mode = a
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            args.append(a)
    if not 1 <= len(args) <= 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        texts = []
        for path in args:
            with open(path) as f:
                texts.append(f.read())
        if mode == "--describe":
            sys.stdout.write(describe(json.loads(texts[0])))
            return 0
        if mode:
            print("\n".join(MODES[mode](*texts)))
            return 0
        if old:
            with open(old) as f:
                old = json.load(f)
        r = draw(texts[0], texts[1] if len(texts) == 2 else "")
    except (OSError, ValueError, KeyError) as e:
        print("cktimg: %s" % e, file=sys.stderr)
        return 2
    try:
        if out:
            with open(out, "w") as f:
                f.write(render_svg(r.schema, r.circuit))
        if js:
            with open(js, "w") as f:
                json.dump(r.schema, f, indent=1)
    except OSError as e:
        print("cktimg: %s" % e, file=sys.stderr)
        return 2
    if not quiet:
        sys.stdout.write(read_back(r) + (changed(r, old) if old else ""))
    return 1 if r.findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
