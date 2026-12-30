Netlist to schematic: write circuits as SPICE, never as coordinates; the person reads the picture.
netlist.import <deck.sp> stages one .shcomp (schematic and symbol) per .subckt and a .shbench for
the top level (name the file apart from its subckt). It never overwrites an existing file. M cards
with literal w= and l= become core:nmos4/pmos4; at most 200 cards a deck.
Give every .subckt layout hints, SPICE comments inside it: the four port sides
(*@ left inp inn vb, *@ right out, *@ top vdd, *@ bottom vss) and one
*@ group pair|mirror|stack|cross <devs> line per pair and mirror. Never write geometry lines
(cell, at, route). Every hint verb: commands.describe cktimg.draw.
Try hints with netlist.draw before staging: it reports what became of each line.
Then stage tech:nmos/pmos for core:nmos4/pmos4 (same drawing), drop model, size from docs vars,
and tell the person to look: doc.image <cell> saves a PNG for them; you see none.
