"""Schemify's drawing plugin: the `cktimg.draw` tool, over the original cktImg (through SPRack's
`c.place`, which draws with `import cktimg`).

A process plugin (docs/plugins/process-plugins.md): one JSON object per line on stdin and
stdout. Schemify holds no drawing logic; the core finds this tool by its name `*.draw` and
sends the prepared directory (`<project>/.schemify/draw`: `draw.py` defines `c`, `symbols.json`,
`start.json`; `symbols.json`'s `devices` is what each device is, by its deck name: its class,
polarity, terminals and their roles, from its cell). The reply names the files written beside
them (`placement.json`, `report.json`, and `drawing.svg` when the request says `svg`).
The process stays warm: both packages are imported once, after the handshake.
"""
import json
import os
import re
import runpy
import sys
from collections import namedtuple

# What cktImg's `devices=` reads of a device (CONTROLS.md section 5).
Device = namedtuple("Device", "cls polarity terminals roles tags")

reply = sys.stdout                                # the protocol; whatever a deck prints goes to stderr
sys.stdout = sys.stderr

hello = json.loads(sys.stdin.readline())          # {"abi": 1, "root": ..., "op_dir": ...}
ROOT = hello["root"]


def send(obj):
    reply.write(json.dumps(obj) + "\n")
    reply.flush()


def plain(e):
    """What the caller reads of exception `e`: its message, engine names left out."""
    text = "no %s" % e if isinstance(e, KeyError) else str(e) or type(e).__name__
    return re.sub(r"\b(?:SPRack|sprack|cktimg|cktImg)\b(?![\w./])", "the drawing engine", text)


def load(name):
    with open(name, encoding="utf-8") as f:
        return json.load(f)


def draw(args):
    """Runs the deck in `dir`, places it, writes `placement.json` and `report.json` there."""
    here = os.path.realpath(os.path.join(ROOT, ".schemify", "draw"))
    if os.path.realpath(args.get("dir") or "") != here:
        raise ValueError("dir must be the project's .schemify/draw")
    program = args.get("program")
    if program:
        os.environ["CKTIMG_JSON"] = program
    else:
        os.environ.pop("CKTIMG_JSON", None)
    os.chdir(here)
    c = runpy.run_path("draw.py", run_name="__main__")["c"]
    symbols = start = devices = None
    if args.get("symbols") != 0:                  # a draw of a bare netlist uses cktImg's own symbols
        symbols = load("symbols.json")
        start = load("start.json")
        devices = {k: Device(v["cls"], v.get("polarity", ""), tuple(v["terminals"]), tuple(v["roles"]), ())
                   for k, v in symbols.pop("devices", {}).items()}
    placement, report = c.place(symbols=symbols, start=start, devices=devices)
    out = [("placement.json", placement), ("report.json", report)]
    for name, data in out:
        with open(name, "w", encoding="utf-8") as f:
            json.dump(data, f)
    files = [name for name, _ in out]
    if args.get("svg"):                           # a preview: the picture too
        import cktimg
        with open("drawing.svg", "w", encoding="utf-8") as f:
            f.write(cktimg.render_svg(placement))
        files.append("drawing.svg")
    return {"files": files}


def main():
    import sprack  # noqa: F401  (warm: the deck's own import and the engine are loaded once)
    import cktimg  # noqa: F401
    # Said once a drawing can start at once: a call waits for the hello outside the window's frame,
    # and for its answer inside.
    send({"abi": 1, "prefix": "cktimg", "functions": [], "tools": ["cktimg.draw"]})
    for line in sys.stdin:
        req = json.loads(line)
        rid = req["id"]
        try:
            if req.get("tool") != "cktimg.draw":
                raise ValueError("unknown tool %s" % req.get("tool"))
            send({"id": rid, "result": draw(req.get("args") or {})})
        except BaseException as e:                # a failed deck is an answer, not a crash
            send({"id": rid, "err": {"code": "X010", "msg": plain(e).replace("\n", " ")[-1000:]}})


main()
