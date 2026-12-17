"""Finding 3: does the EESM underflow change user-visible results in the OLLA -> PHYAbstraction loop?
Compare original EESM vs patched (logsumexp) EESM, same seeds, same true SINR."""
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
EESMPatched.call = ns["EESM"].call  # patched call body, real EffectiveSINR subclass

dev = "cpu"
def run(eesm_cls, true_db, table, cat, num_slots=6, seed=1):
    config.seed = seed
    pa = PHYAbstraction(sinr_effective_fun=eesm_cls(device=dev), device=dev)
    olla = OuterLoopLinkAdaptation(pa, num_ut=1, batch_size=1, device=dev)
    sinr = torch.full((1, 14, 12, 1, 1), 10 ** (true_db / 10))
    harq = torch.tensor([[-1]]); se = torch.tensor([[0.0]])
    hist = []
    for t in range(num_slots):
        mcs = olla(torch.tensor([[168]]), harq, se, mcs_table_index=table, mcs_category=cat)
        nb, harq, se, tbler, bler = pa(mcs, sinr=sinr, mcs_table_index=table, mcs_category=cat)
        hist.append((mcs.item(), round(10 * math.log10(se.item()), 2), round(tbler.item(), 3), int(nb.item())))
    return hist

for table, cat in [(1, 1), (2, 1), (1, 0)]:
    for true_db in [22.5, 23.0, 23.5, 24.0, 25.0, 26.5, 27.5]:
        h0 = run(EESM, true_db, table, cat)
        h1 = run(EESMPatched, true_db, table, cat)
        if h0 != h1:
            print(f"[F3-loop] table{table} cat{cat} true {true_db} dB DIFFERS")
            print("    original (mcs, sinr_eff dB, tbler, bits):", h0)
            print("    patched  (mcs, sinr_eff dB, tbler, bits):", h1)
            print("    total decoded bits original/patched:", sum(x[3] for x in h0), sum(x[3] for x in h1))
        else:
            print(f"[F3-loop] table{table} cat{cat} true {true_db} dB identical; slot0 mcs/sinr_eff:", h0[0][:2], "last", h0[-1][:2])
