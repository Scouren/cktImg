# Drawing a netlist by intent: the four statements

You say what the circuit **is**. The tool turns that into a drawing. You never give a
coordinate, a row, a column, a rotation or a wire path, and no statement takes one.

With no statement you get a plain, legal drawing (the baseline, below). Each statement adds
what the netlist cannot say. Write the fewest that describe the circuit: the 48 circuits of
the blind trial took 1 to 13 lines, 6 on average.

Names are the deck's own (devices `M1`, `R2`, `X1`; nets `vout`, `net3`), case-insensitive.
One statement per line; `#` starts a comment. Put the lines in a file of their own, or in the
deck behind `*@` so a simulator skips them. The order of names inside a `match` or a `stage`
means nothing: only `flow` states an order.

    python3 -m cktimg deck.sp [statements.ctl] -o drawing.svg

## 1. `net <nets> : supply | ground | bias | clock | signal` (what a net is)

| role | say it for | what it does |
|---|---|---|
| `supply` | a rail the reader does not follow | drawn at the top; parts on it stand upright, that end up |
| `ground` | the bottom rail | parts on it stand upright, that end down |
| `bias` | a static line that sets an operating point (`vb1`, `vcasc`, a reference into a gate) | a name at each pin, never wired across the page |
| `clock` | a line that switches devices on and off (`clk`, `phi1`, a gate drive) | a name at each pin; a transistor it gates may be a switch (baseline B1s) |
| `signal` | a net the reader must trace (a feedback line, a long output) | one wire, however far it runs |

`vdd vcc avdd dvdd` are supplies and `0 gnd vss vee` are grounds without a line; say every
other rail. A power input that the path starts from (a converter's `vin`) is the start of a
`flow`, not a supply. Call a line `clock` only when the devices it gates are switches: a
clocked device that sits inside a transistor stack stays upright anyway, and a line that
both switches one device and drives another's gate cannot be split (leave it unsaid).

## 2. `stage <name> : <devices>` (what belongs together)

The devices are drawn as one cluster; no device of another stage stands inside it. Use it
for a gain stage, a bias generator, a feedback network, an output buffer, one cell of
several. A device belongs to one stage at most. Devices you leave out are placed by what
they connect to.

A stage is also how far a mirror reaches (next statement): images in the pair's stage share
its axis.

A stage that stands alone is drawn in a dashed box with its name under it, spelled as you
wrote it (`stage Bias : mb ib` is labelled `Bias`). It stands alone when only names, ports
and rails join it to the rest: say `net vb : bias` for the line that leaves a bias generator
and the generator becomes a boxed island. A stage that a wire joins to the rest gets no box.

## 3. `match <a> <b> [<c> ...]` (what is drawn as copies)

Two devices (a differential pair, a mirror, a cross-coupled pair, matched loads):
- they share a row and are mirror images about a vertical axis;
- the parts in their own columns (their cascodes and loads, in series above or below them)
  are mirrored about that axis with them;
- the one part under both (a tail) sits on the axis;
- every other upright device that swapping `a` and `b` would swap with a twin shares a row
  with that twin. It is **promised** the pair's axis only in the pair's `stage`. The tool
  also gives it that axis when no stage separates them (default D2); put the twins in a
  stage of their own to have them stand as their own group beside the pair;
- gates face each other on a shared gate line or a cross-coupled pair, face outward for a
  pair on one source node with its own gate nets, and are on opposite sides otherwise.

So an input pair with folded-cascode branches is drawn around one axis when all of it is
one stage, and as two modules side by side when the pair and the branches are two stages,
each with its own `match`. Both are common; say which you mean.

A pair whose tail is itself half of another matched pair stands over that half: `match q5
q6`, `match q1 q2`, `match q3 q4` draws a Gilbert cell's two switching pairs over its input
pair.

Three or more devices (a mirror with several outputs, a bank): one row.
Stages: `match cellA cellB` draws the second stage as the mirror image of the first; three
or more are copies in a row. List each stage's devices in corresponding order.

Parts that lie flat (series parts, switches) and blocks are not promised a row by `match`:
they follow the pins they feed.

### `mirror <stage a> <stage b>` (a differential path: one half above, its image below)

The second stage is drawn as the image of the first below one level axis (M5): the + half of
a fully differential switched-capacitor circuit above its op-amp, the - half mirrored under
it. List both stages' devices in corresponding order. The axis is the middle of the pins a
shared device has on a net and on that net's image (the op-amp's two inputs), so the drawing
without stage b is placed first and b is added as its image. A part that hangs to a rail keeps
its turn and hangs from the image of its wire; a flat part's name goes under it; a two-pin part
outside both stages on a net that is its own image (a resistor to a common-mode level) lies
flat on the axis, and a block outside both on a net and its image (a CMFB) is centred on it.
A part whose image is taken moves down and the read-back says so. Refused, with a note, unless
both names are stages of the same kinds of device in the same order.

## 4. `flow <a> -> <b> -> <c> ...` (which way the signal goes)

Each element is one or more devices or stages, taken as a group; the first and the last may
be nets (the inputs and the outputs).
- Each element is not left of the one before it.
- Nets at the start are inputs and enter from the left; nets at the end are outputs and
  leave to the right. On a mirrored element each may instead stay on its own half.
- A two-pin part named as its own element between the two things it joins lies flat, in
  line (a series resistor, a coupling capacitor, an inductor in a power path), and the nets
  it hands on are wired, never named.
- A clocked transistor named between the things at its two channel ends lies flat in the
  path.

Several `flow` lines are allowed (a second input, a side chain). A line that would reverse
an earlier one is refused. Write a feedback amplifier or a divider forward, as the stage
after the thing it senses; its return is a net (`net fb : signal` wires it).

## The baseline (no statement)

Promised, and checked on every drawing:

| id | rule |
|---|---|
| B1 | a transistor stands upright, source toward its rail (NMOS source down, PMOS source up) |
| B1s | it lies flat when it is a switch: no current path to a rail runs through its channel; or a `clock` gates it and a channel end carries a capacitor, an inductor, a port or a block |
| B2 | a two-pin part with one end on a rail stands upright, that end toward the rail |
| B3 | a transistor and the part in series with it share a column (load, cascode, degeneration; a divider whose tap is read) |
| B4 | a part from a device's output back to its own input is drawn around the device, on the input's side |
| B5 | a two-pin part with an end that feeds only gates, ports or capacitors lies flat |
| B6 | a gate faces what drives it; an input gate faces its port |

Done by default, not promised (what people do often, with the count in `python/defaults.py`
and `python/route.py`):

| id | default |
|---|---|
| W1 | ground is a symbol at each pin |
| W2 | a supply of up to four pins is one bar; a symbol at each pin beyond |
| W3 | any other net is one wire while its pins stand near; a net that spans far is cut where its pins stand apart, the pieces joined by name. `net x : signal` keeps it one wire |
| W4 | wires run level and upright, and straight where they can: a rail runs past its pins so each taps it, a part hanging on a net taps the wire that passes it. A 45-degree stroke is used only in the X where a cross-coupled pair swaps its two gate wires. Once every wire is down, one that crosses others is laid again around them and kept if it crosses less |
| W5 | with no `flow`, devices stand left to right in the order the deck first names them |
| D1 | a cross-coupled pair shares a row, looks inward and draws its X, with its tail on the axis, whether or not you match it |
| D2 | every image of a matched pair mirrors about the pair's axis unless a stage separates them |
| D3 | a series string of parts with one end on a rail is one column |
| D4 | a series string from a device's output back to its input (Miller compensation) lies in one row on the input's side |
| D5 | a part between a supply and a ground stands upright, the supply's end up |
| D6 | a part in parallel with a flat part (an R \|\| C) lies beside it, one row off, its ends tapping the other's |
| D7 | the one part on the node that two mirrored columns share (the load of two tied drains) stands on their axis |
| D8 | as many sources as sinks on one node (two PMOS over two NMOS) stand in columns, paired in deck order |

A drawing much wider than it is tall is folded into bands, like lines of text. A band never
splits a stage, a `flow`, or devices a `match` holds to one row; nets that run from one band
to another are joined by name.

## What comes back

The exit status (0: a legal drawing; 1: the drawing breaks a gate; 2: no device in the
deck, or a file that cannot be read) and this, in circuit terms (the two-stage op-amp below,
with one line too many, `flow vout -> in`):

    11 devices, 9 statement lines
      note      flow vout -> in: refused, an earlier flow line already puts in before vout
      B5   Rz has an end that feeds only gates, ports or capacitors: it lies flat, in line with the signal
      M1   M1 M2 are matched: one row
      M2   M1 and M2 are a pair on one source node with their own gate nets: gates face outward
      M4   M5 is the one part under both M1 and M2: on their axis
      M1   M3 M4 are matched: one row
      M2   M3 and M4 share a gate line: gates face each other
      M1   M8 M5 M7 are matched: one row
      S1   stages in and out do not interleave
      S1   stages in and ref do not interleave
      S1   stages out and ref do not interleave
      F1   flow ref -> in: in is not left of ref
      F1   flow in -> out: out is not left of in
      F2   input vinn enters from the left or on its own half
      F2   input vinp enters from the left or on its own half
      F2   output vout leaves to the right
    outcome: 29 of 29 relations shown
    drawn by name or symbol: vb vss
    in a box of its own: ref
    wire crossings: 0, corners: 6

- A `note` for every line that was refused or adjusted, with the reason; for every terminal
  the router had to join by name for want of a clear path (`net n2: 1 of its 4 terminals
  joined by name, no clear path for a wire (M6.g)`); and for anything it had to move.
- The read-back: each relation the tool took from your lines, as a sentence, marked
  `[NOT SHOWN]` when the finished drawing does not show it. Read it before you accept a
  drawing: a `match` that found no images, or a stage that swallowed a device you meant
  elsewhere, shows here.
- The outcome: how many relations the drawing shows, which nets are drawn by name or by
  symbol, which stages stand in a box of their own, how many times two wires cross and how
  many corners the wires make (fewer is straighter).
- `ILLEGAL <gate> <sentence>` lines, if any. A legal drawing has none: every net is joined
  by wire or by name and nothing else is (`lvs`), no two symbols overlap (`overlap`), no
  wire enters a symbol (`pierce`).

## 5. For a program: `devices`, `symbols`, `place`

A program that knows more than the deck (SpiceRack, with a PDK's device table; Schemify, with
its symbols) hands that knowledge in as data. It is never a statement and never carries a
coordinate. `draw(deck, statements, *, devices=None, symbols=None)` and `place(...)` (the same
arguments) take them; with neither, the drawing is what sections 1 to 4 describe.

**`devices`**: `{master: object}`, the master being the model or cell name an `X`, `N` (or
`M`, `J`, `Q`) card ends with, case ignored; a key may also be a device's own name, as the
deck writes it, and that entry wins over its master's (a program that knows each instance,
such as Schemify, keys by device). The object has `cls`, `polarity`, `terminals`, `roles` and
`tags` (a `sprack.Device` does; cktImg imports nothing from it). An `X` or `N` instance whose
entry's `cls` is `nmos pmos npn pnp njfet pjfet nmes pmes diode res cap ind` (or `mos bjt jfet
mesfet`, with its polarity, else the one the model's `.model` type or name reads as) is drawn
as that device, each node on the pin its
`roles` entry names (`drain gate source bulk`, `collector base emitter`, `anode cathode`; a
resistor, capacitor or inductor takes the first two nodes that are no body), whatever order
the terminals come in. A terminal beyond those whose role is `bulk`, `body`, `substrate`,
`well` or `shield` is a body: it is named, never placed or wired, and comes back in the
device's `nets` and `terminals` under the terminal's name. Three classes take their pins by role too. `switch`: the two terminals whose role is `a`, `b`
or `channel` are the channel, drawn with the switch symbol; every other terminal (its clock,
the clock's complement, a driver's supply) is a body: named, never wired. Its label is the net
of its `clock` role (`clk`, `phase`, `control`; else `clock_b`), with its name small under it.
`opamp` (fully differential too): `inp`/`in+`, `inn`/`in-` on the left (the inverting one on
top), `out`, `outp`/`out+`, `outn`/`out-` on the right (the one in phase with the top input on
top), `supply` and `cmfb` on top, `ground` and any other role at the bottom, each named inside
the triangle when its net has another name; a body role is a body. `block`: a box with each pin
on the side its role says (`left right top bottom`, or the op-amp roles). An op-amp found by
name may have two outputs. Any other master is a block. `tags` are kept on the device; those in `rvt lvt hvt
slvt sram thick_ox finfet` are drawn as a small text badge by its name (class `badge` in
the SVG; the badge is not geometry), and no other tag is.

**`captions`**: `{device name: text or [lines]}`, written small under the device's name (a
value, a size; inside a block's box, under its name) and given room beside a transistor's column; a switch's caption replaces its
clock as its label. Text only, never geometry. `render_svg(schema, negative=nets)` draws those
ground nets as a named bottom rail (a negative supply) instead of the ground symbol.

**`symbols`**: plain data, `{"unit": int, "masters": {master: Symbol}, "classes": {cls: Symbol},
"instances": {device name: Symbol}}` (each table optional), a Symbol being `{"pins": [{"name",
"x", "y", "hidden"?}], "box": [x0, y0, x1, y1]}`. For each device the first that fits is used:
`instances[name]` (one device's own symbol, for a program that draws each instance with the
cell it is), `masters[master]`, `classes[class]`, the built-in symbol, a generated box. The class is `nmos pmos npn pnp njfet pjfet res cap ind
diode vsource isource switch opamp block` or the card's type (`vcvs`, ...). `symbol_from`
on each placed device says which was used (`instance`, `master`, `class`, `builtin`, `box`); a symbol
that cannot be used is said in `notes` with the reason, and the next is tried.

The canonical frame: lengths are the caller's own; `unit` is the caller's pin-to-pin length of
a two-pin symbol (cktImg's is 40 px, so a length `v` is `v * 40 / unit` px). x grows right, y
grows down, the origin is the symbol's own origin, wherever the caller put it. A pin must
come to a multiple of 10 px; one that does not refuses the symbol. `box` is the region no
wire or symbol enters: a pin lies on its edge or outside it (the box grows to hold it); a pin
inside it refuses the symbol, given or grown. A body terminal of `devices` is never wired, so
its pin may lie anywhere on the grid. A wire leaves a pin straight away from the box.

What each kind of device may be: a two-pin part takes its first two non-hidden pins as `a`
and `b`, on opposite sides of the box. A transistor takes `D`, `G`, `S` (`C`, `B`, `E` for a
bipolar; else the first three pins in that order) with the drain and source on opposite sides
and the gate on a third; a pin named `B`, `bulk` or `body` is the body: it is reported but never
wired. With `devices` roles, the roles say which pin is which, whatever the pins' names and
order. A block takes each of the deck's pins by name, else by the order of its pins; any
box, any pins. Any turn the placer chooses for a transistor or a two-pin part is honoured: it
turns the symbol, so its pins stay the caller's. Pins and body are used by the placer, the
router, the gates and the renderer alike, so every wire ends on a supplied pin.

The placement (what `place` returns, and `Result.schema`) is plain data: `devices`
(`name`, `type`, `nets` by pin, `x`, `y` the origin, `terminals` the point of every pin,
`tags`, `symbol_from`, and for a caller's symbol `rotation` 0/90/180/270, `mirror`
`none`/`x`, and `symbol.names` {terminal: the caller's pin name}), `wires` (`net`,
`segments`), `markers`, `labels`, `junctions`, `symbol_unit` and the other keys of the corpus
schema. All lengths are px (the caller's `x * 40 / unit`). To stand a symbol: mirror it about
the vertical axis first if `mirror` is `x`, turn it `rotation` degrees clockwise (y down), then
add `x`, `y`; each pin lands on its `terminals` point. The report is `{"legal", "findings",
"notes", "outcome", "read_back", "start", "moved"}`: the read-back text of the command line, as data.

    from collections import namedtuple
    from cktimg import place

    Device = namedtuple("Device", "cls polarity terminals roles tags")
    devices = {"sky130_fd_pr__nfet_01v8": Device("nmos", "n", ("d", "g", "s", "b"),
                                                  ("drain", "gate", "source", "bulk"), frozenset({"rvt"}))}
    nfet = {"pins": [{"name": "D", "x": 20, "y": -20}, {"name": "G", "x": -20, "y": 0},
                     {"name": "S", "x": 20, "y": 20}, {"name": "B", "x": 20, "y": 0, "hidden": True}],
            "box": [-20, -20, 20, 20]}
    symbols = {"unit": 40, "masters": {"sky130_fd_pr__nfet_01v8": nfet}}
    deck = "X1 out in 0 0 sky130_fd_pr__nfet_01v8 w=1 l=0.15\nR1 vdd out 10k\n"
    placement, report = place(deck, devices=devices, symbols=symbols)
    for d in placement["devices"]:
        print(d["name"], d["symbol_from"], d["rotation"], d["mirror"], d["tags"])
    print(report["legal"], len(placement["wires"]) > 0)

prints:

    X1 master 0 none ['rvt']
    R1 builtin 0 none []
    True True

**`start`**: a placement `place` returned, given back (data in, never a statement; it carries
the coordinates, the read-back never does). `draw` and `place` take `start=`.

- Added: every device of the start that the deck still has is unchanged (same type and
  master), and the deck's new devices are two-pin parts or blocks only (a removed two-pin part
  or block is fine). Every kept device is exactly where it was, with its orientation; only
  the new ones are placed, beside the pins they serve, and every wire is routed afresh. A new
  part is attached, not given a row, so a part the baseline would stand upright (B2, D5) may
  lie flat; and the router can be slow where a new part sits in a crowded gap.
- Reseeded: anything else (a new or removed transistor, a changed master): every device is
  placed afresh, but a kept upright transistor keeps the gate side it had. A flat transistor's
  flip is not kept. The report says which kept devices moved.
- The same, if the drawing around the kept devices is not legal, or a new part would stand left
  of or above them.

The report gains `start` (`added`, `reseeded`, or null when no device of the start is in the
deck) and `moved` (kept devices that are not where they were; empty when `added`); the
read-back has a `start:` line with the reason and the names. A start that is not a placement
raises ValueError.

A program that keeps its own drawing (the person may have moved or turned a device since)
gives each kept device as it stands there, in the placement's public fields only: `{"name",
"x", "y", "rotation", "mirror"}`, `x`, `y` the origin of the caller's symbol on the 10 px grid.
cktImg takes the orientation whose pins land where that turn puts the symbol's, or, for a turn
the placer never gives (an n-transistor upside down), the nearest one, keeping the place; the
type and master are the deck's. A device drawn with no caller's symbol is placed afresh.

    deck2 = deck + "C1 out 0 1p\n"
    placement2, report2 = place(deck2, devices=devices, symbols=symbols, start=placement)
    kept = placement2["devices"][0]["x"] == placement["devices"][0]["x"]
    print(report2["start"], report2["moved"], kept, report2["legal"])

prints:

    added [] True True

## Examples

Two-stage op-amp (`M1 M2` pair, `M3 M4` mirror load, `M5` tail, `M6 M7` second stage,
`Cc Rz` compensation, `M8` bias diode):

    stage in  : m1 m2 m3 m4 m5
    stage out : m6 m7 cc rz
    stage ref : m8 iref
    match m1 m2
    match m3 m4
    match m8 m5 m7
    flow ref -> in
    flow vinn vinp -> in -> out -> vout

LDO (`X1` error amplifier, `MP` pass device, `R1 R2` divider, `CL` load):

    net vb1 vb2 : bias
    stage div : r1 r2
    flow vref -> x1 -> mp -> div -> cl -> vout

Switched-capacitor sampler (`M1`, `M5` series switches, `CS` sampling cap, `X1 X2` amps):

    net phi1 phi2 : clock
    flow vin -> m1 -> cs -> x1 -> m5 -> x2 -> vout

Folded cascode as two modules (input pair, then the cascode branches about their own axis):

    net vb1 vb2 vb3 : bias
    stage in   : m1 m2 m3
    stage casc : m4 m5 m6 m7 m8 m9 m10 m11
    match m1 m2
    match m4 m5
    flow vinp vinn -> in -> casc -> voutn voutp

The same circuit around one axis (pair in the middle, branches flanking it):

    net vb1 vb2 vb3 : bias
    stage amp : m1 m2 m3 m4 m5 m6 m7 m8 m9 m10 m11
    match m1 m2
    flow vinp vinn -> m1 m2 -> voutn voutp

The decks in `tests/decks/` carry their statements inline; `docs/gallery/` holds what each
draws.

## 6. With a schematic editor: `cktimg.cadence`, the worked example

`cadence.py` is how cktImg is used alongside a schematic editor, written out for Cadence
Virtuoso: the editor's own symbols go in, and what comes out is what the editor has to create.
Nothing else in cktImg depends on it. For another editor, start from it: the four calls stay
the same, and three things change with the editor.

- Its symbols: where each pin is, its grid, and which way y grows (`symbols_from` takes y up).
- Its names for the eight orientations. `orient(rotation, mirror)` gives Virtuoso's; an editor
  that mirrors about the vertical axis and then turns clockwise, as cktImg does (xschem), can
  use `rotation` and `mirror` as they are.
- How it is told: a file format, or calls to its API, one for each instance, wire, pin and
  label of the plan.

The calls:

    table = cadence.symbols_from(masters=..., instances=..., classes=..., grid=0.0625)
    placement, report = place(deck, statements, devices=devices, symbols=table)
    plan = cadence.export(placement, table)
    assert cadence.verify(plan) == []

`symbols_from` takes Virtuoso's symbol geometry (pin centres and bBox, user units, y up; any
other key, such as `"cell": [lib, cell, view]`, is kept) and returns a `symbols` table whose
pitch is the coarsest multiple of the grid that keeps every pin on it (one pitch is 10 px).
A pin off the grid raises ValueError naming it. A pin marked `hidden` (a body, a switch's
clock) is never wired; the box, which in Virtuoso also holds the labels, is cut back to every
other pin inside it. `export` turns a placement drawn with that table into plain data in user
units: instances (origin and orient, `R0 R90 R180 R270 MY MX MYR90 MXR90`, found by comparing
cktImg's turn with Virtuoso's matrices through the flip of y), wires split so every joint is an
end, the cell's pins (one a net), and net labels (rails, names, bodies; each with a stub when it
sits on no wire). Every pin of every instance is checked against the drawing's `terminals`.
`verify` reads the plan's nets back from its geometry and names alone, as Virtuoso would.
