"""Issue 2 supplement: where the ZeroDivisionError comes from; new 8: 0-d tensor return type."""
import traceback

import torch

from _helper import show_origin
from sionna.sys.utils import clamp, moving_average

show_origin()
try:
    moving_average([1, 2, 3], 0)
except ZeroDivisionError:
    tb = traceback.extract_tb(__import__("sys").exc_info()[2])[-1]
    print(f"ZeroDivisionError at {tb.filename}:{tb.lineno}: {tb.line}")

t = torch.tensor(5.0, requires_grad=True)
r = clamp(t, 0.0, 1.0)
print("clamp(tensor(5., requires_grad=True), 0., 1.) ->", repr(r), type(r).__name__)
t2 = torch.tensor(0.5, requires_grad=True)
r2 = clamp(t2, 0.0, 1.0)
print("clamp(tensor(0.5, requires_grad=True), 0., 1.) ->", repr(r2), type(r2).__name__)
