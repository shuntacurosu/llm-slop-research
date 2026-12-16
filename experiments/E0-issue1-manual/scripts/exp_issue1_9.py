
import os, json, sys, numpy as np
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
d = sys.argv[1]
kw = dict(max_mc_iter=1, batch_size=10, verbose=False)
snr = [-5.0, 25.0]
def cbs_in_file(fn):
    t = json.load(open(fn, encoding="utf-8"))
    return {m: sorted(v["CBS"].keys()) for m, v in t["category"]["0"]["index"]["1"]["MCS"].items()}

f = os.path.join(d, "append.json")
if os.path.exists(f): os.remove(f)
phy = PHYAbstraction()
phy.new_bler_table(snr, [24], {'category': {0: {'index': {1: {'MCS': [15, 16]}}}}}, filename=f, **kw)
print("(1) 初回 MCS15,16 x CBS24            :", cbs_in_file(f))
phy.new_bler_table(snr, [1024], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, filename=f, write_mode="a", **kw)
print("(2) 追記 MCS15 x CBS1024（同じ SNR） :", cbs_in_file(f))
phy.new_bler_table(snr, [2024], {'category': {0: {'index': {1: {'MCS': [17]}}}}}, filename=f, write_mode="a", **kw)
print("(3) 追記 MCS17 x CBS2024（新規 MCS）  :", cbs_in_file(f))

