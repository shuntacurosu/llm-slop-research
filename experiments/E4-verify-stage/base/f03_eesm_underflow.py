"""Finding 3: EESM exp underflow -> sinr_eff clamped to max."""
import sys
import torch
import sionna.sys.effective_sinr as es
from sionna.phy import config
from sionna.phy.utils import db_to_lin, lin_to_db
from sionna.sys import EESM, PHYAbstraction, OuterLoopLinkAdaptation, InnerLoopLinkAdaptation

dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
config.device = dev
config.seed = 3
print("effective_sinr module:", es.__file__, "device:", dev, "precision:", config.precision)

eesm = EESM()
beta0 = eesm.beta_tensor[0, 0].item()
print("beta(table1, MCS0) =", beta0)


def flat(db, n_ut=1):
    s = db_to_lin(torch.tensor(float(db))).item()
    return torch.full((1, 14, 48, n_ut, 1), s)


for db in (20, 22, 22.3, 23, 25, 28):
    out = eesm(flat(db), torch.tensor([[0]]), mcs_table_index=1)
    print(f"flat {db:5.1f} dB, MCS0: sinr_eff = {lin_to_db(out).item():.4f} dB")

# threshold in float32: exp(-x) == 0
x = torch.linspace(80, 110, 30001)
print("float32 exp underflow-to-0 starts at x =", x[torch.exp(-x) == 0][0].item(),
      "-> SINR =", 10 * torch.log10(x[torch.exp(-x) == 0][0] * beta0).item(), "dB for beta", beta0)

# mixed SINR (one RE low): no issue
s = flat(25)
s[0, 0, 0, 0, 0] = db_to_lin(torch.tensor(10.0))
print("25 dB with one RE at 10 dB, MCS0:", lin_to_db(eesm(s, torch.tensor([[0]]), 1)).item())

# Control: patched EESM.call with logsumexp
orig_call = es.EESM.call
calls = {"n": 0}


def patched_call(self, sinr, mcs_index, mcs_table_index=1, mcs_category=None, per_stream=False, **kw):
    calls["n"] += 1
    sinr = sinr.to(self.dtype)
    num_ut = sinr.shape[-2]
    nb = sinr.dim() - 4
    bd = list(sinr.shape[:nb])
    from sionna.phy.utils import scalar_to_shaped_tensor, gather_from_batched_indices, expand_to_rank
    mcs_index = scalar_to_shaped_tensor(mcs_index, torch.int32, bd + [num_ut], device=self.device)
    mti = scalar_to_shaped_tensor(mcs_table_index, torch.int32, bd + [num_ut], device=self.device)
    perm = list(range(nb)) + [nb + 2, nb + 3, nb, nb + 1]
    sinr = sinr.permute(*perm)
    axis = (-2, -1) if per_stream else (-3, -2, -1)
    nres = (sinr > 0).to(self.dtype).sum(dim=axis)
    mcs_index = torch.maximum(mcs_index, torch.tensor(0, device=self.device))
    beta = gather_from_batched_indices(self._beta_tensor, torch.stack([mti - 1, mcs_index], -1)).to(sinr.dtype)
    b1 = expand_to_rank(beta, sinr.dim(), axis=-1)
    z = torch.where(sinr > 0, -sinr / b1, torch.tensor(float("-inf"), device=self.device))
    lse = torch.logsumexp(z.flatten(start_dim=sinr.dim() - len(axis)), dim=-1)
    b2 = expand_to_rank(beta, lse.dim(), axis=-1)
    se = -b2 * (lse - torch.log(nres))
    se = torch.clamp(se, self._sinr_eff_min, self._sinr_eff_max)
    return torch.where(nres > 0, se, torch.zeros_like(se))


es.EESM.call = patched_call
try:
    for db in (22, 25, 28):
        out = eesm(flat(db), torch.tensor([[0]]), mcs_table_index=1)
        print(f"[control logsumexp] flat {db} dB MCS0: {lin_to_db(out).item():.4f} dB")
    print("patched call used:", calls["n"], "times")
finally:
    es.EESM.call = orig_call

# User-visible pipeline: PHYAbstraction (default EESM) -> sinr_eff -> OLLA -> next MCS -> PHYAbstraction
phy = PHYAbstraction()
num_re = torch.tensor([14 * 48])
for label, patch in (("code", False), ("control", True)):
    if patch:
        es.EESM.call = patched_call
    try:
        olla = OuterLoopLinkAdaptation(phy, num_ut=1, bler_target=0.1)
        sinr = flat(25)[0]
        mcs = torch.tensor([0])  # UT starts at a low MCS (e.g. first slot / fill value)
        hist = []
        for slot in range(4):
            nb, harq, se, tbler, bler = phy(mcs, sinr=sinr)
            hist.append((mcs.item(), round(lin_to_db(se).item(), 2), harq.item(), round(tbler.item(), 3)))
            mcs = olla(num_re, harq_feedback=harq, sinr_eff=se)
        print(f"[{label}] (MCS, reported sinr_eff dB, HARQ, TBLER) per slot:", hist)
    finally:
        es.EESM.call = orig_call

# ILLA directly with SINR: MCS choice unaffected?
illa = InnerLoopLinkAdaptation(phy)
print("ILLA(sinr=flat 25 dB) ->", illa(sinr=flat(25)[0]).item())
es.EESM.call = patched_call
print("ILLA(sinr=flat 25 dB) [control] ->", illa(sinr=flat(25)[0]).item())
es.EESM.call = orig_call

# Case where the inflated feedback changes the OLLA decision: flat 22.5 dB, start at MCS 3
print("\n--- OLLA loop at flat 22.5 dB, starting MCS 3 (lowest MCS in PUSCH table 1) ---")
for label, patch in (("code", False), ("control", True)):
    if patch:
        es.EESM.call = patched_call
    try:
        config.seed = 7
        phy2 = PHYAbstraction()
        olla = OuterLoopLinkAdaptation(phy2, num_ut=1, bler_target=0.1)
        sinr = flat(22.5)[0]
        mcs = torch.tensor([3])
        hist, bits = [], 0
        for slot in range(6):
            nb, harq, se, tbler, bler = phy2(mcs, sinr=sinr)
            bits += nb.item()
            hist.append((mcs.item(), round(lin_to_db(se).item(), 2), harq.item(), round(tbler.item(), 3)))
            mcs = olla(num_re, harq_feedback=harq, sinr_eff=se)
        print(f"[{label}] (MCS, sinr_eff dB, HARQ, TBLER):", hist, "decoded bits:", bits)
    finally:
        es.EESM.call = orig_call

print("\n--- OLLA loop, PDSCH (category 1) MCS table 2, flat SINR, starting MCS 2 ---")
print("beta(table2, MCS2) =", eesm.beta_tensor[1, 2].item())
for db in (23.0, 24.0, 25.0):
    for label, patch in (("code", False), ("control", True)):
        if patch:
            es.EESM.call = patched_call
        try:
            config.seed = 7
            phy2 = PHYAbstraction()
            olla = OuterLoopLinkAdaptation(phy2, num_ut=1, bler_target=0.1)
            sinr = flat(db)[0]
            mcs = torch.tensor([2])
            hist, bits, nacks = [], 0, 0
            for slot in range(6):
                nb, harq, se, tbler, bler = phy2(mcs, sinr=sinr, mcs_table_index=2, mcs_category=1)
                bits += nb.item(); nacks += int(harq.item() == 0)
                hist.append((mcs.item(), round(lin_to_db(se).item(), 2), harq.item(), round(tbler.item(), 3)))
                mcs = olla(num_re, harq_feedback=harq, sinr_eff=se, mcs_table_index=2, mcs_category=1)
            print(f"{db} dB [{label}] (MCS, sinr_eff dB, HARQ, TBLER):", hist, "bits:", bits, "NACKs:", nacks)
        finally:
            es.EESM.call = orig_call
