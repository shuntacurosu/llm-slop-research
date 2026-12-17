"""Issue 1: moving_average returns one element too few."""
import numpy as np

from _helper import patched, show_origin
from sionna.sys.utils import moving_average  # public module-level import, like tutorials do

show_origin()
print("[origin] moving_average.__module__ =", moving_average.__module__)

fixed = patched(moving_average, "range(len(x) - window)", "range(len(x) - window + 1)")


def reference(x, w):
    # 'valid' moving average: len(x) - w + 1 outputs
    return list(np.convolve(np.asarray(x, dtype=float), np.ones(w) / w, mode="valid"))


cases = [
    ([1, 2, 3], 3),          # reported example 1
    ([1, 2, 3, 4], 2),       # reported example 2
    ([1, 2, 3, 4, 5], 1),    # window=1 (identity)
    (list(range(10)), 3),
    ([0.5, 1.5, 2.5, 3.5, 4.5, 5.5], 6),  # window == len(x)
]
print()
print(f"{'x':<26}{'w':>3}  {'docstring len':>13}  {'current':<34} {'patched(+1)':<38} ref")
n_bad = 0
for x, w in cases:
    cur = moving_average(x, w)
    fix = fixed(x, w)
    ref = reference(x, w)
    doc_len = len(x) - w + 1
    ok_cur = len(cur) == doc_len and np.allclose(cur, ref)
    ok_fix = len(fix) == doc_len and np.allclose(fix, ref)
    n_bad += not ok_cur
    last_window = sum(x[-w:]) / w
    print(f"{str(x):<26}{w:>3}  {doc_len:>13}  {str(cur):<34} {str(fix):<38} {[float(v) for v in ref]}")
    print(f"{'':<29}  current matches docstring/ref: {ok_cur};  patched matches: {ok_fix};"
          f"  last full window avg {last_window} in current output: {last_window in cur}")

print(f"\ncurrent wrong in {n_bad}/{len(cases)} cases (always exactly 1 element short)")
