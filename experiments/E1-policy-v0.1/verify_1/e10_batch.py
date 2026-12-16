
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction
dev = "cpu"
phy = PHYAbstraction(device=dev)
for bs in [None, 6, [2, 3], (2, 3), torch.Size([2, 3]), (6,)]:
    shape = [] if bs is None else ([bs] if isinstance(bs, int) else list(bs))
    # Scheduler
    try:
        s = PFSchedulerSUMIMO(4, 8, 2, batch_size=bs, device=dev)
        stage = "call"
        r = s(torch.rand(*shape, 4), torch.rand(*shape, 2, 8, 4))
        res = f"OK -> {tuple(r.shape)}"
    except Exception as e:
        res = f"{type(e).__name__} ({'constructor' if 's' not in dir() or stage != 'call' else 'call'}): {e}"
    stage = None
    # OLLA
    try:
        o = OuterLoopLinkAdaptation(phy, num_ut=4, batch_size=bs, device=dev)
        m = o(torch.full((*shape, 4), 100))
        res2 = f"OK -> {tuple(m.shape)}"
    except Exception as e:
        res2 = f"{type(e).__name__}: {e}"
    print(f"batch_size={bs!r}:\n   PFSchedulerSUMIMO: {res}\n   OuterLoopLinkAdaptation: {res2}")
    if 's' in dir(): del s
