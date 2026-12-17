"""Finding 23: ILLA accepts sinr + num_allocated_re, then is_scheduled_in_slot raises."""
import torch, warnings, traceback
warnings.filterwarnings("ignore")
import sionna.sys.link_adaptation as la_mod
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
print("link_adaptation from", la_mod.__file__)
torch.manual_seed(0)
phy = PHYAbstraction(device="cpu")
illa = InnerLoopLinkAdaptation(phy)
sinr = 10 ** ((torch.rand(2, 14, 12, 3, 1) * 30 - 5) / 10)
n = torch.full((2, 3), 168, dtype=torch.int32)
se = torch.full((2, 3), 10.0)

def tryit(tag, **kw):
    try:
        m = illa(**kw)
        print(f"{tag}: OK -> {m.tolist()}")
        return m
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        print(f"{tag}: {type(e).__name__}: {e}  [raised at {tb.filename.split('src')[-1]}:{tb.lineno}]")

ref = tryit("sinr only", sinr=sinr)
tryit("sinr + num_allocated_re", sinr=sinr, num_allocated_re=n)
r2 = tryit("sinr + sinr_eff (no num_allocated_re)", sinr=sinr, sinr_eff=se)
print("  sinr+sinr_eff equals sinr-only?", ref is not None and r2 is not None and torch.equal(ref, r2)) if False else None
ref = illa(sinr=sinr)
r2 = illa(sinr=sinr, sinr_eff=se)
r3 = illa(sinr_eff=se, num_allocated_re=n)
print("  sinr+sinr_eff result == sinr-only result:", torch.equal(ref, r2), "; == sinr_eff-only result:", torch.equal(r3, r2))
tryit("sinr + sinr_eff + num_allocated_re", sinr=sinr, sinr_eff=se, num_allocated_re=n)
tryit("sinr_eff only", sinr_eff=se)

# PHYAbstraction direct: sinr + num_allocated_re accepted? (num_allocated_re silently overwritten)
try:
    out = phy(torch.full((2, 3), 5, dtype=torch.int32), sinr=sinr, num_allocated_re=torch.zeros((2, 3), dtype=torch.int32))
    print("PHYAbs(sinr + num_allocated_re=0): OK, harq =", out[1].tolist(), "(num_allocated_re=0 ignored)")
except Exception as e:
    print("PHYAbs(sinr+num_allocated_re):", type(e).__name__, e)

# Control: patched call passes only sinr to is_scheduled_in_slot when sinr is given
orig = la_mod.is_scheduled_in_slot
def patched(sinr=None, num_allocated_re=None):
    patched.calls += 1
    if sinr is not None:
        return orig(sinr=sinr)
    return orig(num_allocated_re=num_allocated_re)
patched.calls = 0
la_mod.is_scheduled_in_slot = patched
m = tryit("CONTROL sinr + num_allocated_re", sinr=sinr, num_allocated_re=n)
print("  control patched calls:", patched.calls, "; result == sinr-only:", m is not None and torch.equal(m, ref))
la_mod.is_scheduled_in_slot = orig
