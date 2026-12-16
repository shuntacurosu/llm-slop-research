"""Finding 15 (missing 'No BLER table found' warning), 18 (TransportBlockNR subclass call ignored),
19 (PHYAbstraction setter mutates before validation), 21 (logging.basicConfig no-op)."""
import inspect, json, logging, os, textwrap, warnings, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy import config

print("phy_abstraction from:", pa.__file__)
here = os.path.dirname(os.path.abspath(__file__))

# ---------------- Finding 15 ----------------
print("== Finding 15")
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    phy = PHYAbstraction(load_bler_tables_from=os.path.join(here, "typo.json"))
msgs = [str(x.message)[:70] for x in w]
print("warnings:", msgs)
print("'No BLER table found' emitted:", any("No BLER table found" in m for m in msgs))
print("bler_table:", dict(phy.bler_table), "| bler_table == {}:", phy.bler_table == {})
print("bler_table_interp shape:", tuple(phy.bler_table_interp.shape))
try:
    InnerLoopLinkAdaptation(phy)(sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([100]))
    print("ILLA: no exception")
except Exception as ex:  # noqa
    print("ILLA ->", type(ex).__name__, str(ex)[:120])
try:
    phy.get_bler(10, 1, 0, 500, torch.tensor([10.0]))
    print("get_bler: no exception")
except Exception as ex:  # noqa
    print("get_bler ->", type(ex).__name__, str(ex)[:120])
try:
    phy(torch.tensor([10]), sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([100]))
    print("call: no exception")
except Exception as ex:  # noqa
    print("call ->", type(ex).__name__, str(ex)[:120])
# Control: condition `not self._bler_table['category']`
fset = PHYAbstraction.bler_table_filenames.fset
src = textwrap.dedent(inspect.getsource(fset))
src = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("@")) + "\n"
old = "if self._bler_table == {}:"
assert src.count(old) == 1
ns = dict(vars(pa))
exec(compile(src.replace(old, "if not self._bler_table['category']:"), "patched", "exec"), ns)
orig_prop = PHYAbstraction.bler_table_filenames
PHYAbstraction.bler_table_filenames = property(orig_prop.fget, ns["bler_table_filenames"])
try:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        PHYAbstraction(load_bler_tables_from=os.path.join(here, "typo.json"))
finally:
    PHYAbstraction.bler_table_filenames = orig_prop
print("control: 'No BLER table found' emitted:", any("No BLER table found" in str(x.message) for x in w))

# ---------------- Finding 18 ----------------
print("== Finding 18")
class MyTB(TransportBlockNR):
    calls = 0
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        MyTB.calls += 1
        cb, ncb = super().call(modulation_order, target_coderate, num_coded_bits, **kw)
        # custom segmentation: force a single code block of the TB size
        return cb * ncb, torch.ones_like(ncb)

mcs = torch.tensor([20, 20]); se = torch.tensor([10 ** 1.5, 10 ** 1.5]); nre = torch.tensor([3000, 3000])
for name, tb in (("TransportBlockNR()", TransportBlockNR()), ("MyTB()", MyTB())):
    config.seed = 0
    phy = PHYAbstraction(transport_block_fun=tb)
    MyTB.calls = 0
    nd, harq, _, tbler, bler = phy(mcs, sinr_eff=se, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
    print(f"{name}: MyTB.call invoked {MyTB.calls}x; tbler={tbler.tolist()}, bler={bler.tolist()}")
print("direct MyTB()(6, 0.7, 18000) ->", [t.tolist() for t in MyTB()(6, 0.7, 18000)],
      " TransportBlockNR ->", [t.tolist() for t in TransportBlockNR()(6, 0.7, 18000)])
# Control: wrap MyTB in a plain callable (not an instance of TransportBlockNR) -> fallback path uses MyTB.call
class Wrapper:
    def __init__(self, tb): self.tb = tb
    def __call__(self, *a, **k): return self.tb(*a, **k)
from sionna.phy.utils import TransportBlock
class MyTBPlain(TransportBlock):
    def __init__(self): super().__init__(); self.inner = MyTB()
    def call(self, *a, **k): return self.inner.call(*a, **k)
config.seed = 0
phy = PHYAbstraction(transport_block_fun=MyTBPlain())
MyTB.calls = 0
nd, harq, _, tbler, bler = phy(mcs, sinr_eff=se, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
print(f"control (same logic as TransportBlock subclass): MyTB.call invoked {MyTB.calls}x; tbler={tbler.tolist()}, bler={bler.tolist()}")

# ---------------- Finding 19 (PHYAbstraction part) ----------------
print("== Finding 19 (PHYAbstraction)")
phy = PHYAbstraction()
interp_before = phy.bler_table_interp.clone()
bad = os.path.join(here, "f19_bad_bler.json")
json.dump({"category": {"0": {"index": {"0": {"MCS": {}}}}}}, open(bad, "w"))   # table index 0 -> invalid
try:
    phy.bler_table_filenames = bad
except ValueError as ex:
    print("setter raised:", ex)
print("after failed setter: bler_table categories:", list(phy.bler_table["category"].keys()),
      "| filenames:", [os.path.basename(f) for f in phy.bler_table_filenames],
      "| interp unchanged:", torch.equal(interp_before, phy.bler_table_interp))
try:
    print("next call tbler:", phy(torch.tensor([10]), sinr_eff=torch.tensor([10.0]), num_allocated_re=torch.tensor([100]))[3].tolist())
except Exception as ex:  # noqa
    print("next call ->", type(ex).__name__, ex)
try:
    phy.snr_db_interp_min_max_delta = phy.snr_db_interp_min_max_delta  # triggers re-interpolation from broken table
    print("re-interpolation after failed setter: OK, interp shape", tuple(phy.bler_table_interp.shape))
except Exception as ex:  # noqa
    print("re-interpolation after failed setter ->", type(ex).__name__, str(ex)[:100])

# ---------------- Finding 21 ----------------
print("== Finding 21")
root = logging.getLogger()
print("root handlers before:", root.handlers, "level:", logging.getLevelName(root.level))
a, b = os.path.join(here, "f21_a.log"), os.path.join(here, "f21_b.log")
for f in (a, b):
    if os.path.exists(f):
        os.remove(f)
phy = PHYAbstraction()
empty = {"category": {0: {"index": {1: {"MCS": [0, 1]}}}}}   # MCS 0..2 invalid for PUSCH tbl1? decoder decides; fast
for f in (a, b):
    phy.new_bler_table([0.0], [24], {"category": {0: {"index": {1: {"MCS": []}}}}}, filename_log=f, verbose=False)
logging.shutdown() if False else None
for h in root.handlers:
    h.flush()
print("a.log exists:", os.path.exists(a), "| b.log exists:", os.path.exists(b))
if os.path.exists(a):
    txt = open(a).read()
    print("a.log lines:", txt.count("\n"), "| 'BLER simulations started' count in a.log:", txt.count("BLER simulations started"))
print("root handlers after:", root.handlers, "level:", logging.getLevelName(root.level))
