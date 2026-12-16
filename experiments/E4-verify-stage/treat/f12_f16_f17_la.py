"""Finding 12 (ILLA/OLLA return -1 for (cat,table) without BLER tables),
Finding 16 (tuple batch_size), Finding 17 (OLLA.reset defaults)."""
import torch
import sionna.sys.link_adaptation as la
import sionna.sys.scheduling as sch
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation, PFSchedulerSUMIMO
from sionna.phy.nr.utils import MCSDecoderNR
from sionna.phy import config

print("link_adaptation from:", la.__file__, "| scheduling from:", sch.__file__)

# ---------------- Finding 12 ----------------
print("== Finding 12")
dec = MCSDecoderNR()
for tbl in (1, 2, 3, 4):
    try:
        m, r = dec(torch.tensor([5]), tbl, 0)
        print(f"MCSDecoderNR PUSCH(cat 0) table {tbl}, MCS 5 -> mod {m.tolist()}, rate {r.tolist()}")
    except Exception as ex:  # noqa
        print(f"MCSDecoderNR PUSCH table {tbl} ->", type(ex).__name__, str(ex)[:80])
phy = PHYAbstraction()
print("BLER tables available (cat -> tables):",
      {c: sorted(v["index"].keys()) for c, v in phy.bler_table["category"].items()})
illa = InnerLoopLinkAdaptation(phy)
se = torch.tensor([1.0, 10.0, 100.0]); nre = torch.tensor([100, 100, 0])
for cat, tbl in ((0, 1), (0, 3), (1, 3)):
    m = illa(sinr_eff=se, num_allocated_re=nre, mcs_table_index=tbl, mcs_category=cat)
    print(f"ILLA cat {cat} table {tbl}: MCS {m.tolist()} (3rd UT unscheduled)")
olla = OuterLoopLinkAdaptation(phy, num_ut=3)
m = olla(nre, mcs_table_index=3, mcs_category=0)
print("OLLA cat 0 table 3:", m.tolist())
try:
    phy(m, sinr_eff=se, num_allocated_re=nre, mcs_table_index=3, mcs_category=0)
    print("PHYAbstraction with that MCS: no exception")
except Exception as ex:  # noqa
    print("PHYAbstraction with that MCS ->", type(ex).__name__, str(ex)[:100])

# ---------------- Finding 16 ----------------
print("== Finding 16")
for bs in ((2, 3), torch.Size([2, 3]), [2, 3], 6):
    try:
        o = OuterLoopLinkAdaptation(phy, num_ut=4, batch_size=bs)
        out = o(torch.full((*([bs] if isinstance(bs, int) else list(bs)), 4), 10, dtype=torch.int32))
        print(f"OLLA batch_size={bs!r}: OK, output shape {tuple(out.shape)}")
    except Exception as ex:  # noqa
        print(f"OLLA batch_size={bs!r} ->", type(ex).__name__, str(ex)[:110])
for bs in ((2, 3), torch.Size([2, 3]), (), [2, 3], 6):
    try:
        s = PFSchedulerSUMIMO(4, 52, 14, batch_size=bs)
        shp = [bs] if isinstance(bs, int) else list(bs)
        out = s(torch.rand(*shp, 4), torch.rand(*shp, 14, 52, 4))
        print(f"PF batch_size={bs!r}: OK, output shape {tuple(out.shape)}")
    except Exception as ex:  # noqa
        print(f"PF batch_size={bs!r} ->", type(ex).__name__, str(ex)[:110])

# ---------------- Finding 17 ----------------
print("== Finding 17")
def first_mcs(o, nre=torch.tensor([200, 200])):
    return o(nre).tolist(), o.sinr_eff_db_last.tolist()
o = OuterLoopLinkAdaptation(phy, num_ut=2, sinr_eff_init=0.0)
print("constructed sinr_eff_init=0: sinr_eff_db_last", o.sinr_eff_db_last.tolist(), "-> first MCS", o(torch.tensor([200, 200])).tolist())
o.reset()
print("after reset():                 sinr_eff_db_last", o.sinr_eff_db_last.tolist(), "-> first MCS", o(torch.tensor([200, 200])).tolist())
o.reset(sinr_eff_init=0.0)
print("after reset(sinr_eff_init=0):  sinr_eff_db_last", o.sinr_eff_db_last.tolist(), "-> first MCS", o(torch.tensor([200, 200])).tolist())
o2 = OuterLoopLinkAdaptation(phy, num_ut=2)  # tutorial defaults
a = o2.sinr_eff_db_last.tolist(); o2.reset(); b = o2.sinr_eff_db_last.tolist()
print("tutorial pattern (defaults, reset()): before", a, "after", b)
try:
    OuterLoopLinkAdaptation(phy, num_ut=2, sinr_eff_init=0.0, sinr_eff_init_fill=0.0)
except ValueError as ex:
    print("__init__ fill=0 ->", ex)
o.reset(sinr_eff_init=0.0, sinr_eff_init_fill=0.0)
print("reset(0, fill=0): sinr_eff_db_last", o.sinr_eff_db_last.tolist())
seq = []
for s in range(3):
    seq.append(o(torch.tensor([200, 200])).tolist())
print("MCS over 3 slots without feedback:", seq, "| lowest available MCS (ILLA, cat0 tbl1):",
      illa(sinr_eff=torch.tensor([1e-6, 1e-6]), num_allocated_re=torch.tensor([200, 200])).tolist())
o.reset(sinr_eff_init=0.0, sinr_eff_init_fill=0.0)
o(torch.tensor([200, 200]))
m = o(torch.tensor([200, 200]), harq_feedback=torch.tensor([1, 1]), sinr_eff=torch.tensor([100.0, 100.0]))
print("after first feedback (20 dB): MCS", m.tolist())
