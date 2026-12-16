"""Finding 1: TR 38.901 wraparound vectors vs. the site lattice."""
import math
import torch
import sionna
import sionna.sys.topology as topo
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy import config
from sionna.phy.channel.tr38901 import UMiScenario, PanelArray

print("sionna from:", sionna.__file__)
print("topology from:", topo.__file__)
torch.set_printoptions(precision=4, sci_mode=False)
dt = torch.float64


def lattice_coords(v, isd):
    # basis a1 = isd*(1,0), a2 = isd*(1/2, sqrt3/2)  (site-layout neighbours at 0/60 deg)
    b = 2.0 * v[..., 1] / (math.sqrt(3.0) * isd)
    a = v[..., 0] / isd - 0.5 * b
    return torch.stack([a, b], -1)


orig_wrap = topo._tr38901_wrap_vectors


def fixed_wrap(num_rings, isd, dtype, device):
    v = orig_wrap(num_rings, isd, dtype, device)
    if num_rings == 2:   # undo the (-y, x) rotation
        return torch.stack([v[:, 1], -v[:, 0]], -1)
    if num_rings == 1:   # apply the (-y, x) rotation
        return torch.stack([-v[:, 1], v[:, 0]], -1)
    return v


isd = 200.0
for nr in (2, 1):
    cur = orig_wrap(nr, isd, dt, "cpu")
    fix = fixed_wrap(nr, isd, dt, "cpu")
    print(f"\n== num_rings={nr}")
    print("current wrap vectors, lattice coords:\n", lattice_coords(cur, isd))
    print("fixed   wrap vectors, lattice coords:\n", lattice_coords(fix, isd))
    # Tiling check: union of site images must equal lattice points (integers)
    sites = topo._tr38901_site_positions(nr, isd, dt, "cpu")
    for name, w in (("current", cur), ("fixed", fix)):
        imgs = (sites[:, None, :] + w[None, :, :]).reshape(-1, 2)
        lc = lattice_coords(imgs, isd)
        off = (lc - lc.round()).abs().max().item()
        uniq = len({tuple(x) for x in lc.round().int().tolist()})
        print(f"  {name}: max |lattice coord - round| of site images = {off:.4f}; "
              f"unique lattice pts={uniq} of {imgs.shape[0]}")

# --- specific example from the finding (UMi, isd=200, num_rings=2) ---
sites = topo._tr38901_site_positions(2, isd, dt, "cpu")
print("\nsite 7:", sites[7].tolist(), " site 13:", sites[13].tolist())
R = isd / math.sqrt(3)
ut_xy = sites[7] + 0.9 * R * torch.tensor([math.cos(math.radians(300)), math.sin(math.radians(300))], dtype=dt)
print("UT xy (0.9R, 300deg from site 7):", ut_xy.tolist())
ut_xy = torch.tensor([452.0, -90.0], dtype=dt)
ut = torch.cat([ut_xy, torch.tensor([1.5], dtype=dt)]).reshape(1, 1, 3)
for name, wf in (("current", orig_wrap), ("fixed", fixed_wrap)):
    v = topo._tr38901_virtual_bs_locations(ut, sites, 10.0, wf(2, isd, dt, "cpu"))
    s13 = v[0, 13 * 3, 0]
    print(f"  {name}: virtual site13 = {s13.tolist()}, 2D dist = {torch.linalg.norm(s13[:2]-ut_xy).item():.2f}")

# --- statistic: 0.3R/0.9R x 12 azimuths around each site ---
for nr in (2, 1):
    sites = topo._tr38901_site_positions(nr, isd, dt, "cpu")
    pts = []
    for s in sites:
        for rr in (0.3, 0.9):
            for k in range(12):
                a = math.radians(30 * k)
                pts.append(s + rr * R * torch.tensor([math.cos(a), math.sin(a)], dtype=dt))
    pts = torch.stack(pts)
    cur = orig_wrap(nr, isd, dt, "cpu"); fix = fixed_wrap(nr, isd, dt, "cpu")
    def mind(w):
        imgs = sites[:, None, :] + w[None]
        d = torch.linalg.norm(pts[:, None, None, :] - imgs[None], dim=-1)
        return d.min(-1).values
    dc, df = mind(cur), mind(fix)
    frac = ((dc - df).abs() >= 1.0).double().mean().item()
    print(f"num_rings={nr}: pairs={dc.numel()}, fraction |diff|>=1 m = {100*frac:.1f}%")

# --- L3: public API + channel scenario (user-visible distance_2d / pathloss / association) ---
def run(wf, nr):
    topo._tr38901_wrap_vectors = wf
    config.seed = 1234
    t = gen_tr38901_multicell_topology("umi", 4, 3, 3.5e9, num_rings=nr, precision="double")
    topo._tr38901_wrap_vectors = orig_wrap
    return t

for nr in (2, 1):
    t_cur = run(orig_wrap, nr)
    t_fix = run(fixed_wrap, nr)
    assert torch.equal(t_cur[0], t_fix[0]), "UT drop must be identical"
    print(f"\n== public API num_rings={nr}: UT drops identical: True; "
          f"bs_virtual_loc identical: {torch.equal(t_cur[7], t_fix[7])}")
    res = {}
    for name, t in (("current", t_cur), ("fixed", t_fix)):
        arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                                 polarization_type="V", antenna_pattern="omni", carrier_frequency=3.5e9,
                                 precision="double")
        sc = UMiScenario(3.5e9, "low", arr(), arr(), "downlink", precision="double")
        (ut_loc, bs_loc, uo, bo, uv, ins, los, bvl, sid, _, d2in) = t
        sc.set_topology(ut_loc, bs_loc, uo, bo, uv, ins, los=None, bs_virtual_loc=bvl,
                        bs_site_ids=sid, distance_2d_in=d2in)
        res[name] = (sc.distance_2d.clone(), sc.basic_pathloss.clone())
    d_c, pl_c = res["current"]; d_f, pl_f = res["fixed"]
    diff = (d_c - d_f).abs()
    print(f"  scenario.distance_2d: links with |diff|>=1 m: {(diff>=1).double().mean().item()*100:.1f}%, max diff {diff.max().item():.1f} m")
    pld = (pl_c - pl_f).abs()
    print(f"  scenario.basic_pathloss: links with |diff|>=1 dB: {(pld>=1).double().mean().item()*100:.1f}%, max {pld.max().item():.1f} dB")
    # minimum 2D distance from any UT to any other-site virtual BS
    print(f"  min distance UT->any virtual BS: current {d_c.min().item():.2f} m, fixed {d_f.min().item():.2f} m")
    # association by min basic pathloss (strongest server)
    a_c = pl_c.argmin(1) // 3; a_f = pl_f.argmin(1) // 3
    print(f"  strongest-site (min basic pathloss) differs for {(a_c!=a_f).double().mean().item()*100:.1f}% of UTs")
    # "other" site at < 0.5*ISD although UT lies inside home cell?
    home = torch.arange(t_cur[0].shape[1]) // (3 * 3)
    dsite = d_c[:, ::3, :]  # [b, sites, ut]
    mask = torch.ones_like(dsite, dtype=torch.bool); mask[:, home, torch.arange(dsite.shape[2])] = False
    dsf = d_f[:, ::3, :]
    print(f"  min dist to a NON-home site: current {dsite[mask].min().item():.2f} m, fixed {dsf[mask].min().item():.2f} m")
