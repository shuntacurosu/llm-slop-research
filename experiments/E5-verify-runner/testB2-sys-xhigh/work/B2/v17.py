"""id 17: unsorted CBS / SNR order from new_bler_table breaks RectBivariateSpline."""
import os, json, copy
from common import *
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
banner()
torch.manual_seed(0); np.random.seed(0)
from sionna.phy import config
config.seed = 0

sim_set = {"category": {0: {"index": {1: {"MCS": [5, 10, 15]}}}}}
def gen(name, snr, cbs, **kw):
    fn = os.path.join(HERE, name)
    if os.path.exists(fn): os.remove(fn)
    phy = PHYAbstraction(load_bler_tables_from=[])
    phy.new_bler_table(snr, cbs, sim_set, filename=fn, batch_size=20, max_mc_iter=3, verbose=False, **kw)
    t = PHYAbstraction.load_table(fn)
    for mcs, v in t["category"][0]["index"][1]["MCS"].items():
        print(f"  {name} MCS{mcs}: SNR_db={v['SNR_db']} CBS order={list(v['CBS'].keys())} BLER={ {k: [round(x,2) for x in b['BLER']] for k,b in v['CBS'].items()} }")
    return fn

def sort_table(src, dst):
    t = json.load(open(src))
    for cat in t["category"].values():
        for ti in cat["index"].values():
            for mcs, v in ti["MCS"].items():
                order = np.argsort(v["SNR_db"])
                v["SNR_db"] = [v["SNR_db"][i] for i in order]
                v["CBS"] = {k: {"BLER": [v["CBS"][k]["BLER"][i] for i in order]}
                            for k in sorted(v["CBS"], key=int)}
    json.dump(t, open(dst, "w"), indent=6)
    return dst

def use(fn, label):
    phy, exc, msgs = catch(lambda: PHYAbstraction(load_bler_tables_from=fn), f"PHYAbstraction(load={label})")
    if phy is None: return
    sinr_db = torch.tensor([0.0, 5.0, 10.0, 20.0])
    sinr = 10 ** (sinr_db / 10)
    for mcs in [5, 10, 15]:
        out = phy(torch.full((4,), mcs, dtype=torch.int32), sinr_eff=sinr,
                  num_allocated_re=torch.full((4,), 1000, dtype=torch.int32))
        print(f"   call MCS{mcs} @ SINR {sinr_db.tolist()} dB: bler={[round(x,3) for x in out[4].tolist()]} harq={out[1].tolist()}")
    illa = InnerLoopLinkAdaptation(phy, bler_target=0.1)
    print("   ILLA mcs @ SINR", sinr_db.tolist(), "dB:", illa(sinr_eff=sinr, num_allocated_re=torch.full((4,), 1000, dtype=torch.int32)).tolist())

print("=== (A) reported example, default early_stop=True: snr_dbs=[20,10,0], cb_sizes=[1024,24]")
fA = gen("t17_desc_es.json", [20, 10, 0], [1024, 24])
use(fA, "t17_desc_es")
print("=== (B) same, early_stop=False")
fB = gen("t17_desc_noes.json", [20, 10, 0], [1024, 24], early_stop=False)
use(fB, "t17_desc_noes")
print("=== (B-ctrl) same data as (B), sorted by CBS and SNR")
use(sort_table(fB, os.path.join(HERE, "t17_desc_noes_sorted.json")), "t17_desc_noes_sorted")
print("=== (C) only CBS unsorted: snr_dbs=[0,10,20], cb_sizes=[1024,24] (default early_stop)")
fC = gen("t17_cbs_unsorted.json", [0, 10, 20], [1024, 24])
use(fC, "t17_cbs_unsorted")
print("=== (C-ctrl) same data sorted")
use(sort_table(fC, os.path.join(HERE, "t17_cbs_sorted.json")), "t17_cbs_sorted")
print("=== (D) increasing order (generated): snr_dbs=[0,10,20], cb_sizes=[24,1024]")
fD = gen("t17_inc.json", [0, 10, 20], [24, 1024])
use(fD, "t17_inc")
