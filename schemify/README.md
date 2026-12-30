# Circuit drawing

Turns a SPICE netlist into a schematic you can read and edit: differential pairs mirrored, current
mirrors in a row, the signal from left to right, supplies at the top. Every drawing is read back and
compared with the netlist, so it is that circuit or it is refused.

| Use it for | Where |
|---|---|
| A netlist you have, as schematics in the project | ask the agent to import the file |
| A circuit you describe | ask the agent: it writes the netlist, this draws it, you accept it or not |
| A cell whose circuit is right and whose drawing is not | ask the agent to redraw it |

Comments in the netlist steer it when you want something else: `*@ match m1 m2` draws two devices as a
pair, `*@ flow in -> out` says which way the signal goes. At most 200 devices a cell.

It needs nothing else. The library is [cktImg](https://github.com/Scouren/cktImg), which also draws from
the command line.
