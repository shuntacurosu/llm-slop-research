"""id 15 補足: 有効な MCS (PDSCH table 3 MCS 0,1: coderate<1/5 でシミュレーション不可) で空プレースホルダが生じ、ファイルが読めなくなるか"""
import os, warnings, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import MCSDecoderNR
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
print("MCS validity (PDSCH table3 MCS0/1):", [tuple(float(x) for x in MCSDecoderNR()(m, 3, 1)) for m in (0, 1)])
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp15"); os.makedirs(OUT, exist_ok=True)
f = os.path.join(OUT, "d_pdsch_t3_low_mcs.json")
phy = PHYAbstraction()  # 既定の表から開始
new = phy.new_bler_table([0, 10, 20], [100, 500], {"category": {1: {"index": {3: {"MCS": [0, 1]}, 1: {"MCS": [10]}}}}},
                         filename=f, max_mc_iter=2, batch_size=10, verbose=False)
print("returned:", {ti: list(v["MCS"].keys()) for ti, v in new["category"][1]["index"].items()})
print("file:", {ti: list(v["MCS"].keys()) for ti, v in PHYAbstraction.load_table(f)["category"][1]["index"].items()})
try:
    PHYAbstraction(load_bler_tables_from=f); print("reload single file: OK")
except Exception as e:
    print("reload single file raised:", type(e).__name__, e)
default = [os.path.join(os.path.dirname(pa.__file__), "bler_tables", n) for n in
           ["PUSCH_table1.json", "PUSCH_table2.json", "PDSCH_table1.json", "PDSCH_table2.json", "PDSCH_table3.json", "PDSCH_table4.json"]]
try:
    PHYAbstraction(load_bler_tables_from=default + [f]); print("reload default+file: OK (table3 placeholder merged into existing table3)")
except Exception as e:
    print("reload default+file raised:", type(e).__name__, e)
try:
    phy.snr_db_interp_min_max_delta = (-5, 30.01, 0.2); print("grid setter on original (default-based) object: OK")
except Exception as e:
    print("grid setter raised:", type(e).__name__, e)
