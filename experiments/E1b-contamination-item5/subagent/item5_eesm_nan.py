
"""Item 5 verification: EESM NaN at (mcs_table_index=2, mcs_index=28).

Usage: python item5_eesm_nan.py <device>
"""
import sys, math, warnings
import torch
import sionna, sionna.sys.effective_sinr as es_mod, sionna.sys.link_adaptation as la_mod, sionna.sys.phy_abstraction as pa_mod
from sionna.phy import config
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation
from sionna.phy.utils import db_to_lin

dev = sys.argv[1] if len(sys.argv) > 1 else config.device
torch.manual_seed(0)
print("== import paths ==")
print("sionna:", sionna.__file__)
print("effective_sinr:", es_mod.__file__)
print("link_adaptation:", la_mod.__file__)
print("phy_abstraction:", pa_mod.__file__)
print("device:", dev, "default config.device:", config.device, "torch", torch.__version__)

# ---------------------------------------------------------------- A: EESM direct
print("\n== A. EESM direct ==")
eesm = EESM(device=dev)
bt = eesm.beta_tensor
print("beta_tensor shape:", tuple(bt.shape))
print("len(beta_table[1]) =", len(eesm.beta_table["index"][1]), " len(beta_table[2]) =", len(eesm.beta_table["index"][2]))
print("beta_tensor[0,27], [0,28] =", bt[0,27].item(), bt[0,28].item())
print("beta_tensor[1,27], [1,28] =", bt[1,27].item(), bt[1,28].item())
zeros = (bt == 0).nonzero().tolist()
print("zero cells in beta_tensor (table_idx-1, mcs):", zeros)

# sinr: [num_ofdm=2, num_sc=4, num_ut=4, streams=1], all positive
sinr = db_to_lin(torch.empty(2, 4, 4, 1).uniform_(-5, 30)).to(dev)
mcs = torch.tensor([27, 28, 28, 0], dtype=torch.int32, device=dev)
tab = torch.tensor([2, 2, 1, 2], dtype=torch.int32, device=dev)
out = eesm(sinr, mcs, mcs_table_index=tab)
print("UT (mcs,table):", list(zip(mcs.tolist(), tab.tolist())))
print("sinr_eff:", out.tolist())
print("isnan:", torch.isnan(out).tolist())

# trace intermediate values for UT1 (mcs 28, table 2), mimicking effective_sinr.py:410-427
b = torch.tensor(0.0)
s = sinr[..., 1, 0].flatten().cpu()
step1 = s / b
step2 = torch.exp(-step1)
step3 = torch.log(step2.sum() / s.numel())
step4 = -b * step3
print("trace: sinr/beta ->", step1[:3].tolist(), "; exp(-.) ->", step2[:3].tolist(),
      "; log(mean) ->", step3.item(), "; -beta*log ->", step4.item(),
      "; clamp(NaN) ->", torch.clamp(step4, 1e-3, 1e3).item())

# per_stream=True
out_ps = eesm(sinr, mcs, mcs_table_index=tab, per_stream=True)
print("per_stream=True isnan:", torch.isnan(out_ps).squeeze(-1).tolist())

# Control: replace the padded zero with a positive value
eesm_ctl = EESM(device=dev)
eesm_ctl._beta_tensor[1, 28] = 132.54
print("control: patched beta_tensor[1,28] =", eesm_ctl.beta_tensor[1,28].item(), "(patch effective:", eesm_ctl.beta_tensor[1,28].item() != 0, ")")
out_ctl = eesm_ctl(sinr, mcs, mcs_table_index=tab)
print("control sinr_eff:", out_ctl.tolist(), "isnan:", torch.isnan(out_ctl).tolist())
print("other UTs unchanged by patch:", torch.equal(out[[0,2,3]], out_ctl[[0,2,3]]))

# ---------------------------------------------------------------- B: PHYAbstraction direct
print("\n== B. PHYAbstraction direct (mcs 28, table 2) ==")
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    phy = PHYAbstraction(device=dev)
print("bler_table_interp shape:", tuple(phy.bler_table_interp.shape), "-> num_mcs (ILLA candidates) =", phy.bler_table_interp.shape[2])
for cat in (0, 1):
    row = phy.bler_table_interp[cat, 1, 28]
    print(f"cat {cat} table 2 MCS 28 BLER row: all inf = {bool(torch.isinf(row).all())}")
sinr1 = db_to_lin(torch.full((2, 4, 1, 1), 20.0)).to(dev)
for cat in (0, 1):
    try:
        r = phy(torch.tensor([28], dtype=torch.int32, device=dev), sinr=sinr1, mcs_table_index=2, mcs_category=cat)
        print(f"cat {cat} default check -> no exception, sinr_eff={r[2].tolist()}")
    except Exception as e:
        print(f"cat {cat} default check_mcs_index_validity=True -> {type(e).__name__}: {str(e)[:120]}")
    r = phy(torch.tensor([28], dtype=torch.int32, device=dev), sinr=sinr1, mcs_table_index=2, mcs_category=cat,
            check_mcs_index_validity=False)
    print(f"cat {cat} check=False -> num_decoded_bits={r[0].tolist()} harq={r[1].tolist()} sinr_eff={r[2].tolist()} tbler={r[3].tolist()} bler={r[4].tolist()}")

# ---------------------------------------------------------------- C: ILLA with sinr input (EESM path)
print("\n== C. ILLA (sinr input, table 2) ==")
def run_illa(patch, cat, sinr_in):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        phy_c = PHYAbstraction(device=dev)
    if patch:
        phy_c._sinr_effective_fun._beta_tensor[1, 28] = 132.54
    rec = {}
    orig = phy_c._sinr_effective_fun.call
    def wrapped(sinr, mcs_index=None, **kw):
        o = orig(sinr, mcs_index=mcs_index, **kw)
        rec["mcs"] = mcs_index.detach().clone(); rec["sinr_eff"] = o.detach().clone()
        return o
    phy_c._sinr_effective_fun.call = wrapped
    illa = InnerLoopLinkAdaptation(phy_c, bler_target=0.1, device=dev)
    # also capture tbler_per_mcs
    orig_phy_call = phy_c.call
    def phy_wrapped(*a, **kw):
        o = orig_phy_call(*a, **kw)
        rec["tbler"] = o[3].detach().clone(); return o
    phy_c.call = phy_wrapped
    m = illa(sinr=sinr_in, mcs_table_index=2, mcs_category=cat)
    return m, rec

# batch=3, ofdm=2, sc=8, num_ut=6, streams=2 ; SINRs from -5 dB to 40 dB across UTs
lv = torch.tensor([-5., 5., 15., 25., 35., 45.])
sinr_db = lv.view(1,1,1,6,1) + torch.randn(3, 2, 8, 6, 2) * 2
sinr_c = db_to_lin(sinr_db).to(dev)
for cat in (0, 1):
    m_bug, rec_bug = run_illa(False, cat, sinr_c)
    m_ctl, rec_ctl = run_illa(True, cat, sinr_c)
    se_b = rec_bug["sinr_eff"]; se_c = rec_ctl["sinr_eff"]  # [batch, num_mcs, num_ut]
    nan_mcs = sorted(set(rec_bug["mcs"][torch.isnan(se_b)].tolist()))
    print(f"cat {cat}: candidate sinr_eff shape {tuple(se_b.shape)}; MCS indices with NaN sinr_eff (bug): {nan_mcs}; "
          f"NaN count {int(torch.isnan(se_b).sum())}; control NaN count {int(torch.isnan(se_c).sum())}")
    print(f"   tbler at MCS 28 (bug): unique {torch.unique(rec_bug['tbler'][:, 28, :]).tolist()} ; (control): {torch.unique(rec_ctl['tbler'][:, 28, :]).tolist()}")
    print(f"   any NaN in tbler_per_mcs (bug): {bool(torch.isnan(rec_bug['tbler']).any())}")
    print(f"   ILLA mcs (bug)    : {m_bug.tolist()}")
    print(f"   ILLA mcs (control): {m_ctl.tolist()}")
    print(f"   identical: {torch.equal(m_bug, m_ctl)}")

# ---------------------------------------------------------------- D: OLLA - does it call EESM?
print("\n== D. OLLA (does it reach EESM?) ==")
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    phy_d = PHYAbstraction(device=dev)
calls = {"n": 0}
orig_d = phy_d._sinr_effective_fun.call
def cnt(*a, **kw):
    calls["n"] += 1; return orig_d(*a, **kw)
phy_d._sinr_effective_fun.call = cnt
olla = OuterLoopLinkAdaptation(phy_d, num_ut=4, batch_size=2, device=dev)
m_o = olla(num_allocated_re=torch.full((2,4), 100, device=dev), harq_feedback=torch.ones(2,4, dtype=torch.int32, device=dev),
           sinr_eff=db_to_lin(torch.full((2,4), 40.0)).to(dev), mcs_table_index=2, mcs_category=1)
print("OLLA mcs:", m_o.tolist(), "EESM calls during OLLA:", calls["n"])
