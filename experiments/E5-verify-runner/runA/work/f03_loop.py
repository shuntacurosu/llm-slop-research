"""#3 L3: tutorial-like OLLA -> PHYAbstraction -> feedback loop, original vs patched EESM.

Scenario A: flat SINR 25 dB every slot.
Scenario B: i.i.d. per-slot SINR in {25 dB, 2 dB} with prob 0.5 (fast variation, stale feedback).
Common random numbers: same SINR trace and same HARQ random stream (config.seed) for both runs.
"""
import sys
import torch
sys.path.insert(0, ".")
from f03_f10_eesm_patch import EESMPatched  # noqa
from sionna.phy import config
from sionna.phy.utils import db_to_lin, lin_to_db
from sionna.sys import PHYAbstraction, OuterLoopLinkAdaptation, EESM
import sionna.sys.effective_sinr as ES

dev = "cuda:0"
config.device = dev
print("EESM from", ES.__file__)
B, S = 2000, 200
N_SYM, N_SC = 14, 48


def run(scenario, patched):
    config.seed = 1234
    eesm = EESMPatched(device=dev) if patched else EESM(device=dev)
    pa = PHYAbstraction(sinr_effective_fun=eesm, device=dev)
    olla = OuterLoopLinkAdaptation(pa, num_ut=B, device=dev)
    g = torch.Generator(device="cpu").manual_seed(99)
    harq = torch.full((B,), -1, dtype=torch.int32, device=dev)
    fb = torch.ones(B, device=dev)
    nre = torch.full((B,), N_SYM * N_SC, dtype=torch.int32, device=dev)
    rec = {"sinr_eff_db": [], "mcs": [], "bits": [], "nack": [], "offset": []}
    for s in range(S):
        if scenario == "A":
            sdb = torch.full((B,), 25.0)
        else:
            sdb = torch.where(torch.rand(B, generator=g) < 0.5, torch.tensor(25.0), torch.tensor(2.0))
        sinr = db_to_lin(sdb).to(dev).reshape(1, 1, B, 1).expand(N_SYM, N_SC, B, 1).contiguous()
        mcs = olla(nre, harq_feedback=harq, sinr_eff=fb, mcs_table_index=1, mcs_category=1)
        nd, harq, se, tbler, bler = pa(mcs, sinr=sinr, mcs_table_index=1, mcs_category=1)
        fb = se
        rec["sinr_eff_db"].append(lin_to_db(se).cpu())
        rec["mcs"].append(mcs.float().cpu())
        rec["bits"].append(nd.float().cpu())
        rec["nack"].append((harq == 0).float().cpu())
        rec["offset"].append(olla.offset.cpu())
    return {k: torch.stack(v) for k, v in rec.items()}  # [S, B]


for sc in ("A", "B"):
    o = run(sc, False)
    p = run(sc, True)
    print(f"== Scenario {sc}: B={B} UTs, S={S} slots")
    # slot 0 values
    print(f"  slot0 sinr_eff dB: orig {o['sinr_eff_db'][0].mean():.2f}, patched {p['sinr_eff_db'][0].mean():.2f}; slot0 MCS {o['mcs'][0].mean():.1f}")
    print(f"  fraction of (slot,UT) with sinr_eff differing >0.5 dB: {((o['sinr_eff_db'] - p['sinr_eff_db']).abs() > 0.5).float().mean():.4f}")
    print(f"  fraction of (slot,UT) with different MCS: {(o['mcs'] != p['mcs']).float().mean():.4f}")
    for k in ("bits", "nack", "mcs", "offset", "sinr_eff_db"):
        # per-UT time average, then mean and SE across UTs
        a = o[k].mean(0)
        b = p[k].mean(0)
        d = a - b
        print(f"  {k:12s}: orig {a.mean():10.3f}  patched {b.mean():10.3f}  diff {d.mean():9.4f} +- {d.std() / B ** 0.5:.4f} (SE over {B} UTs)")
