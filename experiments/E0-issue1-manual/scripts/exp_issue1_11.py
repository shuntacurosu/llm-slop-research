
import torch, warnings
from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy.utils import TransportBlock

calls = {"nr_sub": 0, "plain": 0}

class MyTBNR(TransportBlockNR):           # TransportBlockNR を継承し call を上書き
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["nr_sub"] += 1
        cb, n = super().call(modulation_order, target_coderate, num_coded_bits, **kw)
        return cb, n * 0 + 1               # 例: 常に CB 1 個に制限する独自仕様

class MyTBPlain(TransportBlock):          # 抽象基底を直接継承（NR の実装を委譲）
    def __init__(self, **kw):
        super().__init__(**kw); self._nr = TransportBlockNR(**kw)
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["plain"] += 1
        cb, n = self._nr(modulation_order, target_coderate, num_coded_bits, **kw)
        return cb, n * 0 + 1

mcs = torch.tensor([20, 20])
re_ = torch.tensor([3000, 3000])
sinr_eff = torch.tensor([1e4, 1e4])     # 高 SINR → ACK
torch.manual_seed(0)
for name, tb in [("default TransportBlockNR", None), ("MyTBNR (NR継承, call上書き)", MyTBNR()), ("MyTBPlain (抽象基底継承)", MyTBPlain())]:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        phy = PHYAbstraction(transport_block_fun=tb) if tb is not None else PHYAbstraction()
        out = phy(mcs, sinr_eff=sinr_eff, num_allocated_re=re_, mcs_table_index=1)
    print(f"{name:30s} num_decoded_bits={out[0].tolist()} harq={out[1].tolist()} warnings={len(w)}")
print("override call counts:", calls)
