
import torch, warnings
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation
torch.manual_seed(0)
dev = "cpu"
eesm = EESM(device=dev)
print("beta_tensor shape", tuple(eesm.beta_tensor.shape), "table2 idx27,28 =", eesm.beta_tensor[1,27].item(), eesm.beta_tensor[1,28].item())

# --- (1) EESM direct ---
sinr = torch.full([14, 12, 1, 1], 10.0)
for tbl, mcs in [(1,28),(2,27),(2,28)]:
    out = eesm(sinr, mcs_index=mcs, mcs_table_index=tbl)
    print(f"(1) EESM table={tbl} mcs={mcs} -> {out.tolist()}")

# --- (2) PHYAbstraction default (validity check ON), table2 mcs28 ---
phy = PHYAbstraction(device=dev)
print("bler_table_interp shape", tuple(phy.bler_table_interp.shape))
print("PDSCH table2 MCS keys in BLER table:", sorted(phy.bler_table['category'][0]['index'][2]['MCS'].keys()) if 'category' in phy.bler_table else '?')
try:
    r = phy(torch.tensor([28]), sinr=sinr, mcs_table_index=2)
    print("(2) PHYAbs check ON table2 mcs28 ->", [x.tolist() for x in r])
except Exception as e:
    print("(2) PHYAbs check ON table2 mcs28 raised:", type(e).__name__, str(e)[:200])

# --- (3) PHYAbstraction check OFF (as ILLA does), table2 mcs 26..28 ---
r = phy(torch.tensor([26,27,28]), sinr=sinr.expand(14,12,3,1).clone(), mcs_table_index=2, check_mcs_index_validity=False)
names = ["num_decoded_bits","harq_feedback","sinr_eff","tbler","bler"]
for n, x in zip(names, r):
    print(f"(3) check OFF mcs[26,27,28] {n}: {x.tolist()}")

# --- (4) ILLA with sinr input (EESM path), table 2: original vs beta[2][28] patched ---
def run_illa(phy_abs, levels):
    illa = InnerLoopLinkAdaptation(phy_abs, bler_target=0.1, device=dev)
    res = []
    for db in levels:
        s = torch.full([14, 12, 1, 1], 10**(db/10))
        m, low = illa(sinr=s, mcs_table_index=2, return_lowest_available_mcs=True)
        res.append((db, m.item(), low.item()))
    return res
levels = list(range(-10, 41, 2))
orig = run_illa(phy, levels)
phy2 = PHYAbstraction(device=dev)
# patch: give MCS28/table2 a finite positive beta so EESM does not produce NaN
phy2._eesm = None
import sionna.sys.phy_abstraction as pa
eesm_attr = [k for k,v in vars(phy2).items() if isinstance(v, EESM)]
print("EESM attr on PHYAbstraction:", eesm_attr)
for k in eesm_attr: pass
patched_eesm = getattr(phy2, eesm_attr[0]) if eesm_attr else None
if patched_eesm is not None:
    bt = patched_eesm.beta_tensor.clone(); bt[1,28] = 132.54
    patched_eesm._beta_tensor = bt
patched = run_illa(phy2, levels)
print("(4) ILLA table2 (SINR dB, mcs, lowest) original:", orig)
print("(4) identical to patched-beta run:", orig == patched)
print("(4) any selected mcs == 28:", any(m == 28 for _, m, _ in orig))
