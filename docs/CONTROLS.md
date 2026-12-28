# Drawing a netlist: what you say, and what comes back

You give a deck and, if you like, lines of text. You never give a coordinate, and none comes
back. There are two kinds of line, and you can mix them:

- **Hints** say how it is drawn: what stands in a row, which way a gate looks, which pins one
  straight wire joins. Any drawing made of level and upright wires can be said with them. They
  are this page.
- **Statements** say what the circuit is (`net`, `stage`, `match`, `flow`, `mirror`), and the
  tool turns that into a drawing by rules of its own. They are sections 1 to 4.

With no line at all you get the plain drawing. **A hint replaces what it names. Everything else
stays as it was, or gives way.** Nothing is grouped, lined up or mirrored because the tool
thinks it should be: only a line of yours does that.

## The page to work from

Work in a loop. You need no picture:

    python3 -m cktimg deck.sp my.ctl -o out.svg --json out.json     draw, and read what came of it
    python3 -m cktimg --draft deck.sp > my.ctl                      a first file: the plain drawing, line by line
    python3 -m cktimg --suggest deck.sp                             shorthands that fit this netlist, to take or leave
    python3 -m cktimg --describe out.json                           any finished drawing as hints, in shorthand where it holds
    python3 -m cktimg --since out.json deck.sp my.ctl               the same as the first, and what changed

Lines go in a file of their own, or in the deck behind `*@`. `#` starts a comment.

### Names

| you write | it is |
|---|---|
| `m1` | a device. A transistor stands where its channel runs, so in one column with a resistor their wire is straight |
| `m1.g` | a pin: `d g s` of a transistor, `1 2` of a part with two ends, a block's own pin names. `b`, the body, is there only where the symbol draws one |
| `out` | a net; and the first line of wire of that net |
| `out.2`, `out.tap` | another line of wire of the net `out`. You choose the word after the dot |
| `@out` | the port of the net `out`; `@out.2` is a further mark of that net |
| `m1.x` | after `cross m1 m2`: the far end of the slanted wire from m1's gate |
| `m[0..3]`, `r[3..0].1` | m0 m1 m2 m3; r3.1 r2.1 r1.1 r0.1 |
| `r1.wire` | the first line of wire of a net that has the name of a device |

Capital letters do not matter. A stage's name stands for its devices.

### The core hints

| hint | what it says |
|---|---|
| `row a b c` | level with each other, in this order from the left |
| `column a b c` | in one upright line, in this order from the top |
| `left a b c`, `above a b c` | the order only |
| `face m1 m2 : g left` | which way pins look: `left right up down`. Two pins with a comma: `face m1 : d up, g left` |
| `face @out : right` | which side a name stands on, for a port on no wire or `m1.g` that carries a name |
| `wire out level : m1.d r1.2 @out` | one straight line of wire, `level` or `upright`, and all it joins: pins, ports, other lines of the net |
| `name`, `sign`, `port` | what a pin carries instead of a wire: its net's name, a rail's symbol, the port. `name bias : m5.g m6.g`; without a net, `sign : m1.s m2.s` is each pin's own |
| `name out : out.2` | the net's name written on a line of wire, where no other wire runs through it |
| `cross m3 m4` | the two gate wires of a cross-coupled pair as an X |
| `tight a b c`, `loose a b c` | as near as they go; more room than they need |
| `parallel m[0..5]` | equal devices in parallel as one symbol, which is then called `m[0..5]` |
| `bus d[0..3]`, `bus data : d0 d1 d2 d3` | nets drawn as one thick wire; `data` is then its name in your lines |
| `hide m1.b r1.text bias.box` | a body pin, where one is drawn; all a part writes but its name; the box around a stage |
| `note : words`, `note over a b : words`, `note a : words` | a title over the page; a heading right above these things and the lines they reach up to, at their left end; small words right under one device. Everything else makes room. `\n` breaks a line |

A wire with a corner is two lines that name each other:

    wire out upright : m4.d m2.d
    wire out.2 level : out @out

The members of a line may come in any order, except a port: it stands at the end you write it
at. A pin that does not look along the line reaches it by a short wire at a right angle. Pins of
the net you leave out are joined by the router, or by name where there is no way.

A row of gates that look along one line cannot all end it. Give the wire a line of its own beside
the row, one upright tap for each gate, and an order for the taps:

    wire pb level : pb.a[1..3]
    wire pb.a1 upright : mp1.g pb
    wire pb.a2 upright : mp2.g pb
    wire pb.a3 upright : mp3.g pb
    left pb.a1 mp1 pb.a2 mp2 pb.a3 mp3

A pin on the line itself, with no short wire between: `column r1.b vss` next to
`wire vss upright : r[1..4].b`.

Three or more like things in a `row` or `column` stand at one pitch, the smallest that fits. All
other distances follow from what has to fit between.

### What comes back

| it begins with | it means |
|---|---|
| `shown` | the line is in the drawing: every line is judged on the finished drawing, notes too |
| `refused`, `partly` | it is not, or not all of it; below it, why: the line of yours it goes against, the names there are, or what is missing |
| `bent` | a pin reaches its line by a detour |
| `named` | the net is in pieces, so its name was written on this one |
| `crowded` | two things, devices, lines of wire or a note (by its own line), found no room; say an order for them, or for what stands around the note |
| `note` | among others `as without hints:` a text in the way that the plain drawing has too |
| `no more` | a statement that a hint overrules |
| `left to right`, `top to bottom` | the page: what stands in one line is between two bars, in the order it stands there, lines of wire last |
| `page` | its proportions. Much higher than wide: something holds things apart that could stand side by side |
| `crossings` | which lines cross |
| `no hint asked for this` | all the rest of the drawing, as the lines that would say it. Copy one, change it, give it back |
| `ILLEGAL` | the drawing is not the circuit, or two things lie on each other. The exit status is 1 |

### From nothing to the drawing you have in mind

1. Which way do the devices look? `face`.
2. What stands in line, what beside what? `row`, `column`, `left`, `above`. Give ports a column
   of their own: `column @in @clk @vss`.
3. Which nets are wires, and how do they run? One `wire` line for each straight piece. Which are
   only names at their pins? `name`, `sign`, `port`.
4. Then `name` on a wire, `note`, `hide`.

After each step read the two page lines and `no hint asked for this`: what is still not as you
want it stands there in words you can give back. When you take a line out, look for others that
name what it made: `wire x.2 ...` gone, a line that joins `x.2` is `refused` or `partly`. A `name`
line gone, the net is wired again as without hints, its port with it.

Two answers that need a second look:

- `a wire of net rst runs through the sign vdd`: name the pin whose sign is in the way, `name vdd :
  x1.en`, in place of a `sign` line of yours that names it. It carries the net's name then, no sign.
- `a wire of net n3 enters MN1`, and MN1 has a pin on n3: the pin looks away from the line it is to
  join. The answer says which `face` line turns it.

### An example

A five-transistor amplifier (`tests/decks/amplifier.sp`: pair `m1 m2`, load `m3 m4`, tail `m5`,
bias `m8 iref`) with these hints:

    match m1/m2 m3/m4 m5
    face m3 m8 : g right
    face m5 : g left
    left m8 m1
    column iref m8
    wire vinn level : m2.g @vinn
    wire vout level : vout.2 @vout
    wire vout.2 upright : m4.d m2.d
    column @vout @vinn
    note : Five-transistor amplifier
    note over iref m8 : bias

prints this:

    7 devices, 11 lines
    shown     face m3 m8 : g right
    shown     face m5 : g left
    shown     left m8 m1
    shown     column iref m8
    shown     wire vinn level : m2.g @vinn
    shown     wire vout level : vout.2 @vout
    shown     wire vout.2 upright : m4.d m2.d
    shown     column @vout @vinn
    shown     note : Five-transistor amplifier
    shown     note over iref m8 : bias
    shown     match m1/m2 m3/m4 m5
    left to right:  @vinp | iref m8 vb.2 | vb.4 | m3 m1 n1.2 | n1.4 | m5 | m4 m2 vout.2 | @vout @vinn | @vdd
    top to bottom:  @vdd vdd | iref m3 m4 n1 | n1.3 | @vout vout | @vinp m1 m2 @vinn vinn vinp | tail | vb.3 | m8 m5 vb
    page:  1.2 times as wide as high
    crossings: vinp x vb.2
    no hint asked for this; give a line back changed to change it:
      face m1 : d up, g left
      face iref : 1 up
      sign : m5.s m8.s
      wire n1 level : m3.g n1.4 m4.g
      wire tail level : m1.s m5.d m2.s
      wire vb level : m8.g vb.4 m5.g
      wire vb.2 upright : iref.2 vb.3 m8.d
      wire vb.3 level : vb.2 vb.4
      wire vb.4 upright : vb.3 vb
      wire vdd level : iref.1 m3.s m4.s @vdd
      sign vdd : @vdd
      row iref m3
      left @vinp iref
      left vb.4 m1
      left n1.4 m5
      left @vinn @vdd
      above n1.3 @vout
      above tail vb.3

![the drawing](gallery/amplifier.svg)

Two lines of it show what is left to decide: `vinp` crosses the bias branch (`left iref @vinp`
moves its port), and the wiring of `n1` and `vb` is still the tool's own.

## Shorthands

Each stands for core hints and for nothing else; `--expand` prints them. A line you write
yourself beats what a shorthand says.

| shorthand | what it says |
|---|---|
| `string r[14..0]` | parts in series: one tight column, the first on top, each joint a wire with its name. A joint that goes elsewhere gets a level line `n.tap` |
| `tree x : t[15..0]` | switches that join these nets, two by two, on the way to `x`, a column for each step |
| `grid a b / c d` | rows and columns, a slash between rows |
| `match a/b c/d e` | b is the image of a about an upright axis, d of c; e stands on the axis. They stand at equal distances, and whatever your lines say of one side holds, turned over, for the other |
| `mirror a/b c/d e` | the same about a level axis, the first of each above |
| `match s1 s2 s3` (stages) | what your lines say inside s1 holds inside s2 and s3. A line of wire `x.a` of a net they share is `x.s2` in s2 when s1 has one such line, else `x.a_s2` |

`match m1 m2` without a slash is the statement of section 3.

## Every choice, the line for it, and what you get without one

| choice | line | without one |
|---|---|---|
| how a device is turned | `face` | as the plain drawing turns it (section "The baseline") |
| what stands in one line | `row`, `column` | what the plain drawing lines up, unless a hint needs it elsewhere |
| what stands before what | `left`, `above` | the plain drawing's order, unless a hint needs another |
| distances | `tight`, `loose` | what has to fit between, then the room is shared out |
| two sides alike | `match a/b`, `mirror a/b` | nothing is made alike |
| repeated parts alike | `match s1 s2`, `string`, `tree`, `grid` | nothing |
| a net as wire, and its lines | `wire` | the plain drawing's lines; where they no longer fit, the router's |
| a net as names | `name` | pins the router cannot reach |
| a rail as symbols, or as a line | `sign`, or `wire vdd level : ...` | a symbol for ground, a line for a supply of up to four pins |
| where a port stands | its place in a `wire` line; `port : m1.g`; `column @a @b` | as in the plain drawing |
| which side a name is on | `face @a : left`; `face m1.g : left` right at the pin | at the end of a short wire the way the pin looks. A calling tool that would turn a name on end gets it level, beside the wire's end; a port turns with its wire |
| the name on a wire | `name net : net.2` | none, unless the net is in pieces |
| an X at a cross-coupled pair | `cross` | where the plain drawing has one, as long as it fits |
| equal devices as one | `parallel` | each its own symbol |
| nets as a bus | `bus` | single wires |
| body pins, values, boxes | `hide` | as given |
| words | `note` | none |
| a text block of the calling program | its name in `row`, `column`, `left`, `above` | under the drawing, at the left |

There is one thing a symbol forces and no hint changes: a symbol the calling program gives with a
pin for a bus (`t[0..15]`) gets that bus as one wire or one name at the pin.

`note` and `hide` say nothing about places: with only those, every point stays where it is without
hints. A note then goes to the nearest clear place; where there is none beside its things, its line is
`partly`, and any hint about places opens one. The texts a calling tool gives stand under the page.

Any hint about places sets all distances anew; the order, the turns and the wiring of what it does
not name stay.

What a hint does not do: it does not move a device you do not name past another, unless the two
are wired in one straight line with something you do name, there is no room otherwise, or the page
would get much longer for nothing. `--since` lists what did move, and which nets run elsewhere; it
does not tell of a wire that only shifted and passed no device.

Known limits: a drawing with hints takes about 0.3 s for ten devices, seconds for fifty, and a
minute at worst. In about 1 of 100 drawings a text ends up over another, or under a wire; the
answer says so (`ILLEGAL text`), and an order for the two things helps.

# Statements: drawing by intent

The tool turns what the circuit **is** into a drawing. With no statement you get a plain, legal
drawing (the baseline, below). Each statement adds what the netlist cannot say. Write the fewest
that describe the circuit: the 48 circuits of the blind trial took 1 to 13 lines, 6 on average.

Names are the deck's own (devices `M1`, `R2`, `X1`; nets `vout`, `net3`), case-insensitive. The
order of names inside a `match` or a `stage` means nothing: only `flow` states an order. A hint
beats a statement where they disagree.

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

A program that knows more than the deck (SPRack, with a PDK's device table; Schemify, with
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
