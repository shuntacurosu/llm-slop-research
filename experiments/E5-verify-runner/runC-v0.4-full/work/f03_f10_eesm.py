"""Finding 3 (EESM float32 underflow -> clamp to max) and Finding 10 (MCS past table end -> NaN)."""
import math, torch
from common import header
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation
from sionna.phy.utils import db_to_lin, lin_to_db
header(EESM, PHYAbstraction)
lin2db = lambda x: (10 * torch.log10(x)).item()

def eesm_ref(sinr_lin, beta):
    # float64 reference of the documented EESM formula, clamp to [-30, 30] dB
    s = torch.as_tensor(sinr_lin, dtype=torch.float64)
    v = -beta * (torch.logsumexp(-s / beta, dim=0) - math.log(s.numel()))
    return min(max(10 * math.log10(v.item()), -30.0), 30.0)

for dev in ["cpu", "cuda:0"]:
    eesm = EESM(device=dev)
    beta0 = eesm.beta_tensor[0, 0].item()
    print(f"--- device={dev}, beta(table1, MCS0)={beta0}")
    for sdb in [20.0, 22.0, 22.2, 22.5, 25.0, 28.0, 29.9]:
        sinr = torch.full((1, 4, 8, 1, 1), 10 ** (sdb / 10), device=dev)  # [batch, sym, sc, ut, stream]
        out = eesm(sinr, torch.tensor([[0]], device=dev), mcs_table_index=1)
        print(f"[F3] flat {sdb:5.1f} dB, MCS0 t1 -> EESM {lin2db(out):7.3f} dB   (float64 ref {eesm_ref(sinr.flatten().cpu(), beta0):7.3f} dB)")
    # threshold in float32
    for sdb in [22.0, 22.1, 22.2, 22.3]:
        x = torch.tensor(-(10 ** (sdb / 10)) / beta0, dtype=torch.float32, device=dev)
        print(f"   exp(-sinr/beta) float32 @ {sdb} dB: {torch.exp(x).item():.3e}")
    # Double precision control: no underflow
    eesm64 = EESM(precision="double", device=dev)
    sinr = torch.full((1, 4, 8, 1, 1), 10 ** (25 / 10), dtype=torch.float64, device=dev)
    print(f"[F3-control] double precision, 25 dB MCS0 -> {lin2db(eesm64(sinr, torch.tensor([[0]], device=dev))):.4f} dB")

# Control: patched logsumexp form (monkeypatch on a copy) restores 25 dB in float32
import sionna.sys.effective_sinr as es
src = open(es.__file__, encoding="utf-8").read()
old = """        sinr_exp = torch.where(sinr > 0, torch.exp(-sinr / beta_expand1), torch.tensor(0.0, device=self.device))

        # Log + average across resources
        sinr_eff = torch.log(sinr_exp.sum(dim=axis) / num_used_res)"""
new = """        _neg = torch.where(sinr > 0, -sinr / beta_expand1, torch.tensor(-float('inf'), device=self.device, dtype=sinr.dtype))
        sinr_eff = torch.logsumexp(_neg, dim=axis) - torch.log(num_used_res)"""
assert old in src
ns = {"__name__": "patched_es", "__file__": es.__file__}
exec(compile(src.replace(old, new), es.__file__ + "<patched>", "exec"), ns)
EP = ns["EESM"]
ep = EP(device="cpu")
for sdb in [22.0, 25.0, 28.0]:
    sinr = torch.full((1, 4, 8, 1, 1), 10 ** (sdb / 10))
    print(f"[F3-control] patched logsumexp float32, {sdb} dB MCS0 -> {lin2db(ep(sinr, torch.tensor([[0]]))):.4f} dB")

# Non-flat: one RE not underflowing -> correct; all underflow -> 30
eesm = EESM(device="cpu")
s = torch.full((1, 4, 8, 1, 1), 10 ** 2.5); s[0, 0, 0, 0, 0] = 10 ** 2.0
print(f"[F3] mixed (one RE @20 dB, rest 25 dB) -> {lin2db(eesm(s, torch.tensor([[0]]))):.3f} dB, ref {eesm_ref(s.flatten(), eesm.beta_tensor[0,0].item()):.3f}")

# Which (table, MCS) are affected: SINR threshold (float32 underflow) = beta*103.97 -> dB
bt = eesm.beta_tensor
print("[F3] betas table1 MCS0..5:", [round(v, 2) for v in bt[0, :6].tolist()])
thr = 10 * torch.log10(bt * 103.97)
aff = [(t + 1, m, round(thr[t, m].item(), 2)) for t in range(bt.shape[0]) for m in range(bt.shape[1]) if bt[t, m] > 0 and thr[t, m] < 30]
print("[F3] (table, MCS, underflow threshold dB) with threshold < 30 dB:", aff)

# Downstream through PHYAbstraction: BLER/TBLER/decoded bits for MCS0 at 25 dB vs 30 dB
pa = PHYAbstraction(device="cpu")
sinr = torch.full((1, 14, 12, 1, 1), 10 ** 2.5)
nb, harq, se, tb, bl = pa(torch.tensor([[0]]), sinr=sinr)
print(f"[F3] PHYAbstraction MCS0 flat 25 dB: sinr_eff={lin2db(se):.2f} dB tbler={tb.item():.3e} bler={bl.item():.3e}")
print(f"[F3] get_bler MCS0 @25dB={pa.get_bler(0,1,0,24,torch.tensor([10**2.5])).item():.3e} @30dB={pa.get_bler(0,1,0,24,torch.tensor([1e3])).item():.3e}")

# OLLA consumer: feedback 30 dB vs true 25 dB -> MCS chosen next slot, table 2
for t in [1, 2]:
    for fb_db in [25.0, 30.0]:
        olla = OuterLoopLinkAdaptation(pa, num_ut=1, device="cpu")
        mcs = olla(torch.tensor([168]), torch.tensor([-1]), torch.tensor([10 ** (fb_db / 10)]), mcs_table_index=t)
        # TBLER of chosen MCS at TRUE 25 dB
        _, _, _, tb, _ = pa(mcs, sinr_eff=torch.tensor([10 ** 2.5]), num_allocated_re=torch.tensor([168]), mcs_table_index=t)
        print(f"[F3] OLLA table{t}: feedback {fb_db} dB -> MCS {mcs.item()}, TBLER at true 25 dB = {tb.item():.3f}")

# ---------------- Finding 10 ----------------
eesm = EESM(device="cpu")
sinr = torch.full((1, 4, 8, 1, 1), 10.0)
print("[F10] beta_tensor shape", tuple(eesm.beta_tensor.shape), "beta[t2, 27..28] =", eesm.beta_tensor[1, 26:].tolist())
print("[F10] eesm(mcs=28, table=2) ->", eesm(sinr, torch.tensor([[28]]), mcs_table_index=2).item())
print("[F10] eesm(mcs=27, table=2) ->", eesm(sinr, torch.tensor([[27]]), mcs_table_index=2).item())
print("[F10] eesm(mcs=29, table=1) ->", end=" ")
try:
    print(eesm(sinr, torch.tensor([[29]]), mcs_table_index=1).item())
except Exception as e:
    print(type(e).__name__, str(e)[:120])
from sionna.phy.nr.utils import MCSDecoderNR
dec = MCSDecoderNR(device="cpu")
for cat in [0, 1]:
    try:
        print(f"[F10] MCSDecoderNR(28, table 2, category {cat}) ->", [v.item() for v in dec(torch.tensor([28]), torch.tensor([2]), torch.tensor([cat]), check_index_validity=True)])
    except Exception as e:
        print(f"[F10] MCSDecoderNR(28, table 2, category {cat}) raised", type(e).__name__, str(e)[:120])
# Through PHYAbstraction (default checks) with MCS 28 table 2
try:
    out = pa(torch.tensor([[28]]), sinr=sinr, mcs_table_index=2, mcs_category=1)
    print("[F10] PHYAbstraction(MCS28,t2) ->", [o.tolist() for o in out])
except Exception as e:
    print("[F10] PHYAbstraction(MCS28,t2) raised", type(e).__name__, str(e)[:150])
# ILLA with sinr input and table 2: does NaN for MCS 28 candidate change selection?
illa = InnerLoopLinkAdaptation(pa, device="cpu")
for sdb in [5.0, 15.0, 25.0, 29.0]:
    s = torch.full((1, 14, 12, 1, 1), 10 ** (sdb / 10))
    m = illa(sinr=s, mcs_table_index=2, mcs_category=1)
    print(f"[F10] ILLA(sinr={sdb} dB, table 2) -> MCS {m.item()}  (num_mcs tiled = {pa.bler_table_interp.shape[2]})")
