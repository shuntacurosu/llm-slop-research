"""Finding 10 (association validation by max(shape)/total sum) and
Finding 11 (uplink serving pathloss returned in receiver(BS)-major order)."""
import torch
import sionna.sys.utils as su
from sionna.sys.utils import get_pathloss
from sionna.sys import open_loop_uplink_power_control

print("sys.utils from:", su.__file__)
torch.set_printoptions(precision=2, sci_mode=False)


def h_with_pathloss(pl_db):  # pl_db: [num_rx, num_tx] -> deterministic h with |h|^2 = 10^(-pl/10)
    num_rx, num_tx = pl_db.shape
    amp = (10 ** (-pl_db / 20)).to(torch.complex64)
    return amp.reshape(num_rx, 1, num_tx, 1, 1, 1).expand(num_rx, 1, num_tx, 1, 2, 4).clone()


# ---------------- Finding 10 ----------------
print("== Finding 10")
# downlink: rx = UT, tx = BS
pl = torch.tensor([[60., 61., 62.], [70., 71., 72.]])  # 2 UT x 3 BS
try:
    get_pathloss(h_with_pathloss(pl), rx_tx_association=torch.tensor([[1, 0, 0], [0, 1, 0]]))
    print("DL 2UT x 3BS valid association: OK")
except Exception as ex:  # noqa
    print("DL 2UT x 3BS valid association [[1,0,0],[0,1,0]] ->", type(ex).__name__, ex)
pl = torch.tensor([[60., 61.], [70., 71.], [80., 81.]])  # 3 UT x 2 BS
assoc = torch.tensor([[1, 1], [0, 0], [1, 0]])
_, srv = get_pathloss(h_with_pathloss(pl), rx_tx_association=assoc)
print("DL 3UT x 2BS INVALID association [[1,1],[0,0],[1,0]] accepted; serving PL dB per output index:",
      (10 * torch.log10(srv[:, 0])).round().tolist(), "(UT1 has no link; index 1 holds PL(UT0,BS1)=61)")
# control: row-sum check would reject it / accept the 2x3 case
def rowcol_ok(a):
    return bool((a.sum(1) == 1).all() or (a.sum(0) == 1).all())
print("control (row-sum==1 or col-sum==1 rule): 2x3 valid ->", rowcol_ok(torch.tensor([[1, 0, 0], [0, 1, 0]])),
      "; 3x2 invalid ->", rowcol_ok(assoc))
# workaround for the valid 2x3 case: transpose? / add dummy?  (check how hard)
try:
    _, srv = get_pathloss(h_with_pathloss(torch.tensor([[60., 61., 62.], [70., 71., 72.]])),
                          rx_tx_association=torch.tensor([[1, 0, 0], [0, 1, 0]]).T.contiguous().T)
except Exception as ex:  # noqa
    print("  (still rejected after layout change:", type(ex).__name__, ")")
pl_all, _ = get_pathloss(h_with_pathloss(torch.tensor([[60., 61., 62.], [70., 71., 72.]])))
a = torch.tensor([[1, 0, 0], [0, 1, 0]]).bool()
print("  workaround: pathloss_all[..., mask, :] ->", (10 * torch.log10(pl_all[a][:, 0])).round().tolist())

# ---------------- Finding 11 ----------------
print("== Finding 11")
# uplink: rx = BS (2), tx = UT (4). UT u has pathloss 60+10u dB to its serving BS.
assoc_ul = torch.tensor([[1, 0, 1, 0], [0, 1, 0, 1]])
pl = torch.full((2, 4), 150.0)
for u in range(4):
    b = int(assoc_ul[:, u].argmax())
    pl[b, u] = 60.0 + 10 * u
_, srv = get_pathloss(h_with_pathloss(pl), rx_tx_association=assoc_ul)
srv_db = (10 * torch.log10(srv[:, 0]))
print("UL serving PL (dB) by output index:", srv_db.round().tolist(), " expected per UT 0..3: [60, 70, 80, 90]")
p = open_loop_uplink_power_control(srv[:, 0], num_allocated_subcarriers=torch.full((4,), 12), alpha=1.0, p0_dbm=-100.0,
                                   ut_max_power_dbm=60.0)
print("open_loop_uplink_power_control on that output (dBm, per output index):", (10 * torch.log10(p) + 30).round().tolist())
p_ref = open_loop_uplink_power_control(torch.tensor([1e6, 1e7, 1e8, 1e9]), num_allocated_subcarriers=torch.full((4,), 12),
                                       alpha=1.0, p0_dbm=-100.0, ut_max_power_dbm=60.0)
print("reference (UT order) (dBm):", (10 * torch.log10(p_ref) + 30).round().tolist())
# control: per-column extraction (UT order)
col = assoc_ul.argmax(0)
pl_all, _ = get_pathloss(h_with_pathloss(pl))
ctrl = pl_all[col, torch.arange(4), 0]
print("control (column-wise, UT order):", (10 * torch.log10(ctrl)).round().tolist())
# contiguous (tutorial-style) uplink association -> orders coincide
assoc_c = torch.tensor([[1, 1, 0, 0], [0, 0, 1, 1]])
pl = torch.full((2, 4), 150.0)
for u in range(4):
    pl[int(assoc_c[:, u].argmax()), u] = 60.0 + 10 * u
_, srv = get_pathloss(h_with_pathloss(pl), rx_tx_association=assoc_c)
print("contiguous UL association [[1,1,0,0],[0,0,1,1]] ->", (10 * torch.log10(srv[:, 0])).round().tolist())
