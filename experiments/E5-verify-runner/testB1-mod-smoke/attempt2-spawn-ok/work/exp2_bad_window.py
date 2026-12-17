"""Issue 2: moving_average with window <= 0 (and window > len(x))."""
import torch

from _helper import patched, show_origin
from sionna.sys.utils import moving_average

show_origin()

guarded = patched(
    moving_average,
    "    out = []\n",
    "    if window < 1:\n        raise ValueError('window must be >= 1')\n    out = []\n",
)


def run(fn, x, w):
    try:
        return f"returns {fn(x, w)!r}"
    except Exception as e:  # noqa: BLE001
        return f"raises {type(e).__name__}: {e}"


cases = [
    ([1, 2, 3], 0),
    ([1, 2, 3], -1),
    ([1, 2, 3], -2),
    ([1, 2, 3, 4, 5], -1),
    (torch.tensor([1.0, 2.0, 3.0]), 0),
    ([1, 2, 3], 4),   # window > len(x)
    ([1, 2, 3], 10),
]
for x, w in cases:
    print(f"x={x!r:<32} window={w:>3}")
    print(f"    current : {run(moving_average, x, w)}")
    print(f"    guarded : {run(guarded, x, w)}")

# What the negative-window output actually is, slice by slice
x, w = [1, 2, 3], -1
print("\nslices for x=[1,2,3], window=-1 (range(len(x)-window) = range(4)):")
for i in range(len(x) - w):
    print(f"    i={i}: x[{i}:{i + w}] = {x[i:i + w]!r} -> sum/window = {sum(x[i:i + w]) / w!r}")
