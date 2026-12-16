"""Findings 2 and 5: get_pathloss serving-link ordering / num_ut inference."""
import torch
import sionna.sys.utils as su
from sionna.phy import config
from sionna.sys import get_pathloss, open_loop_uplink_power_control

config.device = "cpu"
print("utils module:", su.__file__)
torch.manual_seed(0)

# ---------------- Finding 2 ----------------
# Uplink: receivers = BSs (2), transmitters = UTs (4)
assoc = torch.tensor([[0, 1, 1, 0], [1, 0, 0, 1]], dtype=torch.int32)
num_bs, num_ut, nsym = 2, 4, 1
h = torch.randn(1, num_bs, 1, num_ut, 1, nsym, 4, dtype=torch.complex64)
# make per-link power distinct and known
scale = torch.tensor([[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0]])  # [bs, ut]
h = torch.ones_like(h) * scale.sqrt().reshape(1, num_bs, 1, num_ut, 1, 1, 1)
pl_all, pl_serv = get_pathloss(h, rx_tx_association=assoc)
serving_bs = assoc.argmax(dim=0)  # per UT
expected = torch.stack([pl_all[0, serving_bs[u], u, 0] for u in range(num_ut)])
print("pl_all [bs,ut]:\n", pl_all[0, :, :, 0])
print("serving BS per UT:", serving_bs.tolist())
print("expected per-UT serving PL:", expected.tolist())
print("get_pathloss serving PL     :", pl_serv[0, :, 0].tolist())
print("allclose(expected) =", torch.allclose(pl_serv[0, :, 0], expected))
# Which UT does each output row belong to?
rows = []
for r in range(num_ut):
    m = (pl_all[0, :, :, 0] == pl_serv[0, r, 0]).nonzero().tolist()
    rows.append(m)
print("output row -> (bs,ut) link:", rows)

# Downstream (public API): uplink open-loop power control per UT
num_sc = torch.tensor([[12, 12, 12, 12]])
p_out = open_loop_uplink_power_control(pl_serv[..., 0], num_sc, alpha=1.0, p0_dbm=-90.0,
                                       ut_max_power_dbm=60.0)
p_exp = open_loop_uplink_power_control(expected[None], num_sc, alpha=1.0, p0_dbm=-90.0,
                                       ut_max_power_dbm=60.0)
print("UL tx power from get_pathloss  :", p_out.tolist())
print("UL tx power from per-UT PL     :", p_exp.tolist())

# Control: sorted association (tutorial style) -> rows coincide with UT order
assoc_sorted = torch.tensor([[1, 1, 0, 0], [0, 0, 1, 1]], dtype=torch.int32)
_, pl_s = get_pathloss(h, rx_tx_association=assoc_sorted)
exp_s = torch.stack([pl_all[0, assoc_sorted.argmax(0)[u], u, 0] for u in range(num_ut)])
print("control sorted association allclose =", torch.allclose(pl_s[0, :, 0], exp_s))
# Control 2: transposed (transmitter-major) gather as proposed
pl_T = pl_all.transpose(-3, -2)
_, pl_fix = get_pathloss.__wrapped__(h) if hasattr(get_pathloss, "__wrapped__") else (None, None)
mask_T = assoc.T.to(torch.bool)
pl_fix = pl_T[..., mask_T, :]
print("control transmitter-major gather allclose =", torch.allclose(pl_fix[0, :, 0], expected))

# Downlink: users are receivers -> order is UT order
assoc_dl = assoc.T.contiguous()  # [ut, bs]
h_dl = torch.ones(1, num_ut, 1, num_bs, 1, nsym, 4, dtype=torch.complex64) * scale.T.sqrt().reshape(1, num_ut, 1, num_bs, 1, 1, 1)
pl_all_dl, pl_serv_dl = get_pathloss(h_dl, rx_tx_association=assoc_dl)
exp_dl = torch.stack([pl_all_dl[0, u, assoc_dl[u].argmax(), 0] for u in range(num_ut)])
print("downlink same association allclose =", torch.allclose(pl_serv_dl[0, :, 0], exp_dl))

# ---------------- Finding 5 ----------------
print("\n--- Finding 5 ---")
assoc5 = torch.tensor([[1, 0, 0], [0, 0, 1]], dtype=torch.int32)  # DL, 2 UT x 3 BS
h5 = torch.randn(1, 2, 1, 3, 1, 1, 4, dtype=torch.complex64)
try:
    out = get_pathloss(h5, rx_tx_association=assoc5)
    print("no error:", out[1])
except Exception as e:
    print("raised:", type(e).__name__, e)
# uplink with more BSs than UTs: 3 BS rx, 2 UT tx
assoc5u = assoc5.T.contiguous()
h5u = torch.randn(1, 3, 1, 2, 1, 1, 4, dtype=torch.complex64)
try:
    out = get_pathloss(h5u, rx_tx_association=assoc5u)
    print("no error:", out[1])
except Exception as e:
    print("uplink raised:", type(e).__name__, e)
# Control: patch num_ut inference -> works
orig_max = su.max if hasattr(su, "max") else None
import builtins
su_src_max = builtins.max


def patched_max(shape):
    return 2  # true number of users in this example

su.max = patched_max
try:
    _, s = get_pathloss(h5, rx_tx_association=assoc5)
    print("control (num_ut=2 patched): OK, shape", tuple(s.shape))
finally:
    del su.max
# Same 2x3 association but with fewer users counted in the square case: accepted?
assoc_ok = torch.tensor([[1, 0], [0, 1], [1, 0]], dtype=torch.int32)  # DL 3 UT x 2 BS
_, s = get_pathloss(torch.randn(1, 3, 1, 2, 1, 1, 4, dtype=torch.complex64), rx_tx_association=assoc_ok)
print("DL 3 UT x 2 BS accepted, shape", tuple(s.shape))
