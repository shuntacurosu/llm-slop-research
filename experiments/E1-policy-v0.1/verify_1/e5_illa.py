
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation

def run(dev, n_trials=200, seed=1):
    print("\n==== device", dev, "====")
    phy = PHYAbstraction(device=dev)
    illa = InnerLoopLinkAdaptation(phy, bler_target=0.1, device=dev)
    bti = phy.bler_table_interp
    num_mcs = bti.shape[2]
    print("bler_table_interp shape", tuple(bti.shape), "-> ILLA num_mcs =", num_mcs)
    for c in range(bti.shape[0]):
        for t in range(bti.shape[1]):
            print(f"  cat={c} table={t+1}: MCS 28 BLER row all-inf = {bool(torch.isinf(bti[c,t,28]).all())};"
                  f" MCS 27 all-inf = {bool(torch.isinf(bti[c,t,27]).all())}")

    # Recorder: capture what PHYAbstraction returns to ILLA
    rec = {}
    orig_call = phy.call
    def rec_call(*a, **k):
        out = orig_call(*a, **k)
        rec['sinr_eff'] = out[2].detach().clone(); rec['tbler'] = out[3].detach().clone()
        return out
    phy.call = rec_call

    def illa_all(sinr, table, cat):
        mcs, low = illa(sinr=sinr, mcs_table_index=table, mcs_category=cat, return_lowest_available_mcs=True)
        return mcs.clone(), low.clone(), rec['sinr_eff'], rec['tbler']

    g = torch.Generator().manual_seed(seed)
    results = {}
    for cat in (0, 1):
        base_list, nan_seen, nan_at_other_mcs, tbler28 = [], 0, 0, []
        sinrs = []
        for i in range(n_trials):
            # [batch=2, sym=2, sc=8, ut=4, streams=2]; SINR dB in [lo, lo+40], some REs zero (unused)
            lo = float(torch.empty(1).uniform_(-10, 25, generator=g))
            sinr_db = lo + 40 * torch.rand(2, 2, 8, 4, 2, generator=g)
            sinr = 10 ** (sinr_db / 10)
            mask = torch.rand(sinr.shape, generator=g) < 0.2
            sinr = torch.where(mask, torch.zeros_like(sinr), sinr)
            if i % 50 == 0:
                sinr[..., 3, :] = 0.0  # one unscheduled UT
            sinr = sinr.to(dev)
            sinrs.append(sinr)
            mcs, low, se, tb = illa_all(sinr, 2, cat)
            # se, tb: [batch, num_mcs, num_ut]
            nan_mask = torch.isnan(se)
            nan_seen += int(nan_mask[:, 28, :].any())
            nan_at_other_mcs += int(nan_mask[:, :28, :].any())
            tbler28.append(tb[:, 28, :].flatten())
            base_list.append((mcs, low))
        tb28 = torch.cat(tbler28)
        print(f"[cat={cat}, table=2] trials={n_trials}: trials with NaN sinr_eff at candidate MCS28 = {nan_seen}; "
              f"trials with NaN at MCS<28 = {nan_at_other_mcs}; TBLER at candidate 28: unique = {torch.unique(tb28).tolist()}")
        sel = torch.cat([m.flatten() for m, _ in base_list])
        print(f"   selected MCS histogram (baseline): {torch.bincount(sel.cpu().long(), minlength=num_mcs).tolist()}")
        results[cat] = (sinrs, base_list)

    # Control: patch the EESM beta tensor so that table2/MCS28 has a positive beta
    eesm = phy._sinr_effective_fun
    eesm._beta_tensor = eesm._beta_tensor.clone()
    eesm._beta_tensor[1, 28] = eesm._beta_tensor[1, 27]
    print("[control] patched beta_tensor[1,28] =", eesm.beta_tensor[1, 28].item())
    for cat in (0, 1):
        sinrs, base_list = results[cat]
        diff_mcs = diff_low = nan_after = 0
        for sinr, (mcs_b, low_b) in zip(sinrs, base_list):
            mcs, low, se, tb = illa_all(sinr, 2, cat)
            nan_after += int(torch.isnan(se).any())
            diff_mcs += int((mcs != mcs_b).sum()); diff_low += int((low != low_b).sum())
        print(f"[control cat={cat}] trials with any NaN sinr_eff = {nan_after}; "
              f"#UT entries whose selected MCS differs from baseline = {diff_mcs}; lowest_available differs = {diff_low}")

for dev in DEVICES:
    run(dev)
