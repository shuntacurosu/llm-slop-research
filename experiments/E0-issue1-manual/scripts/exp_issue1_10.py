
import torch, numpy as np, traceback
from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction

num_ut, nf, ns = 4, 6, 2
def sched(bs, call_shape):
    try:
        s = PFSchedulerSUMIMO(num_ut, nf, ns, batch_size=bs)
    except Exception as e:
        return f"init {type(e).__name__}: {str(e)[:70]}"
    try:
        out = s(torch.rand(*call_shape, num_ut), torch.rand(*call_shape, ns, nf, num_ut))
        return f"OK out={tuple(out.shape)}"
    except Exception as e:
        return f"call {type(e).__name__}: {str(e)[:70]}"

phy = PHYAbstraction()
def olla(bs, call_shape):
    try:
        o = OuterLoopLinkAdaptation(phy, num_ut, batch_size=bs)
    except Exception as e:
        return f"init {type(e).__name__}: {str(e)[:70]}"
    try:
        m = o(num_allocated_re=torch.full((*call_shape, num_ut), 100), harq_feedback=torch.ones((*call_shape, num_ut), dtype=torch.int32))
        return f"OK out={tuple(m.shape)}"
    except Exception as e:
        return f"call {type(e).__name__}: {str(e)[:70]}"

cases = [("int 2", 2, (2,)), ("list [2,3]", [2,3], (2,3)), ("tuple (2,3)", (2,3), (2,3)),
         ("torch.Size([2,3])", torch.Size([2,3]), (2,3)), ("tuple (2,)", (2,), (2,)), ("np.int64(2)", np.int64(2), (2,))]
for name, bs, cs in cases:
    print(f"PFSchedulerSUMIMO batch_size={name:18s}: {sched(bs, cs)}")
for name, bs, cs in cases:
    print(f"OuterLoopLinkAdaptation batch_size={name:18s}: {olla(bs, cs)}")
