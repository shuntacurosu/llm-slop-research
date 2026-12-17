"""Verify findings #3 (EESM underflow -> +inf -> clamp 30 dB) and #10 (padded beta -> NaN)."""
import sys
import torch
import sionna.sys.effective_sinr as ES
from sionna.sys import EESM, PHYAbstraction, OuterLoopLinkAdaptation, InnerLoopLinkAdaptation
from sionna.phy.utils import db_to_lin, lin_to_db
from sionna.phy import config

dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
config.device = dev
print("effective_sinr from:", ES.__file__, "device:", dev)
torch.manual_seed(0)

eesm = EESM(device=dev)


def flat_sinr(db, n_sym=2, n_sc=12, n_ut=1, n_str=1):
    return torch.full((n_sym, n_sc, n_ut, n_str), float(db_to_lin(torch.tensor(db))), device=dev)


def eesm_ref(sinr, beta):
    """Reference EESM in float64 with logsumexp (control)."""
    s = sinr.double().flatten()
    s = s[s > 0]
    return float(-beta * (torch.logsumexp(-s / beta, 0) - torch.log(torch.tensor(float(s.numel()), dtype=torch.float64))))


print("== #3: flat SINR, table 1, MCS 0 (beta=%.2f)" % eesm.beta_table['index'][1][0])
for db in [20, 22, 22.5, 23, 24, 25, 28]:
    out = eesm(flat_sinr(db), torch.tensor([0]), mcs_table_index=1)
    print(f"  in {db:5.1f} dB -> EESM {float(lin_to_db(out))[0] if out.dim() else float(lin_to_db(out)):.4f} dB"
          if False else f"  in {db:5.1f} dB -> EESM {lin_to_db(out).item():.4f} dB ; ref(float64) {10*torch.log10(torch.tensor(eesm_ref(flat_sinr(db), 1.6))).item():.4f} dB")

# threshold search for beta=1.6 (flat)
lo, hi = 18.0, 30.0
for _ in range(40):
    mid = (lo + hi) / 2
    out = eesm(flat_sinr(mid), torch.tensor([0]), mcs_table_index=1)
    if lin_to_db(out).item() > mid + 1:
        hi = mid
    else:
        lo = mid
print(f"  flat-SINR threshold for beta=1.6 on {dev}: {hi:.3f} dB (SINR/beta = {float(db_to_lin(torch.tensor(hi)))/1.6:.2f})")

# Non-flat: RE SINR uniformly in [23, 35] dB -> true EESM close to min
g = torch.Generator().manual_seed(1)
sdb = 23 + 12 * torch.rand((2, 12, 1, 1), generator=g)
s = db_to_lin(sdb).to(dev)
out = eesm(s, torch.tensor([0]), mcs_table_index=1)
print(f"  non-flat [23,35] dB, MCS0: EESM {lin_to_db(out).item():.3f} dB, ref {10*torch.log10(torch.tensor(eesm_ref(s, 1.6))).item():.3f} dB")

# which MCS can trigger at <=30 dB (sinr/beta>~104 at 30 dB => beta < 1000/104 = 9.6)
for t in (1, 2):
    betas = eesm.beta_table['index'][t]
    trig = [m for m, b in enumerate(betas) if 1000 / b > 104]
    print(f"  table {t}: MCS whose beta lets 30 dB flat SINR underflow: {trig}")


# Control: patched EESM with logsumexp
class EESMPatched(EESM):
    def call(self, sinr, mcs_index, mcs_table_index=1, mcs_category=None, per_stream=False, **kw):
        sinr = sinr.to(self.dtype)
        nb = sinr.dim() - 4
        num_ut = sinr.shape[-2]
        from sionna.phy.utils import scalar_to_shaped_tensor, gather_from_batched_indices, expand_to_rank
        mcs_index = scalar_to_shaped_tensor(mcs_index, torch.int32, list(sinr.shape[:nb]) + [num_ut], device=self.device)
        mti = scalar_to_shaped_tensor(mcs_table_index, torch.int32, list(sinr.shape[:nb]) + [num_ut], device=self.device)
        sinr = sinr.permute(*range(nb), nb + 2, nb + 3, nb, nb + 1)
        axis = (-2, -1) if per_stream else (-3, -2, -1)
        n = (sinr > 0).to(self.dtype).sum(dim=axis)
        mcs_index = torch.clamp(mcs_index, min=0)
        beta = gather_from_batched_indices(self._beta_tensor, torch.stack([mti - 1, mcs_index], -1)).to(sinr.dtype)
        b1 = expand_to_rank(beta, sinr.dim(), axis=-1)
        x = torch.where(sinr > 0, -sinr / b1, torch.tensor(float('-inf'), device=self.device))
        lse = torch.logsumexp(x.flatten(-len(axis)), dim=-1)
        eff = -expand_to_rank(beta, lse.dim(), axis=-1) * (lse - torch.log(n))
        eff = torch.clamp(eff, self._sinr_eff_min, self._sinr_eff_max)
        return torch.where(n > 0, eff, torch.zeros_like(eff))


ep = EESMPatched(device=dev)
assert type(ep).call is not EESM.call
for db in [22, 25, 28]:
    print(f"  control patched EESM in {db} dB -> {lin_to_db(ep(flat_sinr(db), torch.tensor([0]), mcs_table_index=1)).item():.4f} dB")

# ---- End-to-end: PHYAbstraction output and OLLA decision
pa = PHYAbstraction(device=dev)
pa_fix = PHYAbstraction(sinr_effective_fun=ep, device=dev)
sinr = flat_sinr(25, n_sym=14, n_sc=48)
for name, p in [("orig", pa), ("patched", pa_fix)]:
    torch.manual_seed(0)
    nd, harq, se, tbler, bler = p(torch.tensor([0], device=dev), sinr=sinr, mcs_table_index=1, mcs_category=0)
    print(f"  PHYAbstraction[{name}] MCS0 table1 @25dB: sinr_eff={lin_to_db(se).item():.3f} dB, tbler={tbler.item():.3g}, harq={harq.item()}")

# OLLA: next MCS selected from that feedback, for several offset states
for table in (1, 2):
    for off in (0.0, 5.0, 10.0):
        res = []
        for fb_db in (25.0, 30.0):
            olla = OuterLoopLinkAdaptation(pa, num_ut=1, device=dev)
            olla._offset = torch.full((1,), off, device=dev)
            m = olla(torch.tensor([672], device=dev), harq_feedback=torch.tensor([-1], device=dev),
                     sinr_eff=db_to_lin(torch.tensor([fb_db])).to(dev), mcs_table_index=table)
            res.append(int(m.item()))
        print(f"  OLLA table {table}, offset {off:4.1f} dB: MCS from 25 dB feedback={res[0]}, from 30 dB feedback={res[1]}")

# ---- #10
print("== #10")
print("  beta table lengths:", {k: len(v) for k, v in eesm.beta_table['index'].items()})
print("  beta_tensor[1, 27:29] (table 2):", eesm.beta_tensor[1, 26:29].tolist())
out = eesm(flat_sinr(10), torch.tensor([28]), mcs_table_index=2)
print("  eesm(MCS 28, table 2):", out.tolist())
out = eesm(flat_sinr(10), torch.tensor([27]), mcs_table_index=2)
print("  eesm(MCS 27, table 2):", lin_to_db(out).tolist(), "dB")
# PHYAbstraction default path with MCS 28 / table 2
try:
    r = pa(torch.tensor([28], device=dev), sinr=flat_sinr(10), mcs_table_index=2, mcs_category=1)
    print("  PHYAbstraction(MCS28, table2, cat1) returned", [x.tolist() for x in r])
except Exception as e:
    print("  PHYAbstraction(MCS28, table2, cat1) raised:", type(e).__name__, e)
r = pa(torch.tensor([28], device=dev), sinr=flat_sinr(10), mcs_table_index=2, mcs_category=1, check_mcs_index_validity=False)
print("  PHYAbstraction(..., check=False) ->", [x.tolist() for x in r])
# ILLA with full SINR input and table 2: candidates include MCS 28 (num_mcs from table interp)
illa = InnerLoopLinkAdaptation(pa, device=dev)
print("  ILLA num_mcs:", pa.bler_table_interp.shape[2])
for db in (10, 20, 29):
    m = illa(sinr=flat_sinr(db, n_sym=14, n_sc=48), mcs_table_index=2, mcs_category=1)
    print(f"  ILLA(sinr {db} dB, table 2, cat 1) -> MCS {m.tolist()}")
# MCS decoder validity
from sionna.phy.nr.utils import MCSDecoderNR
try:
    MCSDecoderNR()(torch.tensor([28]), torch.tensor([2]), torch.tensor([1]), check_index_validity=True)
    print("  MCSDecoderNR accepts MCS 28 table 2")
except Exception as e:
    print("  MCSDecoderNR(MCS 28, table 2) raised:", type(e).__name__, e)
