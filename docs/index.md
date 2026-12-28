# cktImg documentation

cktImg draws a SPICE netlist as a schematic from what you say the circuit is. The project
overview is the [README](https://github.com/Scouren/cktImg#readme).

- [The manual (CONTROLS.md)](CONTROLS.md): one page to work from, every hint and statement, the
  baseline with none, the defaults, and how to read what comes back.
- [Architecture](ARCHITECTURE.md): the pipeline, which module owns which table, and what
  likely changes touch.
- [Testing](TESTING.md): each bug class and the oracle that catches it; the commit and
  nightly tiers.
- [Agent instructions](AGENTS.md): the rules for changing the code.

## Gallery

| | | |
|---|---|---|
| ![](gallery/miller.svg) | ![](gallery/strongarm.svg) | ![](gallery/gilbert.svg) |
| two-stage Miller op-amp | StrongARM latch | Gilbert cell |
| ![](gallery/lcvco.svg) | ![](gallery/telescopic.svg) | ![](gallery/ldo.svg) |
| LC oscillator | telescopic cascode | LDO |
