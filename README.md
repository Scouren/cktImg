![cktImg](icon.png)

# cktImg

Draw a SPICE netlist as a schematic from what you say the circuit **is**. You write intent in
four kinds of line: what a net is, what belongs together, what is drawn as copies, and which
way the signal goes. cktImg places every device, routes every wire, checks that the drawing
is the deck's circuit, and tells you in circuit terms what it shows. No statement takes a
coordinate, a row, a rotation or a wire path.

Pure Python, standard library only, Python 3.10 or newer.

![a two-stage Miller op-amp, as drawn](docs/gallery/miller.png)

The deck that drew it, `tests/decks/miller.sp`:

```spice
* two-stage Miller op-amp
*@ stage in  : m1 m2 m3 m4 m5
*@ stage out : m6 m7 cc rz
*@ stage ref : m8 iref
*@ match m1 m2
*@ match m3 m4
*@ match m8 m5 m7
*@ flow ref -> in
*@ flow vinn vinp -> in -> out -> vout
.model nch nmos
.model pch pmos
.subckt miller vdd vss vinp vinn vout
M1 n1 vinn tail vss nch
M2 n2 vinp tail vss nch
M3 n1 n1 vdd vdd pch
M4 n2 n1 vdd vdd pch
M5 tail vb vss vss nch
M6 vout n2 vdd vdd pch
M7 vout vb vss vss nch
M8 vb vb vss vss nch
Iref vdd vb 10u
Cc n2 nz 1p
Rz nz vout 1k
.ends
```

## Install

```sh
pip install git+https://github.com/Scouren/cktImg
```

From a checkout, `pip install -e .` works too, as does `nix develop` (Python) or `nix build`
(the package, with the tests run).

## Use

    python3 -m cktimg deck.sp [statements.ctl] [-o out.svg] [--json out.json] [-q]

Statements go in a file of their own or in the deck behind `*@`. With none you still get a
legal drawing. It prints the read-back and exits 0 for a legal drawing, 1 if the drawing
breaks a gate, 2 for input it cannot use.

```python
from cktimg import draw, render_svg, read_back

r = draw(deck_text, statements_text)     # the four statements only, never a position
r.findings                               # [] for a legal drawing
r.outcome                                # [(rule, shown, sentence)], one per relation asked for
svg = render_svg(r.schema, r.circuit)
print(read_back(r))
```

`r.schema` is the drawing as plain data: devices with pin positions, wires, rail symbols,
ports and names. It is what `--json` writes, and the place to start another output format.

## Hints: any drawing, in words

When you know how the drawing should look, say it. `row m1 m2`, `face m3 : g right`,
`wire out level : m4.d @out`: a hint replaces what it names, and all the rest stays as it was or
gives way. Any drawing of level and upright wires can be said this way: the drawings of 5,231
circuits, written as hints and drawn again from those lines alone, come back the same and legal
in 99.9% of the cases (`tools/roundtrip.py`). The read-back says what became of each hint, judged on
the finished drawing, which line it goes against, and all the rest of the drawing as lines to copy and change, so that a
writer who sees no picture can work with it.
[The first page of the manual](docs/CONTROLS.md#the-page-to-work-from) is all a writer needs.

![an amplifier drawn from eleven hints](docs/gallery/amplifier.svg)

## The statements

| statement | says | does |
|---|---|---|
| `net <nets> : supply \| ground \| bias \| clock \| signal` | what a net is | rails at top and bottom; a bias or clock line is a name at each pin; a signal is one wire however far it runs |
| `stage <name> : <devices>` | what belongs together | one cluster, no stranger inside; a stage that stands alone is drawn in a box labelled with its name |
| `match <a> <b> [...]` | what is drawn as copies | one row, mirror images about an axis, their columns and the rest of their images with them, the tail on the axis |
| `flow <a> -> <b> -> ...` | which way the signal goes | left to right; inputs enter on the left, outputs leave on the right; a part named on the path lies flat in it |

[The manual](docs/CONTROLS.md) has every statement, the baseline you get with none, the
defaults, and how to read what comes back.

## What comes back

    outcome: 29 of 29 relations shown
    drawn by name or symbol: vb vss
    in a box of its own: ref
    wire crossings: 0, corners: 6

Before that, there is a line for every relation the tool took from your statements, marked
`[NOT SHOWN]` when the finished drawing does not show it, and a `note` for every line it
refused and every terminal it joined by name because no wire could reach it.

A drawing is **legal** when three gates pass, each checked from the finished picture alone:
the nets read back from its geometry are the deck's nets, no two symbols overlap, and no wire
enters a symbol.

## With SPRack

[SPRack](https://github.com/Scouren/SPRack), which writes a netlist for any SPICE simulator, also writes a `cktimg` dialect: a deck with its
hints as `*@` lines, which `draw` reads as statements.

```python
import sprack, cktimg

c = sprack.Circuit.read(open("tests/decks/miller.sp").read(), "ngspice")
r = cktimg.draw(str(c.netlist("cktimg")), "")
r.findings                               # []
```

SPRack's `Circuit.draw()` and `Circuit.place()` call it in-process, passing the PDK's devices
(`devices=`: a sky130 `X` instance is a transistor, not a box) and a caller's `symbols=`, and
`place` returns the placement and report as plain data; see `docs/CONTROLS.md`, section 5.

## With a schematic editor

cktImg can place an editor's own symbols and hand back what to create there: instances, wires,
pins and net labels, checked against the netlist. [`python/cadence.py`](python/cadence.py) is
the worked example, for Cadence Virtuoso; the manual says
[what to change for another editor](docs/CONTROLS.md#6-with-a-schematic-editor-cktimgcadence-the-worked-example).

## Status

Built and measured, not finished. Every one of the 5,232 decks of the corpus draws legally,
with no crash. Small textbook circuits read like hand drawings; large ones do not yet.

5,232 usable hand drawings, 1,025 of them held out. The people's own figures are in
brackets. [Testing](docs/TESTING.md) has the commands.


5,232 usable hand drawings, 1,025 of them held out. The people's own figures are in
brackets. Commands are in [`TESTING.md`](TESTING.md).

| circuits | statements | legal | relations the drawing shows | every relation shown | terminals joined by name for want of a path | crossings (people's) | corners (people's) |
|---|---|---|---|---|---|---|---|
| 14 fixture decks | inline in the deck (three have none) | 14 of 14 | 272 of 278 | 12 of 14 | 0 | 9 | 65 |
| 48 held-out circuits | written blind by four agents: deck only, no drawing; 280 lines in all | 48 of 48 | 1,431 of 1,452 (99%) | 37 of 48 | 36 of 1,295 terminals | 69 (87) | 573 (457) |
| all 1,025 held-out circuits | read off each drawing by a script (a stand-in for an agent) | 1,025 of 1,025 | 18,645 of 18,882 (99%) | 876 of 1,025 | 410, in 239 circuits | 1,024 (650) | 10,255 (6,390) |
| all 1,025 held-out circuits | none | 1,025 of 1,025 | 15,539 of 15,807 (98%) | 869 of 1,025 | 373, in 218 circuits | 988 (650) | 10,291 (6,390) |
| the other 4,207 circuits | none | 4,207 of 4,207 | 66,244 of 67,284 (98%) | 3,598 of 4,207 | 1,396, in 844 circuits | 3,997 (2,777) | 41,981 (26,081) |

The same contract, asked of the people's own drawings: with the blind statements they show
1,387 of 1,449 relations (96%); with the stand-in statements 17,111 of 18,572 held out and
73,408 of 79,403 in the rest (92% both). So the tool's drawings follow the conventions more
strictly than people do, which is what a tool should do, and says nothing yet about taste.

About 0.25 s a circuit; the largest take up to 10 s. While the placer was built its output
was looked at on the fixtures, the 48 blind circuits and the first 300 held-out circuits
only, so the first three rows say where the tool stands on circuits it was tuned near. The
other 4,900 or so were drawn once, at the end: their legality is untouched evidence.

### Where it falls short


- **Small textbook circuits look right; large ones do not yet.** The 14 fixtures read like
  hand drawings. Circuits of 30 or more devices are legal and ordered but spread out, even
  after folding into bands: placement is constructive (rows, columns, mirrored groups,
  bands), not a search.
- **Dense nets crowd.** A net of many flat two-pin parts, such as an RF tank with its
  varactors, piles into one level.
- **Some wires are given up on.** About 3 terminals in 100 (36 of 1,295 on the blind set)
  are joined by a name because the router found no path where a person did.
- **It turns more corners than people do**: 573 against 457 with an agent's statements,
  10,291 against 6,390 with none.
- **With no statement it is tidy but not clever.** It does not guess pairs, stages or the
  direction of flow, and its crossings are about one and a half times the people's (988
  against 650). With an agent's statements it crosses less than they do (69 against 87).
- **Not every conflict rule of the study is implemented.** A `match` whose gate line ends
  up a name keeps its row; a `flow` between two mirror images is not refused. The read-back
  still marks any relation the drawing fails to show.
- **Two things the four statements cannot say**, both found in the study: that two flat
  chains are parallel lanes of one differential path, and that one particular transistor is
  a switch when its gate line also drives something else.
- **Hints cost time.** About 0.3 s for ten devices, seconds for fifty, a minute at worst.
- **A text can still end up in the way** in about one of 100 drawings with hints; the read-back says so.
- **A subcircuit instance is one block**, not expanded, and **SVG and the schema JSON are
  the only outputs.**

## Gallery

`docs/gallery/` holds the drawing of every deck in `tests/decks/`. The README shows PNG copies of
some of them (`rsvg-convert <deck>.svg -o <deck>.png`), since the Schemify store shows only PNG.

![StrongARM latch](docs/gallery/strongarm.png)

![Gilbert cell](docs/gallery/gilbert.png)

![LC oscillator](docs/gallery/lcvco.png)

![telescopic cascode](docs/gallery/telescopic.png)

![switched-capacitor sampler](docs/gallery/sampler.png)

![LDO](docs/gallery/ldo.png)

## Repository layout

| | |
|---|---|
| `python/` | the `cktimg` package. [Architecture](docs/ARCHITECTURE.md) walks the pipeline, which module owns which table, and what three likely changes would touch |
| `tests/` | the commit tier and the fixture decks. [Testing](docs/TESTING.md) maps each bug class to the oracle that catches it |
| `tools/corpus.py` | the corpus sweep: draws every deck, gates it, and compares it with the person's drawing; `--people` judges the people's drawings instead |
| `tools/statements/` | the 48 statement files four agents wrote blind (deck only, no drawing) in the study |
| `tools/roundtrip.py` | a drawing written as hints and drawn again: is it the same? `--local`: what else moves when one hint is taken out |
| `tools/compare.py` | two xschem schematics of one cell compared: order, turns, joints, ports, crossings, spacing, texts |
| `tools/gallery.py`, `tools/check.py` | regenerate `docs/gallery/` (the SVGs; redo the README's PNGs by hand); check file size and docstrings |
| `icon.png`, `banner.png`, `assets/` | the logo and banner, and the SVGs they are rendered from |
| `docs/` | the manual, architecture, testing notes, [agent rules](docs/AGENTS.md) and the gallery, published by `.github/workflows/docs.yaml` |

## Development

    python3 -W error -m unittest discover -s tests -t .    # the commit tier, about a minute
    python3 tools/gallery.py                                # redraw docs/gallery after a change you mean
    python3 tools/check.py                                  # 500 code lines a file, a docstring on every public item

The tests and tools import the package straight from `python/` (`tools/_src.py`), so a
checkout needs no install. The corpus sweeps need the third-party corpus, which is not in this
repository; see [Testing](docs/TESTING.md).

## Where it came from


A study of 5,232 hand-drawn schematics asked which conventions people follow and which of
them an agent has to be told. Its answer is the contract in `python/contract.py`: seven
baseline rules that hold with no statement and ten more that the four statements switch on,
each a relation a drawing either shows or does not, each counted on the people's drawings
(`python3 -I tools/corpus.py <corpus> --people --stand-in` prints the count per rule). The
placer's defaults that go beyond the contract carry their own counts in
`python/defaults.py` and `python/route.py`.

Two things in this tree differ from the study's contract, both measured before they were
kept: the symmetry finder tells parallel twins apart by their gate net (it finds 69 more
image pairs in the training drawings, of which people drew 65 in one row; all 9 new ones in
the held-out drawings hold), and a flow line that is refused no longer claims its end ports.

The study's report is not part of this branch. Every count it rests on can be printed again
from here with `tools/corpus.py --people`, given the corpus.

## License

MIT. See [LICENSE](LICENSE).
