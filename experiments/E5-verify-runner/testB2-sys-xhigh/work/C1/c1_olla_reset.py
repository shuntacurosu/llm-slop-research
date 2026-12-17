"""C1: verify finding #8 (OuterLoopLinkAdaptation.reset defaults/validation)."""
import inspect

import torch

import sionna
import sionna.sys.link_adaptation as la
from sionna.sys import OuterLoopLinkAdaptation, PHYAbstraction

print("sionna from:", sionna.__file__)
print("OLLA from:", inspect.getsourcefile(OuterLoopLinkAdaptation))
print("__init__ signature:", inspect.signature(OuterLoopLinkAdaptation.__init__))
print("reset    signature:", inspect.signature(OuterLoopLinkAdaptation.reset))
torch.manual_seed(0)

NUM_UT = 4
phy = PHYAbstraction(device="cpu")
N_RE = torch.full([NUM_UT], 1000)


def first_mcs(o):
    """MCS selected in the first slot when no SINR/HARQ feedback is available
    (sinr_eff=None, harq_feedback=None): uses only sinr_eff_db_last."""
    return o(N_RE).tolist()


def state(o):
    return [round(v, 3) for v in o.sinr_eff_db_last.tolist()]


def run_all(tag):
    print(f"\n--- {tag} ---")
    fresh_def = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    print("fresh, defaults                     : sinr_eff_db_last", state(fresh_def),
          "MCS", first_mcs(fresh_def))

    o = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    o(N_RE, sinr_eff=torch.full([NUM_UT], 100.0))  # some history
    o.reset()
    print("reset() (E2E tutorial path)         : sinr_eff_db_last", state(o),
          "MCS", first_mcs(o))

    fresh0 = OuterLoopLinkAdaptation(phy, NUM_UT, sinr_eff_init=0.0, device="cpu")
    print("fresh, sinr_eff_init=0              : sinr_eff_db_last", state(fresh0),
          "MCS", first_mcs(fresh0))

    o = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    o.reset(sinr_eff_init=0.0)
    print("reset(sinr_eff_init=0.)             : sinr_eff_db_last", state(o),
          "MCS", first_mcs(o))

    mixed = torch.tensor([0.0, 2.0, 0.0, 4.0])
    fm = OuterLoopLinkAdaptation(phy, NUM_UT, sinr_eff_init=mixed, device="cpu")
    om = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    om.reset(sinr_eff_init=mixed)
    print("fresh, sinr_eff_init=[0,2,0,4]      : sinr_eff_db_last", state(fm),
          "MCS", first_mcs(fm))
    print("reset(sinr_eff_init=[0,2,0,4])      : sinr_eff_db_last", state(om),
          "MCS", first_mcs(om))

    o = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    try:
        o.reset(sinr_eff_init_fill=0)
        print("reset(sinr_eff_init_fill=0)         : sinr_eff_db_last", state(o),
              "MCS", first_mcs(o))
    except Exception as e:  # noqa: BLE001
        print("reset(sinr_eff_init_fill=0)         : raised", type(e).__name__, e)

    o = OuterLoopLinkAdaptation(phy, NUM_UT, device="cpu")
    try:
        o.reset(sinr_eff_init=0.0, sinr_eff_init_fill=0)
        print("reset(init=0, fill=0)               : sinr_eff_db_last", state(o),
              "MCS", first_mcs(o))
        # Does the -inf state persist with missing feedback and recover with feedback?
        print("   next slot, sinr_eff=None         : MCS", o(N_RE).tolist())
        print("   next slot, sinr_eff=10 (10 dB)   : MCS",
              o(N_RE, sinr_eff=torch.full([NUM_UT], 10.0)).tolist(),
              "sinr_eff_db_last", state(o))
    except Exception as e:  # noqa: BLE001
        print("reset(init=0, fill=0)               : raised", type(e).__name__, e)

    try:
        OuterLoopLinkAdaptation(phy, NUM_UT, sinr_eff_init_fill=0, device="cpu")
        print("ctor(sinr_eff_init_fill=0)          : accepted")
    except Exception as e:  # noqa: BLE001
        print("ctor(sinr_eff_init_fill=0)          : raised", type(e).__name__, e)

    # Reference: fresh object with sinr_eff_init_fill=0.1 explicitly (= -10 dB)
    f01 = OuterLoopLinkAdaptation(phy, NUM_UT, sinr_eff_init=0.0,
                                  sinr_eff_init_fill=0.1, device="cpu")
    print("fresh, init=0, fill=0.1 (reference) : sinr_eff_db_last", state(f01),
          "MCS", first_mcs(f01))


run_all("original code")

# ---------------- control: reset with default fill 1.0 and >0 check ----------
_orig_reset = OuterLoopLinkAdaptation.reset


def reset_patched(self, sinr_eff_init=1.0, sinr_eff_init_fill=1.0):
    if sinr_eff_init_fill <= 0:
        raise ValueError("PATCHED: 'sinr_eff_init_fill' must be positive")
    return _orig_reset(self, sinr_eff_init, sinr_eff_init_fill)


reset_patched.PATCH_MARKER = True
OuterLoopLinkAdaptation.reset = reset_patched
print("\npatch active:", getattr(OuterLoopLinkAdaptation.reset, "PATCH_MARKER", False),
      inspect.signature(OuterLoopLinkAdaptation.reset))
run_all("control: reset default fill=1.0 + positivity check")
OuterLoopLinkAdaptation.reset = _orig_reset
