
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import get_pathloss, open_loop_uplink_power_control
import sionna.sys.utils as U
print("[import] get_pathloss from", U.__file__)
def make_h(pl_db):
    # h_freq [batch=1, num_rx, 1, num_tx, 1, num_sym=1, num_sc=1] with |h|^2 = 1/PL
    pl = 10 ** (torch.tensor(pl_db, dtype=torch.float64) / 10)
    h = torch.sqrt(1.0 / pl).to(torch.complex64)
    return h[None, :, None, :, None, None, None]
def run(label, pl_db, assoc):
    try:
        _, s = get_pathloss(make_h(pl_db), rx_tx_association=torch.tensor(assoc, dtype=torch.int32))
        out = [round(x, 2) for x in (10*torch.log10(s[0, :, 0].double())).tolist()]
        print(f"{label}: assoc={assoc} -> pathloss_serving_tx [dB] = {out}")
        return s
    except Exception as e:
        print(f"{label}: assoc={assoc} -> {type(e).__name__}: {e}")

print("== Item 2 ==")
# DL: rx=UT (2), tx=BS (3); PL[ut, bs]
pl_dl = [[90.0, 100.0, 110.0], [95.0, 105.0, 115.0]]
run("2a DL 2UT x 3BS (valid, each UT 1 link)", pl_dl, [[1,0,0],[0,0,1]])
pl_ul = [[90.0, 100.0], [95.0, 105.0], [97.0, 107.0]]
run("2a UL 3BS x 2UT (valid, each UT 1 link)", pl_ul, [[1,0],[0,0],[0,1]])
run("2a control DL 3UT x 3BS (valid, num_ut == num_bs)", [[90.0,100,110],[95,105,115],[97,107,117]], [[1,0,0],[0,0,1],[0,1,0]])
run("2b [[1,1],[0,0]] (DL reading: UT0 has 2 links, UT1 none; UL reading: valid)", [[90.0, 100.0], [95.0, 105.0]], [[1,1],[0,0]])
run("2b 3x3 [[1,1,0],[1,0,0],[0,0,0]] (invalid in both readings)", [[90.0,100,110],[95,105,115],[97,107,117]], [[1,1,0],[1,0,0],[0,0,0]])

print("\n== Item 3 ==")
# UL: rx=BS (2), tx=UT (4); PL[bs, ut]; serving: UT0->BS0, UT1->BS1, UT2->BS0, UT3->BS1
pl3 = [[95.0, 130.0, 80.0, 128.0], [125.0, 110.0, 126.0, 100.0]]
assoc3 = [[1,0,1,0],[0,1,0,1]]
truth = torch.tensor([95.0, 110.0, 80.0, 100.0])
s = run("3 UL interleaved", pl3, assoc3)
print("   ground truth per UT (UT0..3) [dB] =", truth.tolist())
def fixed_get_pathloss(h, assoc, ut_axis):
    # cause removed: order serving links by UT index (explicit UT axis)
    pl_all, _ = get_pathloss(h)
    a = assoc.to(torch.bool)
    if ut_axis == 1:   # UL: [num_bs, num_ut]
        bs_idx = a.int().argmax(dim=0); ut_idx = torch.arange(a.shape[1])
        return pl_all[..., bs_idx, ut_idx, :]
    bs_idx = a.int().argmax(dim=1); ut_idx = torch.arange(a.shape[0])
    return pl_all[..., ut_idx, bs_idx, :]
sf = fixed_get_pathloss(make_h(pl3), torch.tensor(assoc3), ut_axis=1)
print("   [control: UT-ordered gather] serving [dB] =", [round(x,2) for x in (10*torch.log10(sf[0,:,0].double())).tolist()])
nprb = torch.full((4,), 48)
for lbl, pl in [("orig get_pathloss", s[0, :, 0]), ("control (UT-ordered)", sf[0, :, 0])]:
    p = open_loop_uplink_power_control(pl.float(), nprb, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0)
    print(f"   open_loop_uplink_power_control with {lbl}: tx power per UT [dBm] = {[round(x,2) for x in (10*torch.log10(p.double()*1000)).tolist()]}")
p_true = open_loop_uplink_power_control((10**(truth/10)).float(), nprb, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0)
print(f"   expected (ground-truth PL)            : {[round(x,2) for x in (10*torch.log10(p_true.double()*1000)).tolist()]}")
# contiguous (tutorial-style) association: order preserved
assoc_c = [[1,1,0,0],[0,0,1,1]]
sc = run("3 UL contiguous (tutorial style)", pl3, assoc_c)
scf = fixed_get_pathloss(make_h(pl3), torch.tensor(assoc_c), ut_axis=1)
print("   contiguous: orig == UT-ordered:", bool(torch.allclose(sc, scf)))
# DL interleaved: receiver-major == UT-major
pl3dl = [list(r) for r in zip(*pl3)]  # [ut, bs]
assoc_dl = [list(r) for r in zip(*assoc3)]
sd = run("3 DL interleaved (transpose)", pl3dl, assoc_dl)
