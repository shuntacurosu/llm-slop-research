"""Finding 18: EESM zero-padded beta gives NaN for (table 2, MCS 28)."""
import torch, warnings
warnings.filterwarnings("ignore")
import sionna.sys.effective_sinr as es_mod
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy.nr.utils import MCSDecoderNR
print("effective_sinr from", es_mod.__file__)
dev = "cpu"
torch.manual_seed(0)

eesm = EESM(device=dev)
bt = eesm.beta_tensor
print("beta_tensor shape", tuple(bt.shape), "len table1/2 =", [len(eesm.beta_table['index'][k]) for k in (1, 2)])
print("beta[table2, mcs27] =", bt[1, 27].item(), " beta[table2, mcs28] =", bt[1, 28].item())

sinr = 10 ** (torch.rand(1, 14, 12, 1, 1) * 3 - 0.5)  # -5..25 dB
for t, m in [(2, 28), (2, 27), (1, 28)]:
    se = eesm(sinr, torch.tensor([[m]]), mcs_table_index=t)
    print(f"eesm(mcs={m}, table={t}) -> {se.tolist()}")
for t, m in [(1, 29), (2, 29)]:
    try:
        se = eesm(sinr, torch.tensor([[m]]), mcs_table_index=t)
        print(f"eesm(mcs={m}, table={t}) -> {se.tolist()}")
    except Exception as e:
        print(f"eesm(mcs={m}, table={t}) raised {type(e).__name__}: {str(e)[:120]}")

dec = MCSDecoderNR(device=dev)
for cat in (0, 1):
    for t, m in [(2, 27), (2, 28)]:
        try:
            r = dec(torch.tensor([m]), t, cat, check_index_validity=True)
            print(f"MCSDecoderNR(cat={cat}, table={t}, mcs={m}, check=True) -> {[x.tolist() for x in r]}")
        except Exception as e:
            print(f"MCSDecoderNR(cat={cat}, table={t}, mcs={m}, check=True) raised {type(e).__name__}: {str(e)[:120]}")

phy = PHYAbstraction(device=dev)
interp = phy.bler_table_interp
print("bler_table_interp shape", tuple(interp.shape))
for cat in (0, 1):
    v = interp[cat, 1, 28]
    print(f"interp[cat={cat}, table2, mcs28]: all inf? {bool(torch.isinf(v).all())}")

# PHYAbstraction with sinr and mcs 28 table 2
for chk in (True, False):
    try:
        out = phy(torch.tensor([[28]], dtype=torch.int32), sinr=sinr, mcs_table_index=2, mcs_category=0,
                  check_mcs_index_validity=chk)
        print(f"PHYAbs(mcs=28,table=2,check={chk}) -> sinr_eff={out[2].tolist()} tbler={out[3].tolist()} harq={out[1].tolist()}")
    except Exception as e:
        print(f"PHYAbs(mcs=28,table=2,check={chk}) raised {type(e).__name__}: {str(e)[:120]}")

# ILLA with sinr input, table 2: capture inner PHYAbs outputs
captured = {}
orig_call = PHYAbstraction.call
def spy(self, *a, **k):
    out = orig_call(self, *a, **k)
    captured["sinr_eff"] = out[2]; captured["tbler"] = out[3]
    return out
PHYAbstraction.call = spy
illa = InnerLoopLinkAdaptation(phy)
B, U = 64, 8
torch.manual_seed(1)
sinr_b = 10 ** ((torch.rand(B, 14, 24, U, 2) * 40 - 10) / 10)
res = {}
for cat in (0, 1):
    m = illa(sinr=sinr_b, mcs_table_index=2, mcs_category=cat)
    se = captured["sinr_eff"]; tb = captured["tbler"]
    print(f"ILLA cat={cat} table2: NaN in inner sinr_eff at MCS28? {bool(torch.isnan(se[..., 28, :]).all())}, "
          f"NaN elsewhere? {bool(torch.isnan(se[..., :28, :]).any())}, tbler MCS28 all inf? {bool(torch.isinf(tb[..., 28, :]).all())}")
    res[cat] = m.clone()
    print(f"  selected MCS histogram: {torch.bincount(m.flatten(), minlength=29).tolist()}")

# Control: fill padded beta with beta[27] -> NaN disappears; ILLA output compared
illa._phy_abstraction._sinr_effective_fun._beta_tensor[1, 28] = bt[1, 27]
print("control patch applied: beta[table2, mcs28] =", illa._phy_abstraction._sinr_effective_fun.beta_tensor[1, 28].item())
for cat in (0, 1):
    m = illa(sinr=sinr_b, mcs_table_index=2, mcs_category=cat)
    se = captured["sinr_eff"]
    print(f"CONTROL cat={cat}: NaN in inner sinr_eff at MCS28? {bool(torch.isnan(se[..., 28, :]).any())}; "
          f"ILLA output identical to original? {bool(torch.equal(m, res[cat]))}")
se = eesm(sinr, torch.tensor([[28]]), mcs_table_index=2)
print("standalone eesm (separate object, unpatched) still NaN:", se.tolist())
PHYAbstraction.call = orig_call
