"""Finding 2: HexGrid UT drop is not uniform per unit area."""
import inspect, math, textwrap, torch
import sionna.sys.topology as topo
from sionna.sys import gen_hexgrid_topology
from sionna.phy import config
from sionna.phy.channel.tr38901 import UMiScenario, PanelArray

print("topology from:", topo.__file__)
orig_call = topo.HexGrid.call

# Control: weight alpha_half by sec^2(alpha) (exact for r_min=0, uncapped r_max):
# tan(alpha) uniform in [-tan(pi/6), tan(pi/6)]
src = textwrap.dedent(inspect.getsource(orig_call))
old = """    ) * (PI / 3) - PI / 6
"""
new = """    ) * 2.0 - 1.0
    alpha_half = torch.atan(alpha_half * math.tan(PI / 6))
    _PATCH_HITS.append(1)
"""
assert src.count(old) == 1
ns = dict(vars(topo)); ns["_PATCH_HITS"] = []
exec(compile(textwrap.indent(src.replace(old, new), ""), "patched_call", "exec"), ns)
patched_call = ns["call"]


def drop(patched, **kw):
    topo.HexGrid.call = patched_call if patched else orig_call
    try:
        config.seed = 7
        return gen_hexgrid_topology(precision="double", **kw)
    finally:
        topo.HexGrid.call = orig_call


def angular_stats(t, nps, isd):
    ut, bs = t[0], t[1]
    B, N, _ = ut.shape
    cell = torch.arange(N, device=ut.device) // (3 * nps)
    centre = bs[:, cell * 3, :2]
    d = ut[..., :2] - centre
    r = torch.linalg.norm(d, dim=-1)
    ang = torch.rad2deg(torch.atan2(d[..., 1], d[..., 0])) % 60.0  # 0=corner, 30=edge normal
    dev = (ang - 30.0).abs()  # 0 = edge-normal direction, 30 = corner direction
    ann = (r > 20) & (r < 0.9 * isd / 2)  # annulus fully inside the hexagon
    n_edge = ((dev < 5) & ann).sum().item()
    n_corner = ((dev > 25) & ann).sum().item()
    return n_edge, n_corner, r


arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
    polarization_type="V", antenna_pattern="omni", carrier_frequency=3.5e9, precision="double")

for label, kw in (
    ("UMi default", dict(batch_size=200, num_rings=1, num_ut_per_sector=50, scenario="umi")),
    ("UMi r_min~0, no height diff", dict(batch_size=200, num_rings=1, num_ut_per_sector=50,
        scenario="umi", min_bs_ut_dist=0.0, min_ut_height=10.0, max_ut_height=10.0)),
):
    isd = 200.0
    res = {}
    for patched in (False, True):
        before = len(ns["_PATCH_HITS"])
        t = drop(patched, **kw)
        hits = len(ns["_PATCH_HITS"]) - before
        ne, nc, r = angular_stats(t, 50, isd)
        res[patched] = (t, r)
        print(f"[{label}] {'control(patched)' if patched else 'current        '} patch hits={hits}: "
              f"annulus 20..90 m count edge-normal(+-5deg)={ne}, corner(+-5deg)={nc}, ratio={ne/nc:.3f}; "
              f"frac r>isd/2={100*(r>isd/2).double().mean():.2f}%, mean r={r.mean():.2f} m")
    # Analytic uniform reference for r>isd/2 fraction in a hexagon of inradius isd/2:
    # area outside inscribed circle / hexagon area
    R = isd / math.sqrt(3); hex_area = 1.5 * math.sqrt(3) * R**2
    print(f"   analytic uniform frac r>isd/2 = {100*(1 - math.pi*(isd/2)**2/hex_area):.2f}%")
    if label == "UMi default":
        out = {}
        for patched in (False, True):
            t, r = res[patched]
            sc = UMiScenario(3.5e9, "low", arr(), arr(), "downlink", precision="double")
            sc.set_topology(*t[:6], los=False, bs_virtual_loc=t[7])
            pl = sc.basic_pathloss  # [B, num_bs, num_ut]
            nut = t[0].shape[1]
            serv = (torch.arange(nut, device=pl.device) // 150) * 3
            plserv = pl[:, serv, torch.arange(nut, device=pl.device)]
            out[patched] = plserv.flatten()
            q = torch.quantile(plserv.flatten()[:200000].float(), torch.tensor([0.5, 0.95], device=pl.device))
            print(f"   serving-site NLoS basic pathloss ({'control' if patched else 'current'}): "
                  f"mean {plserv.mean():.2f} dB, median {q[0]:.2f} dB, 95th pct {q[1]:.2f} dB")
