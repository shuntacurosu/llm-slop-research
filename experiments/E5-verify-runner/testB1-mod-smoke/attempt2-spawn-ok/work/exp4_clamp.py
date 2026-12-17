"""Issue 4 (+ new 8, 9): clamp behaviour with lo > hi, tensors, NaN."""
import math

import numpy as np
import torch

from _helper import patched, show_origin
from sionna.sys.utils import clamp

show_origin()

checked = patched(
    clamp,
    "    tmp = 0\n",
    "    if lo > hi:\n        raise ValueError('lo > hi')\n",
)


def run(fn, *a):
    try:
        return f"returns {fn(*a)!r}"
    except Exception as e:  # noqa: BLE001
        return f"raises {type(e).__name__}: {e}"


print("--- Issue 4: lo > hi ---")
print("clamp(5, 10, 0)   current:", run(clamp, 5, 10, 0), "| checked:", run(checked, 5, 10, 0))
vals = [v / 4 for v in range(-400, 401)]
res = {clamp(v, 10, 0) for v in vals}
print(f"sweep v in [-100,100] step .25 ({len(vals)} values), lo=10, hi=0 -> distinct results: {res}")
res2 = {clamp(v, 3.5, -2.0) for v in vals}
print(f"same sweep, lo=3.5, hi=-2.0 -> distinct results: {res2}")
print("reference libs with min>max (no error either):")
print("  np.clip(5, 10, 0) =", np.clip(5, 10, 0))
print("  torch.clamp(tensor(5.), min=10, max=0) =", torch.clamp(torch.tensor(5.0), min=10, max=0).item())
print("normal case clamp(5, 0, 10) =", clamp(5, 0, 10), " clamp(-3,0,10) =", clamp(-3, 0, 10),
      " clamp(42,0,10) =", clamp(42, 0, 10))

print("\n--- new 8: tensor inputs ---")
print("clamp(tensor(5.), 0., 1.)      :", run(clamp, torch.tensor(5.0), 0.0, 1.0))
print("clamp(tensor([.5, 2., -1]), 0, 1):", run(clamp, torch.tensor([0.5, 2.0, -1.0]), 0.0, 1.0))
print("torch.clamp same input           :", torch.clamp(torch.tensor([0.5, 2.0, -1.0]), 0.0, 1.0).tolist())

print("\n--- new 9: NaN ---")
nan = float("nan")
print("clamp(nan, 0, 1)   :", run(clamp, nan, 0.0, 1.0))
print("clamp(nan, -5, 5)  :", run(clamp, nan, -5.0, 5.0))
print("min(nan, 1) =", min(nan, 1.0), " max(0, nan) =", max(0.0, nan))
print("torch.clamp(tensor(nan), 0, 1) =", torch.clamp(torch.tensor(nan), 0.0, 1.0).item())
print("np.clip(nan, 0, 1) =", np.clip(nan, 0, 1))
print("math.isnan(clamp(nan,0,1)) =", math.isnan(clamp(nan, 0.0, 1.0)))
