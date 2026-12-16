"""Finding 4 (np.int64 CBS keys -> json TypeError, file truncated) and
Finding 7 (write_mode='a' drops other CBS curves of a re-simulated MCS)."""
import inspect, json, os, textwrap, numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
from sionna.phy import config

print("phy_abstraction from:", pa.__file__, "| numpy", np.__version__)
here = os.path.dirname(os.path.abspath(__file__))
SIM = {"category": {0: {"index": {1: {"MCS": [15]}}}}}
KW = dict(batch_size=20, max_mc_iter=2, early_stop=False, verbose=False)


def cbs_in_file(fn):
    t = PHYAbstraction.load_table(fn)
    return sorted(t["category"][0]["index"][1]["MCS"][15]["CBS"].keys())


# ---------------- Finding 4 ----------------
print("== Finding 4")
t4 = os.path.join(here, "f04_t.json")
phy = PHYAbstraction()
config.seed = 0
phy.new_bler_table([-5.0, 5.0, 15.0], [24, 100], SIM, filename=t4, write_mode="w", **KW)
size0 = os.path.getsize(t4)
print("existing file valid, CBS keys:", cbs_in_file(t4), "size", size0)
cb = np.arange(24, 1100, 1000)
print("cb_sizes:", cb, cb.dtype, "-> to_list element type:", type(pa.to_list(cb)[0]).__name__)
try:
    config.seed = 0
    phy.new_bler_table(np.linspace(-5, 25, 5), cb, SIM, filename=t4, write_mode="a", **KW)
    print("no exception")
except Exception as e:  # noqa
    print("EXCEPTION:", type(e).__name__, e)
try:
    print("file after:", cbs_in_file(t4))
except Exception as e:  # noqa
    print("file after exception: json load fails ->", type(e).__name__, str(e)[:80],
          "| size", os.path.getsize(t4), "(was", size0, ")")
    print("   tail of file:", repr(open(t4).read()[-60:]))

# Control: same call with Python int CBS -> no exception, file valid
t4c = os.path.join(here, "f04_t_control.json")
phy = PHYAbstraction()
config.seed = 0
phy.new_bler_table([-5.0, 5.0, 15.0], [24, 100], SIM, filename=t4c, write_mode="w", **KW)
config.seed = 0
phy.new_bler_table(np.linspace(-5, 25, 5), [int(c) for c in cb], SIM, filename=t4c, write_mode="a", **KW)
print("control (int(cbs)): file valid, CBS keys:", cbs_in_file(t4c))

# Without filename (docstring example exactly) -> works
phy = PHYAbstraction()
config.seed = 0
r = phy.new_bler_table(np.linspace(-5, 25, 5), np.arange(24, 8448, 4000), SIM, **KW)
print("docstring-style call without filename: OK, CBS keys", list(r["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))

# ---------------- Finding 7 ----------------
print("== Finding 7")
t7 = os.path.join(here, "f07_t.json")
snr = [-5.0, 0.0, 5.0, 10.0]
phy = PHYAbstraction()
config.seed = 0
phy.new_bler_table(snr, [24, 1000], SIM, filename=t7, write_mode="w", **KW)
print("t.json MCS15 CBS before:", cbs_in_file(t7))
phy = PHYAbstraction()
config.seed = 0
phy.new_bler_table(snr, [2000], SIM, filename=t7, write_mode="a", **KW)
print("t.json MCS15 CBS after write_mode='a', cb_sizes=[2000]:", cbs_in_file(t7))
print("internal bler_table MCS15 CBS after:", sorted(phy.bler_table["category"][0]["index"][1]["MCS"][15]["CBS"].keys()))

# Control: patched copy that keeps an existing entry when SNR grids match
orig = PHYAbstraction.new_bler_table
src = textwrap.dedent(inspect.getsource(orig))
import re
m = re.search(r"\n( *)if n_sims_mcs == 1:\n", src)
ind = m.group(1)
old = m.group(0)
new = ("\n" + ind + "_ex = new_table['category'][category]['index'][table_index]['MCS'].get(mcs)\n"
       + ind + "if n_sims_mcs == 1 and not (_ex is not None and list(_ex['SNR_db']) == list(snr_dbs)):\n"
       + ind + "    _HITS.append(1)\n")
assert src.count(old) == 1, src.count(old)
ns = dict(vars(pa)); ns["_HITS"] = []
exec(compile(src.replace(old, new), "patched", "exec"), ns)
t7c = os.path.join(here, "f07_t_control.json")
phy = PHYAbstraction()
config.seed = 0
phy.new_bler_table(snr, [24, 1000], SIM, filename=t7c, write_mode="w", **KW)
PHYAbstraction.new_bler_table = ns["new_bler_table"]
try:
    phy = PHYAbstraction()
    config.seed = 0
    phy.new_bler_table(snr, [2000], SIM, filename=t7c, write_mode="a", **KW)
finally:
    PHYAbstraction.new_bler_table = orig
print("control (merge when SNR grid equal): patch used:", ns["new_bler_table"] is not orig,
      "| t.json MCS15 CBS after:", cbs_in_file(t7c))
