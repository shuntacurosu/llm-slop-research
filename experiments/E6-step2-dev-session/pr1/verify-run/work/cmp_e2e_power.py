"""Finding 5 (user-visible): E2E tutorial, downlink, 10 UT/sector, 20 slots,
56 dBm, single precision (tutorial defaults except num_slots).
e2e_dl10_new.npz       : work-tree code
e2e_dl10_new_oldpc.npz : work-tree code, but downlink_fair_power_control from HEAD~1
(isolates the power-control change)."""
import numpy as np
a = np.load("e2e_dl10_new.npz"); b = np.load("e2e_dl10_new_oldpc.npz")
for k in a.files:
    x, y = a[k].astype(float), b[k].astype(float)
    m = np.isfinite(x) & np.isfinite(y)
    d = np.abs(x[m] - y[m])
    print(f"{k:>28s}: identical={np.array_equal(x, y, equal_nan=True)} max abs diff={d.max() if d.size else 0:.3e}")
P = 10 ** 2.6
for f in ("e2e_dl10_new.npz", "e2e_dl10_new_oldpc.npz"):
    t = np.load(f)["hist_tx_power"]; v = t[np.isfinite(t)]
    print(f"{f}: scheduled entries {v.size}, tx min {v.min():.5f} max {v.max():.5f} W, "
          f"max |tx/P-1| {np.max(np.abs(v/P-1)):.2e}, median {np.median(np.abs(v/P-1)):.2e}")
