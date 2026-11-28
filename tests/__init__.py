"""The tests import `cktimg` from ../python, as an installed package would be (tools/_src.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import _src  # noqa: E402,F401
