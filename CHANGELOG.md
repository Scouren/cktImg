# Changelog

What changed for someone drawing netlists with cktImg. Newest first.

## 3.0.0 (2026-11-29)

A new cktImg: a pure Python package (standard library only, Python 3.10 or newer) that draws
a SPICE deck from four kinds of statement. It replaces the Zig engine of 1.0.0 to 2.1.0
entirely; nothing of that line's API, binaries or steering verbs remains.

Breaking:

- The Zig engine, its C ABI, `cktimg-json`, `cktimg-tex`, `cktimg.wasm`, the LaTeX package and
  the `*@` steering rungs are gone.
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

## 2.1.0 and earlier

Versions 1.0.0 to 2.1.0 were the Zig engine. Their notes are in `CHANGELOG.md` at the tag
[v2.1.0](https://github.com/Scouren/cktImg/blob/v2.1.0/CHANGELOG.md).
