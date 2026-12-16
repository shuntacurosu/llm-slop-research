"""Finding 6 (EESM float32 underflow -> 30 dB), Finding 13 (out-of-table MCS beta),
Finding 19 (EESM part: setter mutates state before validation)."""
import inspect, json, os, textwrap, warnings, torch
import sionna.sys.effective_sinr as es
from sionna.sys import EESM, PHYAbstraction, OuterLoopLinkAdaptation, InnerLoopLinkAdaptation
from sionna.phy import config

print("effective_sinr from:", es.__file__, "| default precision:", config.precision)
lin2db = lambda x: 10 * torch.log10(x)
here = os.path.dirname(os.path.abspath(__file__))

# ---------------- Finding 6 ----------------
print("== Finding 6")
def flat_sinr(db, n_ut=1, device=None):
    return torch.full((1, 2, 8, n_ut, 1), 10 ** (db / 10), device=device)

for prec in ("single", "double"):
    e = EESM(precision=prec)
    out = [round(lin2db(e(flat_sinr(db), torch.tensor([[0]]), 1).double()).item(), 2) for db in (21.0, 22.0, 22.5, 23.0, 25.0)]
    print(f"EESM({prec}) MCS0/table1 (beta={e.beta_tensor[0,0].item():.2f}), flat SINR 21/22/22.5/23/25 dB -> sinr_eff dB:", out)
# threshold: float32 exp underflow
x = torch.tensor([103.0, 103.9, 104.0, 104.5], dtype=torch.float32)
print("float32 exp(-x) for x=103,103.9,104,104.5:", torch.exp(-x).tolist())

# control: logsumexp version (patched copy of EESM.call)
src = textwrap.dedent(inspect.getsource(EESM.call))
old_a = "    sinr_exp = torch.where(sinr > 0, torch.exp(-sinr / beta_expand1), torch.tensor(0.0, device=self.device))\n"
new_a = "    sinr_exp = torch.where(sinr > 0, -sinr / beta_expand1, torch.tensor(float('-inf'), device=self.device))\n    _HITS.append(1)\n"
old_b = "    sinr_eff = torch.log(sinr_exp.sum(dim=axis) / num_used_res)\n"
new_b = "    sinr_eff = torch.logsumexp(sinr_exp, dim=axis) - torch.log(num_used_res)\n"
assert src.count(old_a) == 1 and src.count(old_b) == 1
ns = dict(vars(es)); ns["_HITS"] = []
exec(compile(src.replace(old_a, new_a).replace(old_b, new_b), "patched", "exec"), ns)
orig_call = EESM.call
EESM.call = ns["call"]
try:
    e = EESM(precision="single")
    out = [round(lin2db(e(flat_sinr(db), torch.tensor([[0]]), 1).double()).item(), 2) for db in (21.0, 22.0, 22.5, 23.0, 25.0)]
finally:
    EESM.call = orig_call
print("control (logsumexp, single): patch hits", len(ns["_HITS"]), "->", out)

# PHYAbstraction public output (single precision default)
phy = PHYAbstraction()
sinr = flat_sinr(23.0, n_ut=1, device=phy.device)
_, harq, se, tbler, bler = phy(torch.tensor([[0]], device=phy.device), sinr=sinr, mcs_table_index=1, mcs_category=1)
print(f"PHYAbstraction(single) MCS0, flat 23 dB: sinr_eff output = {lin2db(se.double()).item():.2f} dB, tbler={tbler.item():.3g}")

# OLLA loop (tutorial pattern: phy_abs sinr_eff fed back to OLLA)
def olla_loop(prec, db, num_ut=2000, slots=3, table=1):
    config.seed = 11
    phy = PHYAbstraction(precision=prec)
    olla = OuterLoopLinkAdaptation(phy, num_ut=num_ut, bler_target=0.1, precision=prec)
    dev = phy.device
    nre = torch.full((num_ut,), 2 * 8 * 1, dtype=torch.int32, device=dev)  # 16 REs (flat SINR)
    sinr = torch.full((2, 8, num_ut, 1), 10 ** (db / 10), device=dev)
    harq, fb = None, None
    rows = []
    for s in range(slots):
        mcs = olla(nre, harq_feedback=harq, sinr_eff=fb, mcs_table_index=table, mcs_category=1)
        _, harq, se, tbler, _ = phy(mcs, sinr=sinr, mcs_table_index=table, mcs_category=1)
        fb = torch.where(nre > 0, se, torch.zeros_like(se))
        rows.append((s, mcs.float().mean().item(), lin2db(se.double()).mean().item(), (harq == 0).float().mean().item()))
    return rows

for table, db in ((1, 23.0), (2, 23.0), (2, 25.0)):
    for prec in ("single", "double"):
        r = olla_loop(prec, db, table=table)
        print(f"OLLA loop table{table} {prec}, flat {db} dB: " + "; ".join(f"slot{s}: mean MCS {m:.1f}, fb {f:.1f} dB, NACK {100*n:.0f}%" for s, m, f, n in r))

# ---------------- Finding 13 ----------------
print("== Finding 13")
e = EESM()
print("beta_tensor shape", tuple(e.beta_tensor.shape), "; beta[1,28] (table2 MCS28) =", e.beta_tensor[1, 28].item(),
      "; beta[1,0] =", e.beta_tensor[1, 0].item(), "; beta[0,28] =", e.beta_tensor[0, 28].item())
s10 = flat_sinr(10.0)
print("eesm(sinr 10 dB, mcs=28, table=2) ->", e(s10, torch.tensor([[28]]), 2).item())
print("eesm(mcs=0, table=2) ->", e(s10, torch.tensor([[0]]), 2).item(), " | eesm(mcs=28, table=1) ->", e(s10, torch.tensor([[28]]), 1).item())
print("eesm(sinr 10 dB, mcs=29, table=1) ->", end=" ")
try:
    print(e(s10, torch.tensor([[29]]), 1).item())
except Exception as ex:  # noqa
    print(type(ex).__name__, str(ex)[:100])
print("eesm(sinr 10 dB, mcs=40, table=2) ->", end=" ")
try:
    print(e(s10, torch.tensor([[40]]), 2).item())
except Exception as ex:  # noqa
    print(type(ex).__name__, str(ex)[:100])
# ILLA with sinr input, table 2: does MCS 28 (NaN) get selected?
phy = PHYAbstraction()
illa = InnerLoopLinkAdaptation(phy)
for db in (10.0, 25.0, 35.0):
    m = illa(sinr=flat_sinr(db, n_ut=3, device=phy.device), mcs_table_index=2, mcs_category=1)
    print(f"ILLA(sinr {db} dB, table 2) -> MCS {m.flatten().tolist()}  (num_mcs = {phy.bler_table_interp.shape[2]})")
# PHYAbstraction with MCS 28 / table 2 (validity check on by default)
try:
    phy(torch.tensor([[28]], device=phy.device), sinr=flat_sinr(10.0, device=phy.device), mcs_table_index=2, mcs_category=1)
    print("PHYAbstraction MCS28/table2: no exception")
except Exception as ex:  # noqa
    print("PHYAbstraction MCS28/table2 ->", type(ex).__name__, str(ex)[:100])

# ---------------- Finding 19 (EESM part) ----------------
print("== Finding 19 (EESM)")
e = EESM()
beta_before = e.beta_tensor.clone()
try:
    e.beta_table_filenames = os.path.join(here, "typo.json")
except ValueError as ex:
    print("setter raised:", ex)
print("after failed setter: beta_table =", dict(e.beta_table), "; beta_table_filenames =", [os.path.basename(f) for f in e.beta_table_filenames])
try:
    e(s10, torch.tensor([[5]]), 1)
    print("next eesm call: OK")
except Exception as ex:  # noqa
    print("next eesm call ->", type(ex).__name__, ex)
# invalid beta (negative)
bad = os.path.join(here, "f19_bad_beta.json")
json.dump({"index": {"1": [-1.0, 2.0], "2": [1.0]}}, open(bad, "w"))
e = EESM()
try:
    e.beta_table_filenames = bad
except ValueError as ex:
    print("setter (negative beta) raised:", ex)
print("after failed setter: beta_table['index'][1] =", e.beta_table["index"][1], "; beta_tensor unchanged:", torch.equal(beta_before, e.beta_tensor))
print("next eesm call (MCS 5, table 1):", lin2db(e(s10, torch.tensor([[5]]), 1)).item(), "dB  (uses old beta_tensor)")
