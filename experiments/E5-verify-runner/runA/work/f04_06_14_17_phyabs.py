"""Verify #4 (setter path), #6 (inf -> int cast), #14 (negative MCS), #17 (warning never fires)."""
import json
import os
import sys
import warnings
import torch
import sionna.sys.phy_abstraction as PAmod
from sionna.phy import config
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy.utils import db_to_lin

dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
config.device = dev
config.seed = 7
print("phy_abstraction from:", PAmod.__file__, "device:", dev)
here = os.path.dirname(os.path.abspath(__file__))
tabdir = os.path.join(os.path.dirname(PAmod.__file__), "bler_tables")

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pa = PHYAbstraction(device=dev)

# ------------------------------------------------------------- #6
print("== #6")
for v in ([float("inf"), 1e3], [float("nan"), 1e3], [1e30, 1e3]):
    b = pa.get_bler(10, 1, 1, 1000, torch.tensor(v))
    idx = pa.get_idx_from_grid(10 * torch.log10(torch.tensor(v)), "snr")
    print(f"  get_bler(MCS10,t1,cat1,CBS1000, sinr_eff={v}) -> {b.tolist()}  snr idx={idx.tolist()} (grid len {len(pa._snr_dbs_interp)})")
raw = torch.round((torch.tensor([float('inf'), float('nan')], device=dev) + 5) / 0.1).to(torch.int32)
print("  raw cast of [inf, nan] to int32 on", dev, ":", raw.tolist())

# end-to-end: bypass path, noise-free user (sinr_eff=inf) vs very high finite sinr_eff
torch.manual_seed(0)
mcs = torch.tensor([20, 20], device=dev)
for se in ([float('inf'), 1e3],):
    out = pa(mcs, sinr_eff=torch.tensor(se, device=dev), num_allocated_re=torch.tensor([1000, 1000], device=dev),
             mcs_table_index=1, mcs_category=1)
    print(f"  PHYAbstraction bypass sinr_eff={se}: harq={out[1].tolist()} tbler={out[3].tolist()} bits={out[0].tolist()}")
illa = InnerLoopLinkAdaptation(pa, device=dev)
m = illa(sinr_eff=torch.tensor([float('inf'), 1e3], device=dev), num_allocated_re=torch.tensor([1000, 1000], device=dev),
         mcs_table_index=1, mcs_category=1)
print("  ILLA(sinr_eff=[inf, 1e3]) ->", m.tolist())


# control: clamp in float before cast
class PAFix(PHYAbstraction):
    def get_idx_from_grid(self, val, which):
        if which == "snr":
            n, mmd = len(self._snr_dbs_interp), self._snr_db_interp_min_max_delta
        else:
            n, mmd = len(self._cbs_interp), self._cbs_interp_min_max_delta
        val = torch.as_tensor(val, dtype=self.dtype, device=self.device)
        x = torch.nan_to_num(torch.round((val - mmd[0]) / mmd[2]), nan=0.0, posinf=n - 1, neginf=0.0)
        return torch.clamp(x, 0, n - 1).to(torch.int32)


with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pf = PAFix(device=dev)
assert type(pf).get_idx_from_grid is not PHYAbstraction.get_idx_from_grid
print("  control (clamp before cast) get_bler([inf,1e3]) ->", pf.get_bler(10, 1, 1, 1000, torch.tensor([float('inf'), 1e3])).tolist())
illa_f = InnerLoopLinkAdaptation(pf, device=dev)
print("  control ILLA(sinr_eff=[inf, 1e3]) ->", illa_f(sinr_eff=torch.tensor([float('inf'), 1e3], device=dev),
                                                     num_allocated_re=torch.tensor([1000, 1000], device=dev),
                                                     mcs_table_index=1, mcs_category=1).tolist())
# Can EESM ever produce inf? sinr per RE = inf
from sionna.sys import EESM
e = EESM(device=dev)
print("  EESM with per-RE sinr=inf ->", e(torch.full((2, 4, 1, 1), float('inf'), device=dev), torch.tensor([10]), 1).tolist())

# ------------------------------------------------------------- #4 (setter path)
print("== #4 setter path")
f1 = os.path.join(tabdir, "PDSCH_table1.json")
t = json.load(open(f1))
# modify MCS 10, all CBS -> BLER = 1 everywhere
for cbs, d in t["category"]["1"]["index"]["1"]["MCS"]["10"]["CBS"].items():
    d["BLER"] = [1.0] * len(d["BLER"])
mod = os.path.join(here, "tmp_PDSCH_table1_mcs10_all_ones.json")
json.dump(t, open(mod, "w"))
b_before = pa.get_bler(10, 1, 1, 500, db_to_lin(torch.tensor([20.0])))
pa.bler_table_filenames = [mod]
print("  bler_table MCS10 CBS500 BLER[-1] after setter:", pa.bler_table["category"][1]["index"][1]["MCS"][10]["CBS"][500]["BLER"][-1])
b_after = pa.get_bler(10, 1, 1, 500, db_to_lin(torch.tensor([20.0])))
print(f"  get_bler(MCS10, 20 dB): before setter {b_before.tolist()}, after setter {b_after.tolist()}")
print("  bler_table_interp shape after setter (table has only cat 1/tab 1):", tuple(pa.bler_table_interp.shape))
pa._interpolate_bler()
print("  control: after _interpolate_bler():", pa.get_bler(10, 1, 1, 500, db_to_lin(torch.tensor([20.0]))).tolist(),
      " shape", tuple(pa.bler_table_interp.shape))

# new category/table index via setter, starting from PUSCH table 1 only
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pa2 = PHYAbstraction(load_bler_tables_from=os.path.join(tabdir, "PUSCH_table1.json"), device=dev)
print("  pa2 interp shape:", tuple(pa2.bler_table_interp.shape))
pa2.bler_table_filenames = [os.path.join(tabdir, "PUSCH_table1.json"), os.path.join(tabdir, "PDSCH_table2.json")]
try:
    print("  pa2 get_bler(cat1, table2, MCS10):", pa2.get_bler(10, 2, 1, 500, db_to_lin(torch.tensor([20.0]))).tolist())
except Exception as ex:
    print("  pa2 get_bler(cat1, table2) raised:", type(ex).__name__, str(ex)[:150])

# ------------------------------------------------------------- #14
print("== #14")
illa_m1 = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1, device=dev)
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    pa = PHYAbstraction(device=dev)
illa_m1 = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1, device=dev)
sinr_eff = torch.tensor([db_to_lin(torch.tensor(15.0)).item(), 1.0], device=dev)
nre = torch.tensor([500, 0], device=dev)
m = illa_m1(sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
print("  ILLA(fill_mcs_value=-1) ->", m.tolist())
for chk in (True, False):
    try:
        r = pa(m, sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=1, check_mcs_index_validity=chk)
        print(f"  PHYAbstraction(check={chk}) ok:", [x.tolist() for x in r])
    except Exception as ex:
        print(f"  PHYAbstraction(check={chk}) raised:", type(ex).__name__, ex)
# full SINR path
sinr = torch.zeros(1, 12, 2, 1, device=dev)
sinr[..., 0, 0] = 30.0
m2 = illa_m1(sinr=sinr, mcs_table_index=1, mcs_category=1)
print("  ILLA(sinr path, fill -1) ->", m2.tolist())
try:
    r = pa(m2, sinr=sinr, mcs_table_index=1, mcs_category=1)
    print("  PHYAbstraction(sinr path) ok", [x.tolist() for x in r])
except Exception as ex:
    print("  PHYAbstraction(sinr path) raised:", type(ex).__name__, ex)
# control: clamp before call
r = pa(torch.clamp(m, min=0), sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
print("  control clamp(min=0):", [x.tolist() for x in r])
# default fill (0)
illa0 = InnerLoopLinkAdaptation(pa, device=dev)
m0 = illa0(sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
r = pa(m0, sinr_eff=sinr_eff, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
print("  default fill 0: mcs", m0.tolist(), "harq", r[1].tolist())

# ------------------------------------------------------------- #17
print("== #17")
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    try:
        p0 = PHYAbstraction(load_bler_tables_from="does_not_exist.json", device=dev)
        print("  constructed; bler_table =", dict(p0.bler_table), "interp shape", tuple(p0.bler_table_interp.shape))
    except Exception as ex:
        p0 = None
        print("  construction raised", type(ex).__name__, ex)
    print("  warnings:", [str(x.message)[:80] for x in w])
print("  _bler_table == {} :", p0._bler_table == {})
illa_e = InnerLoopLinkAdaptation(p0, device=dev)
try:
    print("  ILLA on empty ->", illa_e(sinr_eff=torch.tensor([10.0], device=dev), num_allocated_re=torch.tensor([100], device=dev)).tolist())
except Exception as ex:
    print("  ILLA on empty raised:", type(ex).__name__, str(ex)[:200])
try:
    print("  get_bler on empty ->", p0.get_bler(10, 1, 1, 500, torch.tensor([10.0])).tolist())
except Exception as ex:
    print("  get_bler on empty raised:", type(ex).__name__, str(ex)[:200])
try:
    print("  phy_abs call on empty ->", [x.tolist() for x in p0(torch.tensor([10], device=dev), sinr_eff=torch.tensor([10.0], device=dev), num_allocated_re=torch.tensor([100], device=dev))])
except Exception as ex:
    print("  phy_abs call on empty raised:", type(ex).__name__, str(ex)[:200])


# control: patched check
class PAWarn(PHYAbstraction):
    @PHYAbstraction.bler_table_filenames.setter
    def bler_table_filenames(self, value):
        PHYAbstraction.bler_table_filenames.fset(self, value)
        if not self._bler_table["category"]:
            warnings.warn("No BLER table found (patched check)", UserWarning)


with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    PAWarn(load_bler_tables_from="does_not_exist.json", device=dev)
    print("  control warnings:", [str(x.message)[:80] for x in w])
