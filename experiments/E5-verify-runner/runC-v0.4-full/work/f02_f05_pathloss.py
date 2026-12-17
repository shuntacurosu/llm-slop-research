"""Finding 2 (uplink serving pathloss ordering) and 5 (num_bs > num_ut rejected)."""
import torch, numpy as np
from common import header
from sionna.sys import get_pathloss, open_loop_uplink_power_control
header(get_pathloss, open_loop_uplink_power_control)
torch.manual_seed(0)

# ---------- Finding 2 ----------
# Uplink: rx = BS (2), tx = UT (4)
assoc = torch.tensor([[0, 1, 1, 0], [1, 0, 0, 1]], dtype=torch.int32)
num_bs, num_ut = assoc.shape
# Build h so that pathloss of link (bs, ut) = 10**( (10*bs+ut+1) / 10 ) -> distinct, easy to read
pl_true = torch.zeros(num_bs, num_ut)
for b in range(num_bs):
    for u in range(num_ut):
        pl_true[b, u] = 10 ** ((60 + 10 * b + u) / 10)  # dB: 60+10b+u
h = (1.0 / pl_true).sqrt().reshape(1, num_bs, 1, num_ut, 1, 1, 1).expand(1, num_bs, 1, num_ut, 1, 1, 4).to(torch.complex64).contiguous()
pl_all, pl_serv = get_pathloss(h, rx_tx_association=assoc)
pl_serv_db = 10 * torch.log10(pl_serv[0, :, 0]).cpu()
serving_bs = assoc.argmax(dim=0)  # serving BS of each UT
expected_db = torch.tensor([60 + 10 * serving_bs[u].item() + u for u in range(num_ut)], dtype=torch.float32)
print("[F2] serving BS per UT:", serving_bs.tolist())
print("[F2] returned serving pathloss [dB] by row:", [round(x, 2) for x in pl_serv_db.tolist()])
print("[F2] expected per-UT serving pathloss [dB]:", expected_db.tolist())
print("[F2] allclose(row u == UT u)?", torch.allclose(pl_serv_db, expected_db, atol=1e-3))
# decode which UT each row corresponds to: dB = 60+10b+u
rows = [(int(round(x)) - 60) for x in pl_serv_db.tolist()]
print("[F2] row -> (bs, ut):", [(r // 10, r % 10) for r in rows])

# Downstream: open-loop UL power control (public API) with per-UT pathloss
num_alloc = torch.full((num_ut,), 12, dtype=torch.int32)
p_code = open_loop_uplink_power_control(pl_serv[0, :, 0], num_alloc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0)
pl_correct = pl_all[0, serving_bs, torch.arange(num_ut), 0]
p_ref = open_loop_uplink_power_control(pl_correct, num_alloc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0)
w2dbm = lambda p: (10 * torch.log10(p.cpu() * 1e3)).tolist()
print("[F2] UL power per UT [dBm] using get_pathloss output   :", [round(x, 2) for x in w2dbm(p_code)])
print("[F2] UL power per UT [dBm] using correct per-UT pathloss:", [round(x, 2) for x in w2dbm(p_ref)])

# Control: sorted association (UTs ordered by serving BS) -> order matches
assoc_sorted = torch.tensor([[1, 1, 0, 0], [0, 0, 1, 1]], dtype=torch.int32)
_, pl_serv_s = get_pathloss(h, rx_tx_association=assoc_sorted)
exp_s = pl_all[0, assoc_sorted.argmax(0), torch.arange(num_ut), 0]
print("[F2-control] sorted assoc: row u == UT u ?", torch.allclose(pl_serv_s[0, :, 0], exp_s))
# Control 2: transposed (UT-major) gather fixes it
_, pl_serv_t = get_pathloss(h.permute(0, 3, 4, 1, 2, 5, 6), rx_tx_association=assoc.T)
print("[F2-control] transposed (downlink-like) call: row u == UT u ?", torch.allclose(pl_serv_t[0, :, 0], pl_correct))

# ---------- Finding 5 ----------
# Downlink 2 UT (rx) x 3 BS (tx)
h5 = torch.randn(1, 2, 1, 3, 1, 1, 4, dtype=torch.complex64)
assoc5 = torch.tensor([[1, 0, 0], [0, 0, 1]], dtype=torch.int32)
try:
    out = get_pathloss(h5, rx_tx_association=assoc5)
    print("[F5] DL 2UTx3BS: OK", out[1].shape)
except Exception as e:
    print("[F5] DL 2UTx3BS raised:", type(e).__name__, e)
# Uplink 3 BS (rx) x 2 UT (tx)
h5u = torch.randn(1, 3, 1, 2, 1, 1, 4, dtype=torch.complex64)
assoc5u = torch.tensor([[1, 0], [0, 0], [0, 1]], dtype=torch.int32)
try:
    out = get_pathloss(h5u, rx_tx_association=assoc5u)
    print("[F5] UL 3BSx2UT: OK", out[1].shape)
except Exception as e:
    print("[F5] UL 3BSx2UT raised:", type(e).__name__, e)
# control: num_ut >= num_bs works
h5c = torch.randn(1, 3, 1, 2, 1, 1, 4, dtype=torch.complex64)
assoc5c = torch.tensor([[1, 0], [0, 1], [1, 0]], dtype=torch.int32)
out = get_pathloss(h5c, rx_tx_association=assoc5c)
print("[F5-control] DL 3UTx2BS: OK shape", tuple(out[1].shape))
# Control: monkeypatched num_ut definition (count of ones) removes the error
import sionna.sys.utils as su
src = open(su.__file__, encoding="utf-8").read()
patched = src.replace("num_ut = max(rx_tx_association.shape)", "num_ut = int(rx_tx_association.sum().item())")
assert patched != src
ns = {}
exec(compile(patched, su.__file__ + "<patched>", "exec"), ns)
out = ns["get_pathloss"](h5, rx_tx_association=assoc5)
print("[F5-control] patched num_ut=sum: DL 2UTx3BS ->", tuple(out[1].shape), "matches mask:",
      torch.allclose(out[1], out[0][..., assoc5.to(torch.bool).to(out[0].device), :]))
# Workaround via public output: boolean mask on pathloss_all_pairs
pl_all5, _ = get_pathloss(h5)
print("[F5] workaround pl_all[..., mask, :] shape:", tuple(pl_all5[..., assoc5.bool().to(pl_all5.device), :].shape))
