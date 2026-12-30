---@type schemify.Tool[]
return {
  {
    name = "cktimg.draw",
    group = "netlist",
    provides = "draw",
    effect = "spawn",
    fields = {
      { "dir", "str", required = true,
        "The prepared drawing directory: <project>/.schemify/draw." },
      { "program", "str", "Path of the drawing program the engine falls back to; none when null." },
      { "svg", "int", min = 0, max = 1, "1: also write drawing.svg (a preview)." },
      { "symbols", "int", min = 0, max = 1,
        "0: ignore symbols.json and start.json and draw the bare netlist (default 1)." },
    },
    doc = [[
      Draw one deck: the draw directory holds draw.py (SPRack's script of the netlist, which
      defines `c`), symbols.json and start.json; the engine places it and writes placement.json
      and report.json there (and drawing.svg for a preview). netlist.stage and netlist.draw
      call this themselves; it is not meant to be called by hand. Layout hints are SPICE
      comments inside a .subckt, `*@ [weak] <verb> <args>` (any case, names as in the deck; a
      later line beats an earlier one, a strong one a weak one; report.json names each line it
      cannot honour): `left|right|top|bottom <ports>` (symbol sides, in order; unlisted in* and
      vin* go left, the rest right, so list supplies); `role <net>
      supply|ground|input|output|bias|internal` (else by name: vdd* vcc* supply, 0 gnd vss
      ground, vb* bias* bias, in* vin* input, out* vout* vref* output); `group
      pair|mirror|stack|cross <devs>` (diff pair, mirror, cascode column top down,
      cross-coupled); `nogroup <devs>`; `grouping off`; `symmetric <a> <b>`; `axis <dev|net>`;
      `symmetry off`; `above <a> <b> [<c>...]`; `row <devs>`; `order <devs>` (columns left to
      right); `face <dev> <pin> left|right|up|down`; `upright|bridge <dev>`; `label <net>`;
      `wire <net> [ladder|trunk|route]`; `port <net> left|right|top|bottom`; `rail <net>
      bar|each`; `first <nets>`. Geometry lines (cell, at, refdes, route, via) exist: do not
      write them.]],
    example = [[{"dir":"/project/.schemify/draw","program":null}]],
  },
}
