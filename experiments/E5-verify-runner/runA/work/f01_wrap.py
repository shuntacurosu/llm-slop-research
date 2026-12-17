"""Verify #1: TR38.901 wraparound vectors vs site lattice."""
import math
import torch
import sionna.sys.topology as T
from sionna.phy import config
from sionna.sys import gen_tr38901_multicell_topology

print("topology from:", T.__file__)
config.device = "cpu"
dt = torch.float64
isd = 1.0
S3 = math.sqrt(3.0)
a1 = torch.tensor([1.0, 0.0], dtype=dt)
a2 = torch.tensor([0.5, S3 / 2], dtype=dt)
A = torch.stack([a1, a2], 1)  # columns


def lattice_coords(v):
    return torch.linalg.solve(A, v.T).T


def fixed_vectors(num_rings):
    # claim's proposal: i*a1 + j*a2 rotated in 60-degree steps
    base = {1: 2 * a1 + a2, 2: 3 * a1 + 2 * a2}[num_rings]
    out = [torch.zeros(2, dtype=dt)]
    for k in range(6):
        c, s = math.cos(k * math.pi / 3), math.sin(k * math.pi / 3)
        R = torch.tensor([[c, -s], [s, c]], dtype=dt)
        out.append(R @ base)
    return torch.stack(out)


def ring_points(R):
    pts = []
    for i in range(-R, R + 1):
        for j in range(-R, R + 1):
            k = -i - j
            if max(abs(i), abs(j), abs(k)) <= R:
                pts.append(i * a1 + j * a2)
    return torch.stack(pts)


for nr in (1, 2):
    sites = T._tr38901_site_positions(nr, isd, dt, "cpu")
    wv = T._tr38901_wrap_vectors(nr, isd, dt, "cpu")
    fx = fixed_vectors(nr)
    print(f"== num_rings={nr}: {sites.shape[0]} sites")
    print("  site lattice coords integral:", bool(torch.allclose(lattice_coords(sites), lattice_coords(sites).round(), atol=1e-9)))
    lc = lattice_coords(wv)
    print("  code wrap vectors (isd units):", [tuple(round(x, 3) for x in v.tolist()) for v in wv])
    print("  code wrap vectors lattice coords:", [tuple(round(x, 3) for x in v.tolist()) for v in lc])
    print("  |v| code:", [round(x, 4) for x in wv.norm(dim=1).tolist()], " expected sqrt(N)=", round(math.sqrt(sites.shape[0]), 4))
    print("  angles code [deg]:", [round(math.degrees(math.atan2(v[1], v[0])), 1) for v in wv[1:]])
    print("  angles fixed [deg]:", [round(math.degrees(math.atan2(v[1], v[0])), 1) for v in fx[1:]])
    for name, vecs in (("code", wv), ("fixed", fx)):
        imgs = (sites[:, None, :] + vecs[None, :, :]).reshape(-1, 2)
        pts = ring_points(nr + 1)
        d = torch.cdist(pts, imgs).min(dim=1).values
        unc = int((d > 1e-6).sum())
        # tiling check: each lattice point within ring nr+1 maps to exactly one image
        dmat = torch.cdist(pts, imgs)
        mult = (dmat < 1e-6).sum(dim=1)
        print(f"  [{name}] ring-{nr + 1} lattice points: {pts.shape[0]}, uncovered by images: {unc}, max multiplicity {int(mult.max())}")

# ------------------- user-visible effect through the public API
print("== public API: gen_tr38901_multicell_topology + UMa channel distances")
torch.manual_seed(5)
config.seed = 5
for nr in (1, 2):
    topo, site_pos = gen_tr38901_multicell_topology("uma", 4, 10, 3.5e9, num_rings=nr, return_site_positions=True,
                                                    precision="double", device="cpu")
    ut_loc, bs_loc, uto, bso, utv, ins, los, bs_virt, site_ids, sc, d2in = topo
    isd_m = 500.0
    fx = fixed_vectors(nr) * isd_m
    bs_virt_fix = T._tr38901_virtual_bs_locations(ut_loc, site_pos.to(dt), 25.0, fx)
    d_code = torch.linalg.norm(bs_virt[..., :2] - ut_loc[:, None, :, :2], dim=-1)  # [B, nbs, nut]
    d_fix = torch.linalg.norm(bs_virt_fix[..., :2] - ut_loc[:, None, :, :2], dim=-1)
    diff = d_code - d_fix
    print(f"  num_rings={nr}: UT-sector pairs={diff.numel()}, fraction with |d_code-d_fixed|>1 m: {(diff.abs() > 1).double().mean():.3f}; "
          f"max diff {diff.abs().max():.1f} m; mean d_code {d_code.mean():.1f} m vs d_fixed {d_fix.mean():.1f} m")
    # check: do code virtual BS land on (wrapped) lattice points? count virtual sites not on the infinite site lattice
    vl = lattice_coords(bs_virt[..., :2].reshape(-1, 2) / isd_m)
    off = (vl - vl.round()).abs().max(dim=1).values > 1e-6
    print(f"    virtual BS positions not on site lattice: {off.double().mean():.3f} of entries")
    # nearest-distance: d_code should never be < d_fixed if code images were a superset; check both directions
    print(f"    pairs where code distance > correct torus distance: {(diff > 1).double().mean():.3f}; where smaller: {(diff < -1).double().mean():.3f}")
    # geometric SIR proxy with distance-based UMa NLoS pathloss (38.901 Table 7.4.1-1: 13.54+39.08log10(d3D)+20log10(fc)-0.6(hUT-1.5))
    hd = 25.0 - ut_loc[:, None, :, 2]
    for name, d in (("code", d_code), ("fixed", d_fix)):
        d3 = torch.sqrt(d ** 2 + hd ** 2)
        pl = 13.54 + 39.08 * torch.log10(d3) + 20 * math.log10(3.5)
        g = 10 ** (-pl / 10)  # [B, nbs, nut]
        # serving = sector whose site has min pathloss among co-located 3 sectors (no antenna gain) -> use site-level
        gs = g.reshape(g.shape[0], -1, 3, g.shape[-1])[:, :, 0, :]  # site-level gain
        serv = gs.max(dim=1).values
        sir = 10 * torch.log10(serv / (gs.sum(dim=1) - serv))
        print(f"    [{name}] site-level geometric SIR (omni, NLoS PL) median {sir.median():.2f} dB, 5%-ile {sir.quantile(0.05):.2f} dB")

# same via channel model distance_2d (consumer of bs_virtual_loc)
try:
    from sionna.phy.channel.tr38901 import UMa, PanelArray
    ut_array = PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single", polarization_type="V",
                          antenna_pattern="omni", carrier_frequency=3.5e9, precision="double", device="cpu")
    ch = UMa(3.5e9, "low", ut_array, ut_array, "downlink", precision="double", device="cpu")
    topo = gen_tr38901_multicell_topology("uma", 2, 5, 3.5e9, num_rings=2, return_site_positions=True, precision="double", device="cpu")
    (ut_loc, bs_loc, uto, bso, utv, ins, los, bs_virt, site_ids, sc, d2in), site_pos = topo
    ch.set_topology(*topo[0])
    dch = ch._scenario.distance_2d
    dref = torch.linalg.norm(bs_virt[..., :2] - ut_loc[:, None, :, :2], dim=-1)
    print("  channel scenario distance_2d == |bs_virtual_loc - ut| :", bool(torch.allclose(dch, dref, atol=1e-6)), tuple(dch.shape))
except Exception as ex:
    print("  channel-model check failed:", type(ex).__name__, str(ex)[:200])
