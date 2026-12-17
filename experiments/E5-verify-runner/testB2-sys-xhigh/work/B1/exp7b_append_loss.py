"""id 7 補足: write_mode='a' で、既存ファイル中の「別カテゴリ」の表がテキストごと失われるか"""
import os, json, warnings
import numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exp7"); os.makedirs(OUT, exist_ok=True)
f = os.path.join(OUT, "t_a2.json")
phy = PHYAbstraction(load_bler_tables_from="")
phy.new_bler_table([0, 20], [50, 100], {"category": {0: {"index": {1: {"MCS": [10]}}}, 1: {"index": {1: {"MCS": [10]}}}}},
                   filename=f, max_mc_iter=2, batch_size=10, verbose=False)
t = PHYAbstraction.load_table(f)
print("before: categories", list(t["category"]), "size", os.path.getsize(f))
print("before: number of BLER arrays in text:", open(f).read().count('"BLER"'))
try:
    phy.new_bler_table(np.linspace(-5, 25, 5), np.array([24, 100]), {"category": {0: {"index": {1: {"MCS": [15]}}}}},
                       filename=f, write_mode="a", max_mc_iter=2, batch_size=10, verbose=False)
except Exception as e:
    print("append raised:", type(e).__name__, e)
raw = open(f).read()
print("after: size", len(raw))
print("after: categories visible in text:", [k for k in ('"0": {', '"1": {') if k in raw])
cnt = raw.count('"BLER"')
print("after: number of BLER arrays present in text:", cnt, "(before: 4 = 2 categories x 2 CBS)")
