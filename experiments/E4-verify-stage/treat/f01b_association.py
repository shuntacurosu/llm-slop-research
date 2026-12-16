"""Finding 1 (supplement): deterministic NLoS pathloss & nearest-site association."""
import math, torch
import sionna.sys.topology as topo
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy import config
from sionna.phy.channel.tr38901 import UMiScenario, PanelArray
print("topology from:", topo.__file__)
orig_wrap = topo._tr38901_wrap_vectors
def fixed_wrap(nr, isd, dtype, device):
    v = orig_wrap(nr, isd, dtype, device)
    if nr == 2: return torch.stack([v[:, 1], -v[:, 0]], -1)
    if nr == 1: return torch.stack([-v[:, 1], v[:, 0]], -1)
    return v
def run(wf, nr):
    topo._tr38901_wrap_vectors = wf
    config.seed = 1234
    t = gen_tr38901_multicell_topology("umi", 4, 3, 3.5e9, num_rings=nr, precision="double")
    topo._tr38901_wrap_vectors = orig_wrap
    return t
arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
    polarization_type="V", antenna_pattern="omni", carrier_frequency=3.5e9, precision="double")
for nr in (2, 1, 0):
    out = {}
    for name, wf in (("current", orig_wrap), ("fixed", fixed_wrap)):
        t = run(wf, nr)
        (ut_loc, bs_loc, uo, bo, uv, ins, los, bvl, sid, _, d2in) = t
        sc = UMiScenario(3.5e9, "low", arr(), arr(), "downlink", precision="double")
        sc.set_topology(ut_loc, bs_loc, uo, bo, uv, ins, los=False, bs_virtual_loc=bvl,
                        bs_site_ids=sid, distance_2d_in=d2in)
        out[name] = (sc.distance_2d.clone(), sc.basic_pathloss.clone(), ut_loc)
    d_c, pl_c, ut = out["current"]; d_f, pl_f, _ = out["fixed"]
    nut = ut.shape[1]; home = (torch.arange(nut) // 9).to(d_c.device)
    near_c = d_c[:, ::3, :].argmin(1); near_f = d_f[:, ::3, :].argmin(1)
    print(f"num_rings={nr}: nearest site == home site: current {(near_c==home).double().mean()*100:.1f}%, "
          f"fixed {(near_f==home).double().mean()*100:.1f}%")
    plc = pl_c[:, ::3, :]; plf = pl_f[:, ::3, :]
    pd = (plc - plf).abs()
    print(f"   NLoS basic_pathloss (los=False): links |diff|>=1 dB {(pd>=1).double().mean()*100:.1f}%, max {pd.max():.1f} dB; "
          f"strongest site differs {(plc.argmin(1)!=plf.argmin(1)).double().mean()*100:.1f}% of UTs")
