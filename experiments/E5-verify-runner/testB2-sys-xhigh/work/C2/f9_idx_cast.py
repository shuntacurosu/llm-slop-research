"""Finding 9: get_idx_from_grid casts to int32 before clamp."""
import sys, math, torch, warnings
warnings.filterwarnings("ignore")
import sionna.sys.phy_abstraction as pa_mod
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation, EESM
print("phy_abstraction from", pa_mod.__file__)
dev = sys.argv[1] if len(sys.argv) > 1 else "cpu"
if dev == "cuda": dev = "cuda:0"
print("device:", dev)

inf, nan = float("inf"), float("nan")
x = torch.tensor([inf, -inf, nan, 1e10, 3.0e9], device=dev)
print("raw float->int32 cast of [inf,-inf,nan,1e10,3e9]:", x.to(torch.int32).tolist())

phy = PHYAbstraction(device=dev)
print("snr grid len", len(phy._snr_dbs_interp), "min/max", phy._snr_dbs_interp[0], phy._snr_dbs_interp[-1])
v = torch.tensor([inf, nan, -inf, 30.0, 100.0, -50.0], device=dev)
print("get_idx_from_grid([inf,nan,-inf,30,100,-50] dB):", phy.get_idx_from_grid(v, "snr").tolist())

def run_all(tag):
    torch.manual_seed(0)
    phy.torch_rng.manual_seed(1) if hasattr(phy, "torch_rng") and phy.torch_rng is not None else None
    # get_bler for MCS 10 table 1 cat 0, CBS 1000
    for s in [inf, 1e6, 1e3]:
        b = phy.get_bler(10, 1, 0, 1000, torch.tensor([s], device=dev))
        print(f"[{tag}] get_bler(mcs10,t1,c0,cbs1000, sinr_eff={s:g}) = {b.tolist()}")
    # PHYAbstraction call with N users, all inf
    N = 1000
    for s in [inf, 1e6]:
        sinr_eff = torch.full((N,), s, device=dev)
        nre = torch.full((N,), 500, dtype=torch.int32, device=dev)
        mcs = torch.full((N,), 10, dtype=torch.int32, device=dev)
        nd, harq, se, tbler, bler = phy(mcs, sinr_eff=sinr_eff, num_allocated_re=nre)
        print(f"[{tag}] PHYAbs(mcs=10, sinr_eff={s:g}) N={N}: mean HARQ ACK={harq.float().mean().item():.3f}, "
              f"tbler={tbler[0].item():.4f}, bler={bler[0].item():.4f}, mean decoded bits={nd.float().mean().item():.1f}")
    illa = InnerLoopLinkAdaptation(phy)
    for s in [inf, 1e6, 1e3, nan]:
        m = illa(sinr_eff=torch.tensor([s], device=dev), num_allocated_re=torch.tensor([500], device=dev))
        print(f"[{tag}] ILLA(sinr_eff={s}) -> MCS {m.tolist()}")
    # OLLA with inf feedback
    olla = OuterLoopLinkAdaptation(phy, num_ut=1, batch_size=1) if False else None

run_all("orig")

# reachability: sinr path through EESM
sinr = torch.full((1, 14, 12, 1, 1), inf, device=dev)
eesm = EESM(device=dev)
print("EESM(sinr=inf all) ->", eesm(sinr, torch.tensor([[10]], device=dev)).tolist(), "(30 dB clamp = 1000)")
nd, harq, se, tbler, bler = phy(torch.tensor([[10]], device=dev), sinr=sinr)
print("PHYAbs(sinr=inf grid) -> sinr_eff", se.tolist(), "bler", bler.tolist(), "harq", harq.tolist())
sinr_nan = torch.full((1, 14, 12, 1, 1), nan, device=dev)
nd, harq, se, tbler, bler = phy(torch.tensor([[10]], device=dev), sinr=sinr_nan)
print("PHYAbs(sinr=nan grid) -> sinr_eff", se.tolist(), "bler", bler.tolist(), "harq", harq.tolist())

# control: patched get_idx_from_grid (clamp in float before cast)
orig = PHYAbstraction.get_idx_from_grid
def patched(self, val, which):
    if which == "snr":
        len_grid = len(self._snr_dbs_interp); mmd = self._snr_db_interp_min_max_delta
    else:
        len_grid = len(self._cbs_interp); mmd = self._cbs_interp_min_max_delta
    val = torch.as_tensor(val, dtype=self.dtype, device=self.device)
    f = torch.round((val - mmd[0]) / mmd[2])
    f = torch.nan_to_num(f, nan=0.0, posinf=len_grid - 1, neginf=0.0)
    f = torch.clamp(f, 0, len_grid - 1)
    patched.calls += 1
    return f.to(torch.int32)
patched.calls = 0
PHYAbstraction.get_idx_from_grid = patched
print("patched get_idx_from_grid([inf,nan,-inf,30,100,-50]):", phy.get_idx_from_grid(v, "snr").tolist())
run_all("patched")
print("patched call count:", patched.calls)
PHYAbstraction.get_idx_from_grid = orig
