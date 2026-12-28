# Changelog

What changed for someone drawing netlists with cktImg. Newest first.

## Unreleased

- Hints: lines that say how a drawing looks (`row column left above face wire name sign port cross
  tight loose parallel bus hide note`) and shorthands for repeated things (`string tree grid`, `match
  a/b`, `mirror a/b`, `match` of stages, whose copies now follow the hints inside the first). A hint
  replaces what it names in the plain drawing; the rest stays or gives way. Without a hint every
  drawing is what it was. The manual starts with one page to work from.
- The read-back of a drawing with hints is in hints: what became of each line and which line it goes
  against, the order of the page, the crossings, and the rest of the drawing as lines to change.
- Command line: `--expand`, `--suggest`, `--draft`, `--describe`, `--since`; `describe(schema)` from
  Python, `ports=` and `asides=` on `draw` and `place`.
- A drawing with hints also has to keep its texts off each other, off the symbols and off the wires
  (gate `text`). Every hint is judged on the finished drawing, not on what the solver meant.
- `match` of two stages no longer crashes when a part hangs from the second one.
- `tools/roundtrip.py`, `tools/compare.py`.
- `devices` classes `switch` (channel wired, clock and the rest named; labelled by its clock),
  `opamp` (fully differential, pins by role) and `block` (pin sides by role); an op-amp found
  by name may have two outputs; controlled sources take their control pair on the left.
- `captions=` on `draw`/`place`: small text under a device's name, with column room.
- `mirror <stage a> <stage b>` (M5): a differential path's lower half as the upper one's image.
- Wiring: two pins of a named net facing each other a short clear run apart share one wire
  and one name; a net with a body terminal names every wired piece of it.
- `cadence.py`: Virtuoso symbol geometry in, Virtuoso plan out, nets read back. It is the worked
  example of using cktImg alongside a schematic editor (CONTROLS.md, section 6).
- `render_svg(negative=)`: a negative supply drawn as a named bottom rail.
- Placement defaults: a part in parallel with a flat part (R || C) lies beside it, one row off,
  on the side away from its neighbours (D6); the one part on the node two mirrored columns
  share (the load of two tied drains) stands on their axis, as a tail does (D7); as many
  sources as sinks on one node stand in columns, in deck order (D8); a pair on its own source
  node whose gate is a named reference still looks outward; a pair over another pair's half
  takes no images of its own (they belong to the outer axis), and the contract no longer
  promises a pair matched on its own tail as an image of another pair outside its columns.
- Lane parts stand clear of the names written over flat parts, and keep their own clear.
- Wiring: a wire that crosses others is ripped up and laid again once all are down, and kept
  when it crosses less (W4).
- A block's caption (a controlled source's gain) is written small under its name, inside it.

## 0.1.3 (2026-11-30)

Fixed:

- A device known through `devices` and drawn with the caller's symbol takes its pins by role. A
  diode whose terminals list the cathode first was drawn with its anode on the cathode's pin,
  and reported legal (since 0.1.0, with `devices` keyed by master).
- A symbol whose grown box encloses a pin is refused with the reason instead of raising
  `TypeError`.

Added:

- Body terminals: a resistor's, capacitor's, bipolar's or fifth MOS terminal whose role is
  `bulk`, `body`, `substrate`, `well` or `shield` no longer makes the device a block. It is
  named, never placed or wired, and its pin may lie anywhere, inside the box too.

## 0.1.2 (2026-11-30)

Added:

- `devices` may be keyed by a device's own name, as the deck writes it; that entry wins over
  its master's. A program that knows each instance (Schemify, from each cell's device class and
  pin order) can say what every device is, whatever its model or subcircuit is called.
- An `N` card is matched to `devices` as an `X` card is. A family class (`mos`, `bjt`, `jfet`,
  `mesfet`) with no polarity takes the one its model's `.model` type or name reads as, instead
  of falling back to a block.

## 0.1.1 (2026-11-30)

Fixed:

- An `N` card (a Verilog-A instance, its model compiled through OSDI) is read instead of
  skipped: one with four nodes whose model is a MOSFET's (its `.model` type, else a name
  holding nmos, pmos, nfet, pfet, nch or pch) is that MOSFET, as an `M` card, so a cell of
  ASAP7's BSIM-CMG FinFETs (`N d g s b nmos_rvt`) draws as a MOSFET cell; any other is a block
  named by its model, as an `X` card is (`devices` knowledge first).

## 0.1.0 (2026-11-29)

The first release of the pure Python cktImg (standard library only, Python 3.10 or newer),
which draws a SPICE deck from four kinds of statement. It is a rewrite, not a continuation:
the tags v1.0.0 to v2.1.0 belong to the retired Zig engine line, and nothing of that line's
API, binaries or steering verbs remains.

Compared with the Zig engine:

- Its C ABI, `cktimg-json`, `cktimg-tex`, `cktimg.wasm`, the LaTeX package and the `*@`
  steering rungs are gone.
- The input is a deck plus `net`, `stage`, `match` and `flow` statements, in a file of their
  own or behind `*@` in the deck. No statement takes a coordinate, a row, a rotation or a wire
  path.

Added:

- `cktimg.draw(deck, statements)` returns the drawing as plain data (`r.schema`), its gate
  findings and the outcome of every relation asked for; `render_svg` and `read_back` turn it
  into SVG and a description in circuit terms. `python3 -m cktimg deck.sp [statements]` does
  the same from the command line, with `--json` for the schema.
- Three gates checked from the finished geometry alone: the nets read back are the deck's
  nets, no two symbols overlap, no wire enters a symbol.
- Placement: matched pairs drawn as mirror images about an axis, nested pairs, a stage that
  stands alone in a labelled box, flows left to right, long drawings folded into bands, every
  settled place on the 10 px grid.
- Routing on a grid maze: rails run past their pins, hanging parts tap with a T, the cheapest
  join first; wires are looked up in a grid, and a search stops early when its target cannot
  be reached.
- For programs: `devices=` (a PDK master's `X` instance draws as the device it is),
  `symbols=` per instance, master or class, `place()` returning the placement and report,
  and `start=` to keep an earlier placement (or the program's own drawing) where it still
  holds.
- E, G, S and T with four nodes are blocks of four pins; W is a switch.
- The corpus sweep (`tools/corpus.py`) and the gallery golden (`tools/gallery.py --check`).

## The retired Zig engine (v1.0.0 to v2.1.0)

The tags v1.0.0 to v2.1.0 are the earlier Zig engine, whose history this repository no longer
continues. Their notes are in `CHANGELOG.md` at the tag
[v2.1.0](https://github.com/Scouren/cktImg/blob/v2.1.0/CHANGELOG.md).
