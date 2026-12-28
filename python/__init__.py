"""cktimg: draw a SPICE netlist from four statements of intent.

    from cktimg import draw, render_svg, read_back
    r = draw(deck_text, statements_text)
    svg = render_svg(r.schema, r.circuit)
    print(read_back(r))
"""
from .draw import draw, place, Result
from .render import render_svg
from .report import read_back
from .suggest import describe

__all__ = ["draw", "place", "describe", "Result", "render_svg", "read_back"]
