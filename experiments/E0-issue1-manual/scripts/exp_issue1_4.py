
import warnings, os, json, sys, copy
warnings.simplefilter("ignore")
import torch
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
dev = "cpu"
d = sys.argv[1]
base = os.path.join(os.path.dirname(sionna.sys.__file__), "bler_tables")
pdsch1 = os.path.join(base, "PDSCH_table1.json")
alls = [os.path.join(base, f) for f in sorted(os.listdir(base))]

def tbler(phy, mcs, table, cat, sinr_db=10.0):
    mcs = torch.tensor([mcs]); re_ = torch.tensor([2000])
    s = torch.tensor([10 ** (sinr_db / 10)])
    return phy(mcs, sinr_eff=s, num_allocated_re=re_, mcs_table_index=table, mcs_category=cat)[3].item()

# --- (A) shape grows: start with PDSCH table1 only, then switch to all tables ---
phy = PHYAbstraction(load_bler_tables_from=pdsch1, device=dev)
print("(A) init PDSCH_table1 only: interp shape", tuple(phy.bler_table_interp.shape))
phy.bler_table_filenames = alls
print("(A) after setting all files: bler_table categories/tables =",
      {c: sorted(v['index'].keys()) for c, v in phy.bler_table['category'].items()},
      " interp shape", tuple(phy.bler_table_interp.shape))
for args in [(15, 1, 1), (15, 2, 1), (15, 1, 0)]:
    try:
        print(f"    tbler(mcs={args[0]}, table={args[1]}, cat={args[2]}) =", tbler(phy, *args))
    except Exception as e:
        print(f"    tbler(mcs={args[0]}, table={args[1]}, cat={args[2]}) raised {type(e).__name__}: {str(e)[:90]}")

# --- (B) same shape, different values: modified copy of all default tables ---
mod = []
for f in alls:
    t = json.load(open(f, encoding="utf-8"))
    for c in t["category"].values():
        for ti in c["index"].values():
            for m in ti["MCS"].values():
                m["SNR_db"] = [x + 10.0 for x in m["SNR_db"]]   # 10 dB 悪い表
    p = os.path.join(d, "mod_" + os.path.basename(f)); json.dump(t, open(p, "w", encoding="utf-8")); mod.append(p)
phy = PHYAbstraction(device=dev)
before = phy.bler_table_interp.clone(); tb0 = tbler(phy, 15, 1, 1)
phy.bler_table_filenames = mod
print("(B) swap to tables shifted by +10 dB: interp tensor unchanged =", torch.equal(before, phy.bler_table_interp),
      f"; tbler(mcs15, 10 dB) before={tb0:.4f} after={tbler(phy, 15, 1, 1):.4f}")
fresh = PHYAbstraction(load_bler_tables_from=mod, device=dev)
print(f"    fresh PHYAbstraction(mod tables): tbler(mcs15, 10 dB)={tbler(fresh, 15, 1, 1):.4f}")

# --- (C) new_bler_table merge ---
phy = PHYAbstraction(device=dev)
before = phy.bler_table_interp.clone()
n_cbs_before = len(phy.bler_table['category'][1]['index'][1]['MCS'][15]['CBS'])
phy.new_bler_table([-5.0, 0.0, 5.0, 10.0], [1000, 3000, 6000], {'category': {1: {'index': {1: {'MCS': [15]}}}}}, max_mc_iter=1, batch_size=10, verbose=False)
print("(C) after new_bler_table(MCS15): bler_table CBS", n_cbs_before, "->", len(phy.bler_table['category'][1]['index'][1]['MCS'][15]['CBS']),
      "; interp tensor unchanged =", torch.equal(before, phy.bler_table_interp))
