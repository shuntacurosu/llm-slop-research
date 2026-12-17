"""C1: verify finding #5 (batch_size normalization in PFSchedulerSUMIMO and
OuterLoopLinkAdaptation)."""
import inspect
import typing

import numpy as np
import torch

import sionna
import sionna.sys.scheduling as sch
import sionna.sys.link_adaptation as la
from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction

print("sionna from:", sionna.__file__)
print("PFSchedulerSUMIMO from:", inspect.getsourcefile(PFSchedulerSUMIMO))
print("OuterLoopLinkAdaptation from:", inspect.getsourcefile(OuterLoopLinkAdaptation))
print("type hint PF  batch_size:",
      typing.get_type_hints(PFSchedulerSUMIMO.__init__)["batch_size"])
print("type hint OLLA batch_size:",
      typing.get_type_hints(OuterLoopLinkAdaptation.__init__)["batch_size"])
torch.manual_seed(0)

NUM_UT, NUM_RES, NUM_SYM = 4, 52, 14
x = torch.zeros(2, 3, 7)

cases = {
    "list [2,3] (tutorial style)": [2, 3],
    "int 2 (docstring example style)": 2,
    "tuple (2,3)": (2, 3),
    "torch.Size x.shape[:2]": x.shape[:2],
    "empty tuple ()": (),
    "np.int64(2)": np.int64(2),
    "0-d tensor torch.tensor(2)": torch.tensor(2),
}


def bshape(b):
    if isinstance(b, (list, tuple, torch.Size)):
        return [int(v) for v in b]
    return [int(b)]


def run_pf(label, b, cls=PFSchedulerSUMIMO):
    stage = "__init__"
    try:
        s = cls(NUM_UT, NUM_RES, NUM_SYM, batch_size=b, device="cpu")
        stage = "call"
        bs = bshape(b)
        r_last = torch.rand(*bs, NUM_UT)
        r_ach = torch.rand(*bs, NUM_SYM, NUM_RES, NUM_UT)
        out = s(r_last, r_ach)
        print(f"  PF  {label:34s}: OK, output shape {tuple(out.shape)}")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"  PF  {label:34s}: {stage} raised {type(e).__name__}: {e}")


phy = PHYAbstraction(device="cpu")


def run_olla(label, b, cls=OuterLoopLinkAdaptation):
    stage = "__init__"
    try:
        o = cls(phy, NUM_UT, batch_size=b, device="cpu")
        stage = "call"
        bs = bshape(b)
        n_re = torch.full(bs + [NUM_UT], 500)
        out = o(n_re, sinr_eff=torch.full(bs + [NUM_UT], 10.0))
        print(f"  OLLA {label:33s}: OK, output shape {tuple(out.shape)}")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"  OLLA {label:33s}: {stage} raised {type(e).__name__}: {e}")


print("\n=== original code ===")
orig_out = {}
for k, v in cases.items():
    orig_out[("pf", k)] = run_pf(k, v)
    orig_out[("olla", k)] = run_olla(k, v)

# ---------------- control: normalize batch_size before original __init__ ----
print("\n=== control: batch_size normalized (scalar -> [int], sequence -> list) ===")


def _norm(b):
    if b is None:
        return None
    if isinstance(b, (list, tuple, torch.Size)):
        return [int(v) for v in b]
    return [int(b)]


_pf_init = PFSchedulerSUMIMO.__init__
_olla_init = OuterLoopLinkAdaptation.__init__


def pf_init_patched(self, *a, batch_size=None, **kw):
    _pf_init(self, *a, batch_size=_norm(batch_size), **kw)


def olla_init_patched(self, *a, batch_size=None, **kw):
    _olla_init(self, *a, batch_size=_norm(batch_size), **kw)


pf_init_patched.PATCH_MARKER = True
olla_init_patched.PATCH_MARKER = True
PFSchedulerSUMIMO.__init__ = pf_init_patched
OuterLoopLinkAdaptation.__init__ = olla_init_patched
print("patch active:", getattr(PFSchedulerSUMIMO.__init__, "PATCH_MARKER", False),
      getattr(OuterLoopLinkAdaptation.__init__, "PATCH_MARKER", False))
for k, v in cases.items():
    run_pf(k, v)
    run_olla(k, v)
PFSchedulerSUMIMO.__init__ = _pf_init
OuterLoopLinkAdaptation.__init__ = _olla_init
