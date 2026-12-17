"""Finding 3: Monte-Carlo of OLLA -> PHYAbstraction loop, original vs patched EESM (logsumexp), B independent UTs.
Same seed for both; report mean decoded bits per UT over slots with standard error (paired difference)."""
import math, torch
from common import header
import sionna.sys.effective_sinr as es
from sionna.sys import EESM, PHYAbstraction, OuterLoopLinkAdaptation
from sionna.phy import config
header(EESM, PHYAbstraction, OuterLoopLinkAdaptation)
src = open(es.__file__, encoding="utf-8").read()
old = """        sinr_exp = torch.where(sinr > 0, torch.exp(-sinr / beta_expand1), torch.tensor(0.0, device=self.device))

        # Log + average across resources
        sinr_eff = torch.log(sinr_exp.sum(dim=axis) / num_used_res)"""
new = """        _neg = torch.where(sinr > 0, -sinr / beta_expand1, torch.tensor(-float('inf'), device=self.device, dtype=sinr.dtype))
        sinr_eff = torch.logsumexp(_neg, dim=axis) - torch.log(num_used_res)"""
assert old in src
ns = {"__name__": "patched_es", "__file__": es.__file__}
exec(compile(src.replace(old, new), es.__file__ + "<patched>", "exec"), ns)
class EESMPatched(EESM):
    pass
EESMPatched.call = ns["EESM"].call
dev = "cuda:0"
B, T = 4000, 20
def run(cls, true_db, table, cat, seed=10):
    config.seed = seed
    pa = PHYAbstraction(sinr_effective_fun=cls(device=dev), device=dev)
    olla = OuterLoopLinkAdaptation(pa, num_ut=1, batch_size=B, device=dev)
    sinr = torch.full((B, 14, 12, 1, 1), 10 ** (true_db / 10), device=dev)
    harq = torch.full((B, 1), -1, device=dev); se = torch.zeros(B, 1, device=dev)
    bits = torch.zeros(B, device=dev); nack = torch.zeros(B, device=dev); se0 = None
    for t in range(T):
        mcs = olla(torch.full((B, 1), 168, device=dev), harq, se, mcs_table_index=table, mcs_category=cat)
        nb, harq, se, tbler, bler = pa(mcs, sinr=sinr, mcs_table_index=table, mcs_category=cat)
        if t == 0: se0 = 10 * math.log10(se[0, 0].item())
        bits += nb[:, 0].float(); nack += (harq[:, 0] == 0).float()
    return bits.cpu(), nack.cpu(), se0
for table, cat in [(2, 1), (1, 1)]:
    for true_db in [22.5, 23.0, 23.5, 24.0]:
        b0, n0, s0 = run(EESM, true_db, table, cat)
        b1, n1, s1 = run(EESMPatched, true_db, table, cat)
        d = b0 - b1
        print(f"[F3-MC] table{table} cat{cat} true {true_db} dB, B={B} UTs x {T} slots: slot0 sinr_eff orig={s0:.2f} dB patched={s1:.2f} dB; "
              f"mean bits/UT orig={b0.mean():.1f}+-{b0.std()/math.sqrt(B):.1f} patched={b1.mean():.1f}+-{b1.std()/math.sqrt(B):.1f}; "
              f"diff={d.mean():.1f}+-{d.std()/math.sqrt(B):.1f} ({d.mean()/b1.mean()*100:+.2f}%); NACKs/UT orig={n0.mean():.3f} patched={n1.mean():.3f}")
