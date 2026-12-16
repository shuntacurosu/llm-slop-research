"""Findings 6, 10, 14, 17: PHYAbstraction / EESM edge cases."""
import sys
import warnings
import torch
import sionna.sys.phy_abstraction as pa_mod
from sionna.phy import config
from sionna.phy.utils import db_to_lin, lin_to_db
from sionna.sys import PHYAbstraction, EESM, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation

dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
config.device = dev
config.seed = 11
print("phy_abstraction module:", pa_mod.__file__, "device:", dev)
phy = PHYAbstraction()

# ---------------- Finding 6 ----------------
print("\n--- Finding 6 ---")
vals = torch.tensor([float("inf"), 1e3, float("nan"), 1e6])
print("get_bler(10,1,1,1000,[inf,1e3,nan,1e6]) =", phy.get_bler(10, 1, 1, 1000, vals).tolist())
print("idx from grid for dB [inf, 30, nan, 60]:",
      phy.get_idx_from_grid(lin_to_db(vals), "snr").tolist(), "len grid", len(phy._snr_dbs_interp))
print("raw cast inf->int32:", torch.tensor([float("inf"), float("-inf"), float("nan")], device=dev).to(torch.int32).tolist())

# EESM path: sinr = inf on REs -> clamp -> finite
eesm = EESM()
s = torch.full((14, 12, 1, 1), float("inf"))
print("EESM(sinr=inf) ->", eesm(s, torch.tensor([10]), 1).tolist(), "(30 dB =", db_to_lin(30.0).item(), ")")
nb, harq, se, tbler, bler = phy(torch.tensor([10]), sinr=s, mcs_category=1)
print("PHYAbstraction(sinr=inf, default EESM path): sinr_eff", se.tolist(), "tbler", tbler.tolist())
# bypass path with sinr_eff = inf
nb, harq, se, tbler, bler = phy(torch.tensor([10, 10]), sinr_eff=torch.tensor([float("inf"), 1e3]),
                                num_allocated_re=torch.tensor([168, 168]), mcs_category=1)
print("PHYAbstraction(bypass sinr_eff=[inf,1e3]): tbler", tbler.tolist(), "harq", harq.tolist())
illa = InnerLoopLinkAdaptation(phy)
print("ILLA(sinr_eff=[inf,1e3]) ->", illa(sinr_eff=torch.tensor([float("inf"), 1e3]),
                                          num_allocated_re=torch.tensor([168, 168]), mcs_category=1).tolist())
# control: clamp in float before int cast
orig_g = PHYAbstraction.get_idx_from_grid


def patched_get_idx(self, val, which):
    if which == "snr":
        n = len(self._snr_dbs_interp); mmd = self._snr_db_interp_min_max_delta
    else:
        n = len(self._cbs_interp); mmd = self._cbs_interp_min_max_delta
    val = torch.as_tensor(val, dtype=self.dtype, device=self.device)
    f = torch.round((val - mmd[0]) / mmd[2])
    f = torch.nan_to_num(f, nan=0.0).clamp(0, n - 1)
    return f.to(torch.int32)


PHYAbstraction.get_idx_from_grid = patched_get_idx
try:
    print("[control] get_bler(...,[inf,1e3,nan,1e6]) =", phy.get_bler(10, 1, 1, 1000, vals).tolist())
    print("[control] ILLA(sinr_eff=[inf,1e3]) ->", illa(sinr_eff=torch.tensor([float("inf"), 1e3]),
                                                       num_allocated_re=torch.tensor([168, 168]), mcs_category=1).tolist())
finally:
    PHYAbstraction.get_idx_from_grid = orig_g

# ---------------- Finding 10 ----------------
print("\n--- Finding 10 ---")
print("beta tensor shape", tuple(eesm.beta_tensor.shape), "table2 entry 28 =", eesm.beta_tensor[1, 28].item())
sinr = db_to_lin(torch.full((14, 12, 1, 1), 10.0))
print("eesm(sinr, [28], table 2) =", eesm(sinr, torch.tensor([28]), mcs_table_index=2).tolist())
print("eesm(sinr, [27], table 2) =", eesm(sinr, torch.tensor([27]), mcs_table_index=2).tolist())
try:
    out = phy(torch.tensor([28]), sinr=sinr, mcs_table_index=2, mcs_category=1)
    print("PHYAbstraction(MCS 28, table 2, check=True):", [o.tolist() for o in out])
except Exception as e:
    print("PHYAbstraction(MCS 28, table 2, check=True) raised:", type(e).__name__, e)
out = phy(torch.tensor([28]), sinr=sinr, mcs_table_index=2, mcs_category=1, check_mcs_index_validity=False)
print("PHYAbstraction(MCS 28, table 2, check=False): sinr_eff", out[2].tolist(), "tbler", out[3].tolist(), "harq", out[1].tolist())
# Is MCS 28 a valid 38.214 table-2 MCS?
from sionna.phy.nr.utils import MCSDecoderNR
try:
    print("MCSDecoderNR(28, table 2, cat 1):", [t.tolist() for t in MCSDecoderNR()(torch.tensor([28]), torch.tensor([2]), torch.tensor([1]), check_index_validity=True)])
except Exception as e:
    print("MCSDecoderNR(28, table 2, cat 1) raised:", type(e).__name__, e)
# ILLA path over all MCS with SINR input and table 2
print("ILLA(sinr, table 2, cat 1) ->", illa(sinr=sinr, mcs_table_index=2, mcs_category=1).tolist())

# ---------------- Finding 14 ----------------
print("\n--- Finding 14 ---")
illa_m1 = InnerLoopLinkAdaptation(phy, fill_mcs_value=-1)
mcs = illa_m1(sinr_eff=torch.tensor([100.0, 0.0]), num_allocated_re=torch.tensor([168, 0]))
print("ILLA(fill_mcs_value=-1) ->", mcs.tolist())
s2 = torch.zeros(14, 12, 2, 1); s2[..., 0, :] = 100.0
for chk in (True, False):
    try:
        out = phy(mcs, sinr=s2, check_mcs_index_validity=chk)
        print(f"PHYAbstraction(mcs, check={chk}) OK:", [o.tolist() for o in out])
    except Exception as e:
        print(f"PHYAbstraction(mcs, check={chk}) raised:", type(e).__name__, e)
# control: clamp mcs for unscheduled
out = phy(torch.clamp(mcs, min=0), sinr=s2)
print("[control] PHYAbstraction(clamp(mcs,0)) harq:", out[1].tolist(), "tbler:", out[3].tolist())
# default fill value (0): OK
mcs0 = InnerLoopLinkAdaptation(phy)(sinr_eff=torch.tensor([100.0, 0.0]), num_allocated_re=torch.tensor([168, 0]))
print("default fill: ILLA ->", mcs0.tolist(), "PHYAbstraction harq:", phy(mcs0, sinr=s2)[1].tolist())

# ---------------- Finding 17 ----------------
print("\n--- Finding 17 ---")
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    p_empty = PHYAbstraction(load_bler_tables_from="does_not_exist.json")
print("warnings:", [str(x.message) for x in w])
print("bler_table:", dict(p_empty.bler_table), "== {} ?", p_empty.bler_table == {},
      "interp shape:", tuple(p_empty.bler_table_interp.shape))
try:
    r = InnerLoopLinkAdaptation(p_empty)(sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([100]))
    print("ILLA on empty tables ->", r)
except Exception as e:
    print("ILLA on empty tables raised:", type(e).__name__, str(e)[:120])
try:
    r = p_empty.get_bler(5, 1, 0, 1000, torch.tensor([10.0]))
    print("get_bler on empty ->", r)
except Exception as e:
    print("get_bler on empty raised:", type(e).__name__, str(e)[:120])
