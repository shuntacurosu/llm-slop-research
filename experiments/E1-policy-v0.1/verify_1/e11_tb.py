
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy.utils import TransportBlock
dev = "cpu"
NR = TransportBlockNR(device=dev)
def finer_segmentation(modulation_order, target_coderate, num_coded_bits, **kw):
    # custom segmentation: twice as many code blocks of half size
    cb, n = NR(modulation_order, target_coderate, num_coded_bits)
    return cb // 2, n * 2
class FineSeg_NR(TransportBlockNR):
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        return finer_segmentation(modulation_order, target_coderate, num_coded_bits, **kw)
class FineSeg_Base(TransportBlock):
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        return finer_segmentation(modulation_order, target_coderate, num_coded_bits, **kw)
mod, rate, ncb = torch.tensor([6]), torch.tensor([0.6]), torch.tensor([30000])
print("direct call TransportBlockNR      (cb, num_cb):", [t.tolist() for t in NR(mod, rate, ncb)])
print("direct call FineSeg_NR (override) (cb, num_cb):", [t.tolist() for t in FineSeg_NR(device=dev)(mod, rate, ncb)])
mcs = torch.tensor([20, 20, 20, 20]); re = torch.tensor([5000, 5000, 5000, 5000])
se = 10 ** (torch.tensor([9.0, 10.0, 11.0, 12.0]) / 10)
def show(label, phy):
    nd, harq, s, tbler, bler = phy(mcs, sinr_eff=se, num_allocated_re=re, mcs_table_index=1, mcs_category=1)
    print(f"{label}: bler={[round(x,4) for x in bler.tolist()]} tbler={[round(x,4) for x in tbler.tolist()]}")
    return bler, tbler
b0, t0 = show("PHYAbstraction(default TransportBlockNR)           ", PHYAbstraction(device=dev))
p1 = PHYAbstraction(transport_block_fun=FineSeg_NR(device=dev), device=dev)
print("   FineSeg_NR: _transport_block_info is TransportBlockNR.transport_block_size:", getattr(p1._transport_block_info, "__func__", None) is TransportBlockNR.transport_block_size)
b1, t1 = show("PHYAbstraction(FineSeg_NR subclass, call override)", p1)
b2, t2 = show("PHYAbstraction(FineSeg_Base, same logic)          ", PHYAbstraction(transport_block_fun=FineSeg_Base(device=dev), device=dev))
p3 = PHYAbstraction(transport_block_fun=FineSeg_NR(device=dev), device=dev)
tbf = p3._transport_block_fun
def legacy(modulation_order, target_coderate, num_coded_bits, **tb_kwargs):
    cb_size, num_cb = tbf(modulation_order, target_coderate, num_coded_bits, **tb_kwargs)
    return num_cb * cb_size, cb_size, num_cb
p3._transport_block_info = legacy
b3, t3 = show("[control] FineSeg_NR with fast path removed        ", p3)
print("FineSeg_NR output identical to default:", bool(torch.equal(t1, t0) and torch.equal(b1, b0)),
      "| control identical to FineSeg_Base:", bool(torch.equal(t3, t2) and torch.equal(b3, b2)))
import warnings
with warnings.catch_warnings(record=True) as wl:
    warnings.simplefilter("always")
    PHYAbstraction(transport_block_fun=FineSeg_NR(device=dev), device=dev)
print("warnings emitted when constructing with FineSeg_NR:", [str(w.message)[:80] for w in wl if 'transport' in str(w.message).lower()])
