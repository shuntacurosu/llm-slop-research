
import math, sys
import torch
import sionna
import sionna.sys.topology as topo
from sionna.phy import config
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy.channel.tr38901 import UMi, UMa, PanelArray

print("== provenance ==")
print("sionna:", sionna.__file__)
print("topology:", topo.__file__)
print("gen_tr38901_multicell_topology is topo's:", gen_tr38901_multicell_topology is topo.gen_tr38901_multicell_topology)
print("torch:", torch.__version__, "| config.device:", config.device, "| config.precision:", config.precision)

S3 = math.sqrt(3.0)
ORIG = topo._tr38901_wrap_vectors
CALLS = {"orig": 0, "fixed": 0}

def orig_counted(num_rings, isd, dtype, device):
    CALLS["orig"] += 1
    return ORIG(num_rings, isd, dtype, device)

def fixed_wrap(num_rings, isd, dtype, device):
    """Control: 19 sites -> undo the (-y, x) rotation; 7 sites -> apply it."""
    CALLS["fixed"] += 1
    v = ORIG(num_rings, isd, dtype, device)
    if num_rings == 2:
        return torch.stack([v[:, 1], -v[:, 0]], dim=-1)
    if num_rings == 1:
        return torch.stack([-v[:, 1], v[:, 0]], dim=-1)
    return v

def off_lattice_m(xy, isd):
    """Euclidean distance [m] from xy to the nearest point of the site lattice
    a1=(isd,0), a2=(isd/2, isd*sqrt3/2) (checks the 3 rounding neighbours)."""
    n = xy[..., 1] / (isd * S3 / 2)
    m = xy[..., 0] / isd - n / 2
    best = None
    for dm in (0, 1):
        for dn in (0, 1):
            mm = torch.floor(m) + dm
            nn = torch.floor(n) + dn
            px = (mm + nn / 2) * isd
            py = nn * isd * S3 / 2
            d = torch.hypot(xy[..., 0] - px, xy[..., 1] - py)
            best = d if best is None else torch.minimum(best, d)
    return best

def make_topology(scen, num_rings, wrap, seed, batch, nps, fc, precision=None):
    topo._tr38901_wrap_vectors = wrap
    try:
        config.seed = seed
        kw = {} if num_rings is None else {"num_rings": num_rings}
        topology, sites = gen_tr38901_multicell_topology(
            scen, batch, nps, fc, return_site_positions=True, precision=precision, **kw)
    finally:
        topo._tr38901_wrap_vectors = ORIG
    return topology, sites

def geometry(topology, sites, nps, isd, min_dist):
    ut = topology[0][..., :2]                      # [B,U,2]
    vloc = topology[7][:, ::3, :, :2]              # [B,S,U,2] (sectors of a site share xy)
    B, S, U, _ = vloc.shape
    d_virt = torch.linalg.norm(ut.unsqueeze(1) - vloc, dim=-1)        # [B,S,U]
    home = torch.arange(S, device=ut.device).repeat_interleave(3 * nps)  # [U]
    d_home = torch.linalg.norm(ut - sites[home].unsqueeze(0), dim=-1)    # [B,U]
    off = off_lattice_m(vloc, isd)
    return dict(
        d_virt=d_virt,
        frac_pairs_off_lattice=(off > 1e-3).double().mean().item(),
        max_off_lattice_m=off.max().item(),
        frac_ut_bs_closer_than_home=(d_virt.min(dim=1).values < d_home - 1e-3).double().mean().item(),
        frac_ut_any_link_below_min_dist=(d_virt.min(dim=1).values < min_dist - 1e-3).double().mean().item(),
        min_d_virt=d_virt.min().item(),
    )

# ---------------------------------------------------------------- L2: geometry
print("\n== L2: geometry invariants (precision=double, seed=7, batch=4, 10 UT/sector) ==")
FC = 3.5e9
DEFAULTS = {"umi": (200.0, 10.0), "uma": (500.0, 35.0), "rma": (5000.0, 35.0)}
for scen in ("umi", "uma", "rma"):
    isd, mind = DEFAULTS[scen]
    for rings in (None, 1, 0):
        label = f"{scen} num_rings={'2 (default)' if rings is None else rings}"
        CALLS.update(orig=0, fixed=0)
        tb, sb = make_topology(scen, rings, orig_counted, 7, 4, 10, FC, "double")
        tf, sf = make_topology(scen, rings, fixed_wrap, 7, 4, 10, FC, "double")
        assert CALLS == {"orig": 1, "fixed": 1}, CALLS
        same_ut = torch.equal(tb[0], tf[0])
        if sb.shape[0] > 1:
            assert abs(torch.linalg.norm(sb[1] - sb[0]).item() - isd) < 1e-6, "isd mismatch"
        gb = geometry(tb, sb, 10, isd, mind)
        gf = geometry(tf, sf, 10, isd, mind)
        dd = (gb["d_virt"] - gf["d_virt"]).abs()
        print(f"[{label}] isd={isd} ut_loc identical={same_ut} calls={CALLS}")
        for name, g in (("as-is", gb), ("fixed", gf)):
            print(f"   {name:5s}: pairs off-lattice={g['frac_pairs_off_lattice']:.3%} (max {g['max_off_lattice_m']:.1f} m) | "
                  f"UTs with a BS closer than home site={g['frac_ut_bs_closer_than_home']:.3%} | "
                  f"UTs with a link < min_bs_ut_dist({mind} m)={g['frac_ut_any_link_below_min_dist']:.3%} | min d2D={g['min_d_virt']:.2f} m")
        print(f"   |d_as-is - d_fixed| >= 1 m: {(dd >= 1).double().mean().item():.3%} of (UT,site) pairs, max {dd.max().item():.1f} m")

# ------------------------------------------- reviewer's numeric example (L2)
print("\n== reviewer example: UMi isd=200, UT (452.0,-90.0) ==")
dt = torch.float64
sites = topo._tr38901_site_positions(2, 200.0, dt, "cpu")
print("site 7:", sites[7].tolist(), "site 13:", sites[13].tolist())
ut = torch.tensor([[[452.0, -90.0, 1.5]]], dtype=dt)
for name, fn in (("as-is", ORIG), ("fixed", fixed_wrap)):
    v = topo._tr38901_virtual_bs_locations(ut, sites, 10.0, fn(2, 200.0, dt, "cpu"))
    p = v[0, 13 * 3, 0, :2]
    print(f"   {name}: site13 virtual xy=({p[0]:.1f}, {p[1]:.1f}), d2D={torch.linalg.norm(ut[0,0,:2]-p):.1f} m")

# reviewer's population: each site + r*(cos t, sin t), r in {0.3R, 0.9R}, t = k*30deg
for rings in (2, 1):
    isd = 200.0; R = isd / S3
    sites = topo._tr38901_site_positions(rings, isd, dt, "cpu")
    pts = []
    for s in sites:
        for r in (0.3 * R, 0.9 * R):
            for k in range(12):
                t = math.radians(30 * k)
                pts.append([s[0].item() + r * math.cos(t), s[1].item() + r * math.sin(t), 1.5])
    ut = torch.tensor([pts], dtype=dt)
    vb = topo._tr38901_virtual_bs_locations(ut, sites, 10.0, ORIG(rings, isd, dt, "cpu"))[:, ::3, :, :2]
    vf = topo._tr38901_virtual_bs_locations(ut, sites, 10.0, fixed_wrap(rings, isd, dt, "cpu"))[:, ::3, :, :2]
    db = torch.linalg.norm(ut[..., :2].unsqueeze(1) - vb, dim=-1)
    df = torch.linalg.norm(ut[..., :2].unsqueeze(1) - vf, dim=-1)
    print(f"   rings={rings}: pairs with |diff|>=1 m = {((db-df).abs() >= 1).double().mean().item():.1%} "
          f"({int(((db-df).abs() >= 1).sum())}/{db.numel()})")

# ------------------------------------------------------- L3: through UMi CIR
def channel_metrics(scen, wrap, seed_topo, seed_ch, batch, nps, fc, bs_pattern="38.901"):
    topology, sites = make_topology(scen, None, wrap, seed_topo, batch, nps, fc)
    arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                             polarization_type="V", antenna_pattern="omni", carrier_frequency=fc)
    config.seed = seed_ch
    Model = UMi if scen == "umi" else UMa
    bs_arr = PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                        polarization_type="V", antenna_pattern=bs_pattern, carrier_frequency=fc)
    ch = Model(carrier_frequency=fc, o2i_model="low", ut_array=arr(), bs_array=bs_arr, direction="downlink")
    ch.set_topology(*topology)
    a, tau = ch(1, 1.0)
    p = (a.abs() ** 2).sum(dim=5).mean(dim=(2, 4, 5))        # sum paths, mean ant/time -> [B, U(rx), BS(tx)]
    gain_db = 10 * torch.log10(p)
    serving = gain_db.argmax(dim=-1)                          # [B,U]
    ps = p.max(dim=-1).values
    sir_db = 10 * torch.log10(ps / (p.sum(-1) - ps))
    return dict(topology=topology, a_shape=tuple(a.shape), gain_db=gain_db, serving=serving,
                sir_db=sir_db, coupling_loss_db=-gain_db.max(-1).values)

print("\n(BS antenna: TR 38.901 sector pattern, UT: omni; batch 4)")
print("== L3: public path gen_tr38901_multicell_topology -> UMi/UMa.set_topology(*topology) -> channel(1, 1.0) ==")
q = torch.tensor([0.05, 0.5, 0.95], dtype=torch.float64)
for scen in ("umi", "uma"):
    CALLS.update(orig=0, fixed=0)
    mb = channel_metrics(scen, orig_counted, 11, 12, 4, 10, FC)
    mb2 = channel_metrics(scen, orig_counted, 11, 12, 4, 10, FC)   # null control: same code, same seeds
    mf = channel_metrics(scen, fixed_wrap, 11, 12, 4, 10, FC)
    assert CALLS == {"orig": 2, "fixed": 1}, CALLS
    null_gain = (mb["gain_db"] - mb2["gain_db"]).abs().max().item()
    null_serv = (mb["serving"] != mb2["serving"]).double().mean().item()
    print(f"   null control (as-is run twice): max |gain diff|={null_gain:.3g} dB, serving differs={null_serv:.1%}")
    db_ = torch.linalg.norm(mb["topology"][0][..., :2].unsqueeze(1) - mb["topology"][7][..., :2], dim=-1).permute(0, 2, 1)  # [B,U,BS]
    df_ = torch.linalg.norm(mf["topology"][0][..., :2].unsqueeze(1) - mf["topology"][7][..., :2], dim=-1).permute(0, 2, 1)
    same_d = (db_ - df_).abs() < 1e-3
    gdiff = (mb["gain_db"] - mf["gain_db"]).abs()
    print(f"   links with unchanged distance: {same_d.double().mean().item():.1%}; among them |gain diff| > 0.01 dB: "
          f"{(gdiff[same_d] > 0.01).double().mean().item():.2%} (max {gdiff[same_d].max().item():.3g} dB)")
    print(f"   links with changed distance: |gain diff| median {gdiff[~same_d].median().item():.1f} dB, max {gdiff[~same_d].max().item():.1f} dB")
    serv_link_changed = torch.gather(~same_d, 2, mb["serving"].unsqueeze(-1)).squeeze(-1) | torch.gather(~same_d, 2, mf["serving"].unsqueeze(-1)).squeeze(-1)
    chg_mask = mb["serving"] != mf["serving"]
    print(f"   of UTs whose serving sector changed, share where the as-is or fixed serving link's distance changed: "
          f"{(serv_link_changed[chg_mask]).double().mean().item():.1%}")
    same_ut = torch.equal(mb["topology"][0], mf["topology"][0])
    print(f"[{scen}, defaults: 19 sites, 57 sectors, {mb['gain_db'].shape[1]} UT x batch 2] a.shape={mb['a_shape']} ut_loc identical={same_ut}")
    chg = (mb["serving"] != mf["serving"]).double().mean().item()
    print(f"   UTs whose serving sector (max CIR power) differs: {chg:.1%}")
    for name, m in (("as-is", mb), ("fixed", mf)):
        sq = torch.quantile(m["sir_db"].flatten().double().cpu(), q).tolist()
        cq = torch.quantile(m["coupling_loss_db"].flatten().double().cpu(), q).tolist()
        print(f"   {name}: geometry SIR [dB] 5/50/95% = {sq[0]:.2f} / {sq[1]:.2f} / {sq[2]:.2f} | "
              f"coupling loss [dB] 5/50/95% = {cq[0]:.2f} / {cq[1]:.2f} / {cq[2]:.2f}")
    dsir = (mb["sir_db"] - mf["sir_db"]).abs().flatten()
    print(f"   per-UT |SIR as-is - SIR fixed|: >1 dB {(dsir > 1).double().mean().item():.1%}, >3 dB {(dsir > 3).double().mean().item():.1%}, "
          f"median {dsir.median().item():.2f} dB, max {dsir.max().item():.1f} dB")
    dcl = (mb["coupling_loss_db"] - mf["coupling_loss_db"]).abs().flatten()
    print(f"   per-UT |serving coupling loss diff|: >1 dB {(dcl > 1).double().mean().item():.1%}, max {dcl.max().item():.1f} dB")
    # worst link
    d_b = torch.linalg.norm(mb["topology"][0][..., :2].unsqueeze(1) - mb["topology"][7][..., :2], dim=-1)  # [B,BS,U]
    d_f = torch.linalg.norm(mf["topology"][0][..., :2].unsqueeze(1) - mf["topology"][7][..., :2], dim=-1)
    diff = (d_b - d_f).abs()
    b, bs, u = [int(i) for i in torch.unravel_index(diff.argmax(), diff.shape)]
    print(f"   largest distance error: batch {b}, UT {u}, BS sector {bs}: d2D as-is={d_b[b,bs,u]:.1f} m, fixed={d_f[b,bs,u]:.1f} m; "
          f"CIR gain as-is={mb['gain_db'][b,u,bs]:.1f} dB, fixed={mf['gain_db'][b,u,bs]:.1f} dB; "
          f"serving as-is={int(mb['serving'][b,u])}, fixed={int(mf['serving'][b,u])}; "
          f"SIR as-is={mb['sir_db'][b,u]:.2f} dB, fixed={mf['sir_db'][b,u]:.2f} dB")
print("\nfinal check, module restored:", topo._tr38901_wrap_vectors is ORIG)
