"""Finding 10: TransportBlockNR subclass with overridden call is bypassed."""
import torch, warnings
warnings.filterwarnings("ignore")
import sionna.sys.phy_abstraction as pa_mod
from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy.utils import TransportBlock
print("phy_abstraction from", pa_mod.__file__)
dev = "cpu"

calls = {"MyTBNR": 0, "MyTBBase": 0}
class MyTBNR(TransportBlockNR):
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["MyTBNR"] += 1
        s = torch.as_tensor(num_coded_bits).shape
        return (torch.full(s, 24, dtype=torch.int32), torch.full(s, 1, dtype=torch.int32))

class MyTBBase(TransportBlock):
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["MyTBBase"] += 1
        s = torch.as_tensor(num_coded_bits).shape
        return (torch.full(s, 24, dtype=torch.int32), torch.full(s, 1, dtype=torch.int32))

mcs = torch.tensor([14, 14], dtype=torch.int32)
sinr_eff = torch.tensor([10 ** (8.0 / 10)] * 2)  # 8 dB
nre = torch.tensor([2000, 2000], dtype=torch.int32)

def run(tbf, tag):
    phy = PHYAbstraction(transport_block_fun=tbf, device=dev)
    phy.torch_rng.manual_seed(0)
    nd, harq, se, tbler, bler = phy(mcs, sinr_eff=sinr_eff, num_allocated_re=nre)
    print(f"[{tag}] num_decoded_bits={nd.tolist()} tbler={[round(x,4) for x in tbler.tolist()]} bler={[round(x,4) for x in bler.tolist()]}")
    return phy

print("direct MyTBNR()(4,0.5,4800):", MyTBNR()(4, 0.5, 4800))
run(TransportBlockNR(), "TransportBlockNR (reference)")
run(MyTBNR(), "MyTBNR(TransportBlockNR subclass, call->cbs24,ncb1)")
print("MyTBNR.call invoked by PHYAbstraction?", calls)
run(MyTBBase(), "MyTBBase(TransportBlock subclass, call->cbs24,ncb1)")
print("calls:", calls)

# Control: patch the routing so that only exact TransportBlockNR uses transport_block_size
orig_init = PHYAbstraction.__init__
def patched_init(self, *a, **k):
    orig_init(self, *a, **k)
    tbf = self._transport_block_fun
    if type(tbf) is not TransportBlockNR:
        def _info(mo, tc, ncb, **kw):
            cb, n = tbf(mo, tc, ncb, **kw)
            return n * cb, cb, n
        self._transport_block_info = _info
        patched_init.applied += 1
patched_init.applied = 0
PHYAbstraction.__init__ = patched_init
calls["MyTBNR"] = 0
run(MyTBNR(), "PATCHED MyTBNR")
print("patch applied:", patched_init.applied, "MyTBNR.call invoked:", calls["MyTBNR"])
run(TransportBlockNR(), "PATCHED TransportBlockNR (unchanged path)")
PHYAbstraction.__init__ = orig_init
