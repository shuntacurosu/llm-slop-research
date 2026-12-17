"""id 16: get_bler raises for (category, table, MCS) beyond the interp-tensor extent instead of returning inf."""
import os, itertools
from common import *
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy.nr.utils import MCSDecoderNR
banner()
torch.manual_seed(0)

pusch1 = os.path.join(TABLE_DIR, "PUSCH_table1.json")
phy_p1, _, _ = catch(lambda: PHYAbstraction(load_bler_tables_from=pusch1), "construct PUSCH_table1 only")
print("interp shape (PUSCH_table1 only):", tuple(phy_p1.bler_table_interp.shape))

phy_def, _, _ = catch(lambda: PHYAbstraction(), "construct default")
print("interp shape (default):", tuple(phy_def.bler_table_interp.shape))

snr = torch.tensor([10.0])  # linear
cases = [("cat1 tab1 mcs10", 10, 1, 1), ("cat0 tab2 mcs10", 10, 2, 0), ("cat0 tab1 mcs28", 28, 1, 0),
         ("cat0 tab1 mcs0 (in extent, not in file)", 0, 1, 0), ("cat0 tab1 mcs10 (in file)", 10, 1, 0)]
for name, mcs, tab, cat in cases:
    for lab, phy in [("P1only", phy_p1), ("default", phy_def)]:
        out, exc, _ = catch(lambda: phy.get_bler(mcs, tab, cat, 1000, snr), f"get_bler {lab} {name}")
        if out is not None: print("     bler =", out.tolist())

# Is each combination valid for MCSDecoderNR? (contract of mcs index / table / category)
dec = MCSDecoderNR()
for name, mcs, tab, cat in cases[:3]:
    try:
        m, r = dec(torch.tensor([mcs]), torch.tensor([tab]), torch.tensor([cat]), check_index_validity=True)
        print(f"MCSDecoderNR valid for {name}: mod={m.tolist()} rate={[round(x,4) for x in r.tolist()]}")
    except Exception as e:
        print(f"MCSDecoderNR invalid for {name}: {type(e).__name__}: {e}")

# PHYAbstraction.call (public) with PUSCH_table1 only, mcs 28 cat 0 tab 1, and mcs 10 cat 1
for name, mcs, tab, cat in cases[:3]:
    catch(lambda: phy_p1(torch.tensor([mcs], dtype=torch.int32), sinr_eff=snr,
                         num_allocated_re=torch.tensor([1000], dtype=torch.int32),
                         mcs_table_index=tab, mcs_category=cat), f"PHYAbs.call P1only {name}")

# ILLA (public) with PUSCH_table1 only
illa_p1 = InnerLoopLinkAdaptation(phy_p1, bler_target=0.1)
for cat, tab in [(0, 1), (1, 1), (0, 2)]:
    out, exc, _ = catch(lambda: illa_p1(sinr_eff=torch.tensor([10.0, 100.0]),
                                        num_allocated_re=torch.tensor([1000, 1000], dtype=torch.int32),
                                        mcs_table_index=tab, mcs_category=cat), f"ILLA P1only cat{cat} tab{tab}")
    if out is not None: print("     mcs =", out.tolist())

# Default loading: sweep every combination valid for MCSDecoderNR and check get_bler never raises
nraise = 0; nvalid = 0; ninf = 0
for cat, tab, mcs in itertools.product([0, 1], [1, 2, 3, 4], range(32)):
    try:
        dec(torch.tensor([mcs]), torch.tensor([tab]), torch.tensor([cat]), check_index_validity=True)
    except Exception:
        continue
    nvalid += 1
    try:
        b = phy_def.get_bler(mcs, tab, cat, 1000, snr)
        ninf += int(torch.isinf(b).item())
    except Exception as e:
        nraise += 1; print("   default raises for", cat, tab, mcs, type(e).__name__)
print(f"default: valid (cat,tab,mcs) combos per MCSDecoderNR = {nvalid}, get_bler raised = {nraise}, returned inf = {ninf}")

# Control: pad interp tensor to the full category/table/MCS range with inf (fix proposed by review)
def pad_full(phy, shape=(2, 4, 29)):
    t = phy._bler_table_interp
    new = torch.full(tuple(shape) + tuple(t.shape[3:]), float("inf"), dtype=t.dtype, device=t.device)
    new[: t.shape[0], : t.shape[1], : t.shape[2]] = t
    phy._bler_table_interp = new
before = phy_p1.get_bler(10, 1, 0, 1000, snr)
pad_full(phy_p1)
print("PATCHED interp shape:", tuple(phy_p1.bler_table_interp.shape))
after = phy_p1.get_bler(10, 1, 0, 1000, snr)
print("in-file entry unchanged by patch:", before.tolist(), after.tolist())
for name, mcs, tab, cat in cases[:3]:
    out, exc, _ = catch(lambda: phy_p1(torch.tensor([mcs], dtype=torch.int32), sinr_eff=snr,
                                       num_allocated_re=torch.tensor([1000], dtype=torch.int32),
                                       mcs_table_index=tab, mcs_category=cat), f"PATCHED PHYAbs.call P1only {name}")
    if out is not None: print("     harq =", out[1].tolist(), "tbler =", out[3].tolist(), "bler =", out[4].tolist())
illa_p1 = InnerLoopLinkAdaptation(phy_p1, bler_target=0.1)
out, exc, _ = catch(lambda: illa_p1(sinr_eff=torch.tensor([10.0, 100.0]),
                                    num_allocated_re=torch.tensor([1000, 1000], dtype=torch.int32),
                                    mcs_table_index=1, mcs_category=1), "PATCHED ILLA P1only cat1 tab1")
if out is not None: print("     mcs =", out.tolist())
