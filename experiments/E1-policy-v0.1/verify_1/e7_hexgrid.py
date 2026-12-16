
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

from sionna.sys.topology import HexGrid
from sionna.sys import gen_hexgrid_topology
from sionna.phy.channel.utils import set_3gpp_scenario_parameters
dev = "cpu"
g = HexGrid(num_rings=1, isd=500.0, cell_height=25.0, device=dev)
for label, kw in [("claim params", dict(min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, min_ut_height=0.0, max_ut_height=22.5)),
                  ("control: max_bs_ut_dist=30 (r_max2>0)", dict(min_bs_ut_dist=10.0, max_bs_ut_dist=30.0, min_ut_height=0.0, max_ut_height=22.5)),
                  ("control: heights 5..22.5 (all feasible)", dict(min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, min_ut_height=5.0, max_ut_height=22.5))]:
    try:
        ut, mirror, wd = g(2, 5, **kw)
        zmax = max(abs(25.0 - kw['min_ut_height']), abs(25.0 - kw['max_ut_height']))
        print(f"HexGrid {label}: r_max2 = {kw['max_bs_ut_dist']**2 - zmax**2:.1f}; ut_loc NaN fraction = {float(torch.isnan(ut).any(-1).float().mean()):.3f}; wraparound_dist NaN = {float(torch.isnan(wd).float().mean()):.3f}")
        if not torch.isnan(ut).any():
            d3 = (ut[..., :] - g.cell_loc[None, :, None, None, :]).norm(dim=-1)
            print(f"   3D dist to own cell: min={float(d3.min()):.2f} max={float(d3.max()):.2f} (requested [{kw['min_bs_ut_dist']}, {kw['max_bs_ut_dist']}])")
    except Exception as e:
        print(f"HexGrid {label}: {type(e).__name__}: {e}")
try:
    p = set_3gpp_scenario_parameters("uma", None, None, None, None, None, None, None, None, device=dev)
    print("UMa defaults (min_bs_ut_dist, isd, bs_height, min_ut_h, max_ut_h, indoor_p, vmin, vmax):", [round(float(x), 2) for x in p])
except Exception as e:
    print("set_3gpp_scenario_parameters:", type(e).__name__, e)
t = gen_hexgrid_topology(batch_size=1, num_rings=1, num_ut_per_sector=4, scenario="uma", min_bs_ut_dist=10.0, max_bs_ut_dist=20.0, device=dev)
print(f"gen_hexgrid_topology('uma', min/max_bs_ut_dist=10/20): ut_loc NaN fraction = {float(torch.isnan(t[0]).any(-1).float().mean()):.3f}; no exception")
t = gen_hexgrid_topology(batch_size=1, num_rings=1, num_ut_per_sector=4, scenario="uma", device=dev)
print(f"gen_hexgrid_topology('uma', defaults): ut_loc NaN fraction = {float(torch.isnan(t[0]).any(-1).float().mean()):.3f}")
