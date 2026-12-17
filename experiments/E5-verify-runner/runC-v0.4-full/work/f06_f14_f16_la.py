"""Findings 6 (inf SINR -> worst BLER), 14 (negative fill MCS rejected), 16 (OLLA.reset defaults)."""
import math, torch
from common import header
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation, EESM
from sionna.phy.utils import lin_to_db
header(PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation)
lin2db = lambda x: [round(10 * math.log10(v), 2) if v > 0 else v for v in x.flatten().tolist()]

# ---------------- Finding 6 ----------------
for dev in ["cpu", "cuda:0"]:
    pa = PHYAbstraction(device=dev)
    x = torch.tensor([float("inf"), 1e3, float("nan"), 1e30], device=dev)
    print(f"[F6] {dev}: get_bler(MCS10,t1,cat1,cbs1000, [inf, 1e3, nan, 1e30]) =", pa.get_bler(10, 1, 1, 1000, x).tolist())
    db = lin_to_db(x)
    print(f"[F6] {dev}: snr idx from grid:", pa.get_idx_from_grid(db, "snr").tolist(), "len grid", len(pa._snr_dbs_interp))
    raw = torch.round((db - (-5)) / 0.1)
    print(f"[F6] {dev}: raw float idx {raw.tolist()} -> int32 cast {raw.to(torch.int32).tolist()}")
    # bypass path
    nb, harq, se, tb, bl = pa(torch.tensor([10, 10], device=dev), sinr_eff=torch.tensor([float("inf"), 1e3], device=dev),
                              num_allocated_re=torch.tensor([500, 500], device=dev), mcs_category=1)
    print(f"[F6] {dev}: PHYAbstraction bypass sinr_eff=[inf,1e3]: tbler={tb.tolist()} harq={harq.tolist()} bits={nb.tolist()}")
    illa = InnerLoopLinkAdaptation(pa, device=dev)
    m = illa(sinr_eff=torch.tensor([float("inf"), 1e3], device=dev), num_allocated_re=torch.tensor([500, 500], device=dev), mcs_category=1)
    print(f"[F6] {dev}: ILLA sinr_eff=[inf,1e3] -> MCS {m.tolist()}")
    olla = OuterLoopLinkAdaptation(pa, num_ut=2, device=dev)
    m = olla(torch.tensor([500, 500], device=dev), torch.tensor([-1, -1], device=dev), torch.tensor([float("inf"), 1e3], device=dev), mcs_category=1)
    print(f"[F6] {dev}: OLLA feedback sinr_eff=[inf,1e3] -> MCS {m.tolist()}")
    # Can inf reach PHYAbstraction via the sinr (EESM) path? per-RE sinr = inf
    s = torch.full((1, 14, 12, 1, 1), float("inf"), device=dev)
    out = pa(torch.tensor([[10]], device=dev), sinr=s, mcs_category=1)
    print(f"[F6] {dev}: sinr path with per-RE inf -> sinr_eff {lin2db(out[2])} dB, tbler {out[3].tolist()}")
# control: clamp in float before cast
import sionna.sys.phy_abstraction as pmod
orig = pmod.PHYAbstraction.get_idx_from_grid
def patched(self, val, which):
    if which == "snr":
        val = torch.nan_to_num(torch.as_tensor(val, dtype=self.dtype, device=self.device), nan=-1e4, posinf=1e4, neginf=-1e4)
    return orig(self, val, which)
pmod.PHYAbstraction.get_idx_from_grid = patched
pa = PHYAbstraction(device="cpu")
print("[F6-control] cpu, nan_to_num before cast: get_bler([inf,1e3]) =", pa.get_bler(10, 1, 1, 1000, torch.tensor([float("inf"), 1e3])).tolist())
pmod.PHYAbstraction.get_idx_from_grid = orig

# ---------------- Finding 14 ----------------
pa = PHYAbstraction()
illa = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1)
sinr_eff = torch.tensor([100.0, 100.0]); nre = torch.tensor([500, 0])
mcs = illa(sinr_eff=sinr_eff, num_allocated_re=nre)
print("[F14] ILLA(fill_mcs_value=-1) ->", mcs.tolist())
for chk in [True, False]:
    try:
        out = pa(mcs, sinr_eff=sinr_eff, num_allocated_re=nre, check_mcs_index_validity=chk)
        print(f"[F14] pa(mcs, check={chk}) OK: harq {out[1].tolist()}")
    except Exception as e:
        print(f"[F14] pa(mcs, check={chk}) raised", type(e).__name__, str(e)[:90])
# sinr path (EESM clamps negative MCS) - does PHYAbstraction still fail?
s = torch.zeros(1, 14, 12, 2, 1); s[..., 0, :] = 100.0
try:
    out = pa(mcs.unsqueeze(0), sinr=s)
    print("[F14] sinr path OK:", out[1].tolist())
except Exception as e:
    print("[F14] sinr path raised", type(e).__name__, str(e)[:90])
# OLLA with fill -1? OLLA builds ILLA internally with default fill 0
olla = OuterLoopLinkAdaptation(pa, num_ut=2)
print("[F14] OLLA internal ILLA fill value:", olla._illa._fill_mcs_value.item())
# control: same with fill_mcs_value=0 (default)
illa0 = InnerLoopLinkAdaptation(pa)
mcs0 = illa0(sinr_eff=sinr_eff, num_allocated_re=nre)
out = pa(mcs0, sinr_eff=sinr_eff, num_allocated_re=nre)
print("[F14-control] fill 0 ->", mcs0.tolist(), "harq", out[1].tolist())
# workaround: clamp before PHYAbstraction
out = pa(mcs.clamp_min(0), sinr_eff=sinr_eff, num_allocated_re=nre)
print("[F14] workaround mcs.clamp_min(0) -> harq", out[1].tolist(), "bits", out[0].tolist())

# ---------------- Finding 16 ----------------
pa = PHYAbstraction()
o = OuterLoopLinkAdaptation(pa, num_ut=2, sinr_eff_init=0.0)
print("[F16] __init__(sinr_eff_init=0): sinr_eff_db_last =", o._sinr_eff_db_last.tolist())
o.reset(sinr_eff_init=0.0)
print("[F16] reset(sinr_eff_init=0): sinr_eff_db_last =", o._sinr_eff_db_last.tolist())
o.reset(sinr_eff_init=0.0, sinr_eff_init_fill=0.0)
print("[F16] reset(0, fill=0): sinr_eff_db_last =", o._sinr_eff_db_last.tolist())
m = o(torch.tensor([500, 500]), torch.tensor([-1, -1]), torch.tensor([0.0, 0.0]))
print("[F16] after reset(0, fill=0) and no feedback -> MCS", m.tolist())
try:
    OuterLoopLinkAdaptation(pa, num_ut=2, sinr_eff_init_fill=0.0)
except Exception as e:
    print("[F16] __init__(fill=0) raised", type(e).__name__, e)
o2 = OuterLoopLinkAdaptation(pa, num_ut=2, sinr_eff_init=0.0)
m_init = o2(torch.tensor([500, 500]), torch.tensor([-1, -1]), torch.tensor([0.0, 0.0]))
o2.reset(sinr_eff_init=0.0)
o2._offset.zero_()
m_reset = o2(torch.tensor([500, 500]), torch.tensor([-1, -1]), torch.tensor([0.0, 0.0]))
print("[F16] MCS right after __init__(sinr_eff_init=0):", m_init.tolist(), " after reset(sinr_eff_init=0):", m_reset.tolist())
# default reset() (sinr_eff_init=1.0 > 0) -> fill not used
o3 = OuterLoopLinkAdaptation(pa, num_ut=2)
a = o3._sinr_eff_db_last.clone(); o3.reset(); print("[F16] default reset() equals init state:", torch.equal(a, o3._sinr_eff_db_last))
