"""Finding 18 (supplement): SINR where BLER is in (0,1) so num_cb matters."""
import torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy.utils import TransportBlock
from sionna.phy import config
print("phy_abstraction from:", pa.__file__)
class MyTB(TransportBlockNR):
    calls = 0
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        MyTB.calls += 1
        cb, ncb = super().call(modulation_order, target_coderate, num_coded_bits, **kw)
        return cb * ncb, torch.ones_like(ncb)   # custom: one code block
class MyTBPlain(TransportBlock):   # documented extension point, same logic
    def __init__(self): super().__init__(); self.inner = MyTB()
    def call(self, *a, **k): return self.inner.call(*a, **k)
mcs = torch.tensor([20]); nre = torch.tensor([3000])
for db in (12.0, 12.5, 13.0, 13.5, 14.0):
    se = torch.tensor([10 ** (db / 10)])
    row = []
    for name, tb in (("NR", TransportBlockNR()), ("MyTB(NR subclass)", MyTB()), ("control MyTBPlain", MyTBPlain())):
        config.seed = 0
        phy = PHYAbstraction(transport_block_fun=tb)
        MyTB.calls = 0
        nd, harq, _, tbler, bler = phy(mcs, sinr_eff=se, num_allocated_re=nre, mcs_table_index=1, mcs_category=1)
        row.append(f"{name}: call x{MyTB.calls} bler={bler.item():.3f} tbler={tbler.item():.3f}")
    print(f"{db} dB | " + " | ".join(row))
