"""Verify #4 (new_bler_table not used by get_bler), #13 (np.int64 CBS keys -> json TypeError, file truncated),
#15 (append mode drops stored CBS curves of a re-simulated MCS). Small Monte-Carlo runs, CPU, seeded."""
import json
import os
import warnings
import numpy as np
import torch
import sionna.sys.phy_abstraction as PAmod
from sionna.phy import config
from sionna.sys import PHYAbstraction
from sionna.phy.utils import db_to_lin

config.device = "cpu"
config.seed = 11
print("phy_abstraction from:", PAmod.__file__)
here = os.path.dirname(os.path.abspath(__file__))
SNR = [0.0, 10.0, 20.0]
KW = dict(batch_size=20, max_mc_iter=2, verbose=False, early_stop=False)


def mk(**kw):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return PHYAbstraction(device="cpu", **kw)


# ------------------------------------------------------------------ #4
print("== #4 new_bler_table")
pa = mk()
C, T, M = 0, 1, 28  # missing in default tables and simulable (64QAM r=0.926)
sim = {"category": {C: {"index": {T: {"MCS": [M]}}}}}
print("  before: MCS28 in bler_table cat0/tab1?", M in pa.bler_table["category"][C]["index"][T]["MCS"],
      " get_bler(30 dB) =", pa.get_bler(M, T, C, 24, db_to_lin(torch.tensor([30.0]))).tolist())
pa.new_bler_table([10.0, 15.0, 20.0, 25.0, 30.0], [24, 100, 500], sim, **KW)
print("  after : MCS28 in bler_table?", M in pa.bler_table["category"][C]["index"][T]["MCS"],
      " BLER in table:", pa.bler_table["category"][C]["index"][T]["MCS"][M]["CBS"][24]["BLER"],
      " get_bler(30 dB) =", pa.get_bler(M, T, C, 24, db_to_lin(torch.tensor([30.0]))).tolist())
torch.manual_seed(0)
args = dict(sinr_eff=db_to_lin(torch.tensor([30.0, 30.0])), num_allocated_re=torch.tensor([24, 24]), mcs_table_index=T, mcs_category=C)
out = pa(torch.tensor([M, M]), **args)
print("  PHYAbstraction(MCS28,tab1,cat0, 30 dB): harq", out[1].tolist(), "tbler", out[3].tolist(), "bits", out[0].tolist())
from sionna.sys import InnerLoopLinkAdaptation
print("  ILLA(30 dB) ->", InnerLoopLinkAdaptation(pa, device="cpu")(**args).tolist())
pa._interpolate_bler()
out = pa(torch.tensor([M, M]), **args)
print("  control after _interpolate_bler(): get_bler", pa.get_bler(M, T, C, 24, db_to_lin(torch.tensor([30.0]))).tolist(),
      "harq", out[1].tolist(), "tbler", out[3].tolist(), " ILLA ->", InnerLoopLinkAdaptation(pa, device="cpu")(**args).tolist())

# ------------------------------------------------------------------ #13
print("== #13")
fA = os.path.join(here, "tmp_13_append.json")
pa = mk(load_bler_tables_from="")
pa.new_bler_table(SNR, [24], {"category": {0: {"index": {1: {"MCS": [10]}}}}}, filename=fA, write_mode="w", **KW)
before = open(fA).read()
print("  pre-existing file:", len(before), "chars, MCS keys:", list(json.loads(before)["category"]["0"]["index"]["1"]["MCS"].keys()))
cb_np = np.arange(24, 200, 100)  # as in the docstring example (np.arange)
print("  to_list(cb_sizes) element type:", type(list(cb_np)[0]).__name__)
try:
    pa.new_bler_table(SNR, cb_np, {"category": {0: {"index": {1: {"MCS": [12]}}}}}, filename=fA, write_mode="a", **KW)
    print("  numpy cb_sizes + filename: no error")
except Exception as ex:
    print("  numpy cb_sizes + filename raised:", type(ex).__name__, ex)
after = open(fA).read()
print("  file after:", len(after), "chars; tail:", repr(after[-60:]))
try:
    json.loads(after)
    print("  file is valid JSON")
except Exception as ex:
    print("  file is NOT valid JSON:", type(ex).__name__)
try:
    PHYAbstraction.load_table(fA)
except Exception as ex:
    print("  load_table on it raised:", type(ex).__name__)
print("  in-memory pa.bler_table categories after abort:", list(pa.bler_table["category"].keys()))
# control: same call with python ints
fB = os.path.join(here, "tmp_13_append_ctrl.json")
open(fB, "w").write(before)
pa = mk(load_bler_tables_from="")
pa.new_bler_table(SNR, [int(x) for x in cb_np], {"category": {0: {"index": {1: {"MCS": [12]}}}}}, filename=fB, write_mode="a", **KW)
tb = PHYAbstraction.load_table(fB)
print("  control (python ints): MCS keys in file:", sorted(tb["category"][0]["index"][1]["MCS"].keys()),
      "CBS of MCS12:", sorted(tb["category"][0]["index"][1]["MCS"][12]["CBS"].keys()))
# docstring example: numpy cb_sizes without filename
pa = mk(load_bler_tables_from="")
t = pa.new_bler_table(np.linspace(-5, 25, 3), np.arange(24, 200, 100), {"category": {0: {"index": {1: {"MCS": [15]}}}}}, **KW)
print("  docstring-style call without filename: ok, CBS keys", list(t["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))

# ------------------------------------------------------------------ #15
print("== #15")
fC = os.path.join(here, "tmp_15.json")
pa = mk(load_bler_tables_from="")
pa.new_bler_table(SNR, [24, 100], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=fC, write_mode="w", **KW)
print("  run1 file MCS15 CBS:", sorted(PHYAbstraction.load_table(fC)["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
pa.new_bler_table(SNR, [200, 300], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=fC, write_mode="a", **KW)
print("  run2 (append, same SNR grid, CBS [200, 300]) file MCS15 CBS:",
      sorted(PHYAbstraction.load_table(fC)["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
print("  in-memory bler_table MCS15 CBS:", sorted(pa.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
# control: append a different MCS -> earlier MCS curves survive
fD = os.path.join(here, "tmp_15_ctrl.json")
pa = mk(load_bler_tables_from="")
pa.new_bler_table(SNR, [24, 100], {"category": {0: {"index": {1: {"MCS": [15]}}}}}, filename=fD, write_mode="w", **KW)
pa.new_bler_table(SNR, [200, 300], {"category": {0: {"index": {1: {"MCS": [16]}}}}}, filename=fD, write_mode="a", **KW)
td = PHYAbstraction.load_table(fD)["category"][0]["index"][1]["MCS"]
print("  control (append other MCS): file MCS15 CBS", sorted(td[15]["CBS"].keys()), "MCS16 CBS", sorted(td[16]["CBS"].keys()))
# A fresh PHYAbstraction loading the file: which CBS curves does it see for MCS 15?
pa3 = mk(load_bler_tables_from=fC)
print("  reload of run2 file: MCS15 CBS", sorted(pa3.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))
