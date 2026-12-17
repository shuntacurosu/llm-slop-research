"""C1: verify findings #2 and #11 (sionna.sys.utils.get_pathloss).

Run (CPU):
  CUDA_VISIBLE_DEVICES= PYTHONPATH=<worktree>/src python slop-exp/C1/c1_pathloss.py
"""
import numpy as np
import torch

import sionna
import sionna.sys
import sionna.sys.utils as su
from sionna.sys import get_pathloss, open_loop_uplink_power_control
from sionna.phy.utils import lin_to_db, watt_to_dbm

print("sionna from:", sionna.__file__)
print("get_pathloss from:", get_pathloss.__code__.co_filename,
      "line", get_pathloss.__code__.co_firstlineno)
torch.manual_seed(0)
np.random.seed(0)

DT = torch.float64
CDT = torch.complex128


def make_h(pl_db):
    """pl_db: [num_rx, num_tx] pathloss in dB -> h_freq with |h|^2 = 1/PL.
    Layout: [num_rx, num_rx_ant=1, num_tx, num_tx_ant=1, sym=1, sc=1]."""
    pl_db = torch.as_tensor(pl_db, dtype=DT)
    amp = torch.sqrt(10 ** (-pl_db / 10))
    return amp[:, None, :, None, None, None].to(CDT)


def ut_order_expected(pl_db, assoc, users_on):
    """Pathloss of each user to its serving BS, ordered by UT index."""
    pl_db = np.asarray(pl_db, float)
    assoc = np.asarray(assoc)
    if users_on == "tx":  # uplink: rx=BS, tx=UT
        bs = assoc.argmax(axis=0)
        return np.array([pl_db[bs[u], u] for u in range(assoc.shape[1])])
    else:  # downlink: rx=UT, tx=BS
        bs = assoc.argmax(axis=1)
        return np.array([pl_db[u, bs[u]] for u in range(assoc.shape[0])])


# --------------------------------------------------------------------------
# Patched (fixed) version used as a control: orders serving links by UT index.
# An explicit `users_on` argument is required because a square association
# (e.g. a permutation matrix) is ambiguous between uplink and downlink.
# --------------------------------------------------------------------------
_orig_get_pathloss = su.get_pathloss
USERS_ON = {"value": "tx"}


def get_pathloss_fixed(h_freq, rx_tx_association=None, precision=None):
    pl_all, _ = _orig_get_pathloss(h_freq, None, precision)
    if rx_tx_association is None:
        return pl_all, None
    a = rx_tx_association.to(pl_all.device)
    if USERS_ON["value"] == "tx":
        bs_of_ut = a.argmax(dim=0)  # [num_ut]
        ut = torch.arange(a.shape[1], device=a.device)
        serving = pl_all[..., bs_of_ut, ut, :]
    else:
        bs_of_ut = a.argmax(dim=1)
        ut = torch.arange(a.shape[0], device=a.device)
        serving = pl_all[..., ut, bs_of_ut, :]
    return pl_all, serving


get_pathloss_fixed.PATCH_MARKER = True


def olpc_received_dbm(get_pl, pl_db, assoc):
    """Public-API chain: get_pathloss -> open_loop_uplink_power_control.
    Returns tx power [dBm] per output slot and the received power per PRB [dBm]
    at the serving BS for each UT (UT order)."""
    h = make_h(pl_db)
    assoc_t = torch.tensor(assoc, dtype=torch.int32)
    pl_all, pl_serv = get_pl(h, rx_tx_association=assoc_t, precision="double")
    # [num_ut] (sym axis = 1)
    pl_serv = pl_serv[..., 0]
    num_ut = pl_serv.shape[-1]
    num_sc = torch.full([num_ut], 12)  # 1 PRB per UT
    p_tx = open_loop_uplink_power_control(
        pl_serv, num_sc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=60.0,
        precision="double")
    # Received power per PRB at the *actual* serving BS of each UT
    # (UT u transmits with p_tx[u] because tx power is indexed by UT).
    a = np.asarray(assoc)
    bs = a.argmax(axis=0)
    pl_all_lin = pl_all[..., 0].cpu().numpy()  # [num_bs, num_ut]
    rx = np.array([p_tx[u].item() / pl_all_lin[bs[u], u] for u in range(num_ut)])
    return (watt_to_dbm(p_tx).cpu().numpy(),
            watt_to_dbm(torch.tensor(rx)).numpy(),
            lin_to_db(pl_serv).cpu().numpy())


np.set_printoptions(precision=2, suppress=True)

print("\n=== #2 case A: reviewer example, uplink 2 BS x 2 UT, assoc [[0,1],[1,0]] ===")
pl_db = [[100.0, 80.0],   # BS0 -> (UT0, UT1)
         [70.0, 110.0]]   # BS1 -> (UT0, UT1)
assoc = [[0, 1], [1, 0]]  # UT0->BS1 (70 dB), UT1->BS0 (80 dB)
_, out = get_pathloss(make_h(pl_db), torch.tensor(assoc), precision="double")
print("output pathloss_serving_tx [dB]:", lin_to_db(out[..., 0]).numpy())
print("expected in UT order (uplink)  :", ut_order_expected(pl_db, assoc, "tx"))
print("expected in UT order (downlink reading of same matrix):",
      ut_order_expected(np.array(pl_db).T, np.array(assoc).T, "rx"))

print("\n=== #2 case B: uplink 2 BS x 4 UT (non-square, unambiguous), "
      "BS0 serves UT1,UT3; BS1 serves UT0,UT2 ===")
pl_db_b = [[95.0, 81.0, 99.0, 83.0],
           [72.0, 105.0, 74.0, 108.0]]
assoc_b = [[0, 1, 0, 1], [1, 0, 1, 0]]
ptx, rx, pl_used = olpc_received_dbm(get_pathloss, pl_db_b, assoc_b)
print("original  : pathloss used per output slot [dB]:", pl_used)
print("            expected UT-order pathloss   [dB]:",
      ut_order_expected(pl_db_b, assoc_b, "tx"))
print("            OLPC tx power per UT [dBm]       :", ptx)
print("            rx power/PRB at serving BS [dBm] :", rx,
      " (doc: alpha=1 -> equals P0=-90)")

# Control: patched version
su.get_pathloss = get_pathloss_fixed
sionna.sys.get_pathloss = get_pathloss_fixed
assert sionna.sys.get_pathloss is get_pathloss_fixed and su.get_pathloss.PATCH_MARKER
USERS_ON["value"] = "tx"
ptx_f, rx_f, pl_used_f = olpc_received_dbm(sionna.sys.get_pathloss, pl_db_b, assoc_b)
print("patched   : patch active =", getattr(sionna.sys.get_pathloss, "PATCH_MARKER", False))
print("            pathloss used per output slot [dB]:", pl_used_f)
print("            rx power/PRB at serving BS [dBm] :", rx_f)
su.get_pathloss = _orig_get_pathloss
sionna.sys.get_pathloss = _orig_get_pathloss

print("\n=== #2 case C: tutorial-style contiguous uplink association "
      "(BS i serves UTs i*k..(i+1)*k-1) ===")
pl_db_c = np.random.uniform(70, 120, size=(3, 6))
assoc_c = np.zeros((3, 6), int)
for b in range(3):
    assoc_c[b, 2 * b:2 * b + 2] = 1
_, out_c = get_pathloss(make_h(pl_db_c), torch.tensor(assoc_c), precision="double")
print("max |output - UT-order expected| [dB]:",
      np.abs(lin_to_db(out_c[..., 0]).numpy()
             - ut_order_expected(pl_db_c, assoc_c, "tx")).max())

print("\n=== #2 case D: strongest-BS (min pathloss) association, uplink, "
      "seed 0, 200 drops of 3 BS x 12 UT ===")
rng = np.random.default_rng(0)
n_wrong, n_total, n_drop_affected = 0, 0, 0
for _ in range(200):
    pl = rng.uniform(70, 130, size=(3, 12))
    a = np.zeros_like(pl, dtype=int)
    a[pl.argmin(axis=0), np.arange(12)] = 1
    _, o = get_pathloss(make_h(pl), torch.tensor(a), precision="double")
    got = lin_to_db(o[..., 0]).numpy()
    exp = ut_order_expected(pl, a, "tx")
    w = int((np.abs(got - exp) > 1e-6).sum())
    n_wrong += w
    n_total += 12
    n_drop_affected += int(w > 0)
print(f"UT entries with a pathloss that is not their own: {n_wrong}/{n_total} "
      f"({100*n_wrong/n_total:.1f}%), drops affected: {n_drop_affected}/200")

print("\n=== #2 case E: downlink layout (rx=UT) with non-contiguous association ===")
pl_db_e = np.array(pl_db_b).T  # [num_ut=4, num_bs=2]
assoc_e = np.array(assoc_b).T
_, out_e = get_pathloss(make_h(pl_db_e), torch.tensor(assoc_e), precision="double")
print("max |output - UT-order expected| [dB]:",
      np.abs(lin_to_db(out_e[..., 0]).numpy()
             - ut_order_expected(pl_db_e, assoc_e, "rx")).max())

# --------------------------------------------------------------------------
print("\n=== #11 ===")


def try_call(label, pl_db, assoc):
    try:
        _, o = get_pathloss(make_h(pl_db), torch.tensor(assoc), precision="double")
        print(f"{label}: accepted, output [dB] = {lin_to_db(o[..., 0]).numpy()}")
    except Exception as e:  # noqa: BLE001
        print(f"{label}: {type(e).__name__}: {e}")


pl_dl = [[80.0, 90.0, 100.0],   # UT0 -> BS0..2
         [95.0, 85.0, 105.0]]   # UT1 -> BS0..2
try_call("#11-a downlink 2 UT x 3 BS, assoc [[1,0,0],[0,1,0]] (valid)",
         pl_dl, [[1, 0, 0], [0, 1, 0]])
try_call("#11-a' uplink 3 BS x 2 UT, assoc [[1,0],[0,1],[0,0]] (valid)",
         np.array(pl_dl).T, [[1, 0], [0, 1], [0, 0]])
try_call("#11-a'' downlink 1 UT x 4 BS, assoc [[0,1,0,0]] (valid)",
         [[80.0, 70.0, 90.0, 100.0]], [[0, 1, 0, 0]])
try_call("#11-b downlink 2 UT x 2 BS, assoc [[1,1],[0,0]] "
         "(invalid as downlink: UT0 two links, UT1 none)",
         [[80.0, 90.0], [95.0, 85.0]], [[1, 1], [0, 0]])
try_call("#11-b' downlink 3 UT x 2 BS, assoc [[1,1],[0,0],[1,0]] "
         "(non-square, UT axis unambiguous, invalid)",
         [[80.0, 90.0], [95.0, 85.0], [70.0, 99.0]], [[1, 1], [0, 0], [1, 0]])
try_call("#11-b'' uplink 3 BS x 2 UT, assoc [[1,0],[0,1],[1,0]] "
         "(UT0 two links; sum=3=max(shape))",
         np.array(pl_dl).T, [[1, 0], [0, 1], [1, 0]])

# Control for #11: validation that checks per-user sums on either axis
print("\n--- #11 control: validation replaced by 'all row sums==1 or all column sums==1' ---")


def get_pathloss_valfix(h_freq, rx_tx_association=None, precision=None):
    a = rx_tx_association
    rows_ok = bool((a.sum(1) == 1).all())
    cols_ok = bool((a.sum(0) == 1).all())
    if not (rows_ok or cols_ok):
        raise ValueError("PATCHED: exactly one serving link per user required")
    users_on = "rx" if rows_ok else "tx"
    USERS_ON["value"] = users_on
    return get_pathloss_fixed(h_freq, a, precision)


get_pathloss_valfix.PATCH_MARKER = True
get_pathloss_saved = get_pathloss
get_pathloss = get_pathloss_valfix  # noqa: F811 (used by try_call)
print("patch active:", getattr(get_pathloss, "PATCH_MARKER", False))
try_call("#11-a  (patched)", pl_dl, [[1, 0, 0], [0, 1, 0]])
try_call("#11-a' (patched)", np.array(pl_dl).T, [[1, 0], [0, 1], [0, 0]])
try_call("#11-b' (patched)", [[80.0, 90.0], [95.0, 85.0], [70.0, 99.0]],
         [[1, 1], [0, 0], [1, 0]])
try_call("#11-b'' (patched)", np.array(pl_dl).T, [[1, 0], [0, 1], [1, 0]])
get_pathloss = get_pathloss_saved
