
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import math
import sionna
from sionna.sys import topology as T
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy.channel.tr38901 import PanelArray, UMa
dt = torch.float64
ORIG = T._tr38901_wrap_vectors

def fixed_wrap(num_rings, isd, dtype, device):
    w = ORIG(num_rings, isd, dtype, device)
    if num_rings == 1:   # proposed: rotate by +90 deg
        return torch.stack([-w[:, 1], w[:, 0]], dim=-1)
    if num_rings == 2:   # proposed: undo the extra rotation ((-y, x) -> (x, y))
        return torch.stack([w[:, 1], -w[:, 0]], dim=-1)
    return w

def lattice_coeffs(w, isd):
    B = torch.tensor([[isd, isd / 2], [0.0, isd * math.sqrt(3) / 2]], dtype=dt)
    return torch.linalg.solve(B, w.T).T

def geometry(num_rings, fn, label, isd=1.0):
    sites = T._tr38901_site_positions(num_rings, isd, dt, "cpu")
    w = fn(num_rings, isd, dt, "cpu")
    S = sites.shape[0]
    imgs = (sites[:, None, :] + w[None, 1:, :]).reshape(-1, 2)
    d_real_img = torch.cdist(sites, imgs)
    pts = torch.cat([sites, imgs])
    D = torch.cdist(sites, pts); D[torch.arange(S), torch.arange(S)] = float("inf")
    srt = D.sort(dim=1).values
    c = lattice_coeffs(w[1:], isd)
    print(f"[{label}] num_rings={num_rings}: |w|/ISD = {sorted(set(round(x,4) for x in (w[1:].norm(dim=-1)/isd).tolist()))}")
    print(f"   lattice coeffs (basis (ISD,0),(ISD/2,ISD*sqrt3/2)) = {[[round(a,3) for a in r] for r in c.tolist()]}  max|coef-round| = {float((c-c.round()).abs().max()):.3f}")
    print(f"   min dist real site -> any wrapped image = {float(d_real_img.min())/isd:.4f} ISD")
    print(f"   per-site nearest neighbour (real+images): min={float(srt[:,0].min())/isd:.4f} max={float(srt[:,0].max())/isd:.4f};"
          f" 6th-nearest: min={float(srt[:,5].min())/isd:.4f} max={float(srt[:,5].max())/isd:.4f};"
          f" #sites with 6 neighbours at 1.000 ISD = {int(((srt[:,:6]-isd).abs()<1e-9).all(dim=1).sum())}/{S}")
    # spacing of the whole point set (all distinct pairs)
    Dall = torch.cdist(pts, pts); Dall.fill_diagonal_(float("inf"))
    print(f"   min distance over all distinct points (real+images) = {float(Dall.min())/isd:.4f} ISD")

for nr in (1, 2):
    geometry(nr, ORIG, "original")
    geometry(nr, fixed_wrap, "proposed fix")

# ---- L3: public API -> channel model basic pathloss ----
dev = "cpu"; fc = 3.5e9
def topo_with(fn, nr, seed):
    T._tr38901_wrap_vectors = fn
    try:
        sionna.phy.config.seed = seed
        return gen_tr38901_multicell_topology("uma", 4, 10, fc, num_rings=nr, return_site_positions=True, device=dev)
    finally:
        T._tr38901_wrap_vectors = ORIG

arr = lambda: PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization='single', polarization_type='V', antenna_pattern='omni', carrier_frequency=fc, device=dev)
def site_pl(topo):
    ut_loc, bs_loc, ut_or, bs_or, ut_vel, in_state, los, bs_virt, site_ids, _, d2din = topo
    cm = UMa(fc, "low", arr(), arr(), "downlink", enable_shadow_fading=False, device=dev)
    cm.set_topology(ut_loc, bs_loc, ut_or, bs_or, ut_vel, in_state=torch.zeros_like(in_state), los=False,
                    bs_virtual_loc=bs_virt, bs_site_ids=site_ids)
    sc = cm._scenario
    return sc.basic_pathloss[:, ::3, :].double(), sc.distance_2d[:, ::3, :].double()  # one sector per site

for nr in (1, 2):
    (ta, sites), (tb, _) = topo_with(ORIG, nr, 7), topo_with(fixed_wrap, nr, 7)
    assert torch.equal(ta[0], tb[0]), "UT drops differ between runs"
    bva, bvb = ta[7], tb[7]
    diff = ((bva - bvb).norm(dim=-1) > 1e-3)
    print(f"\n[L3 num_rings={nr}] UT drops identical: True; #(BS,UT) virtual locations differing = {int(diff.sum())}/{diff.numel()} ({100*diff.float().mean():.1f}%)")
    pla, d2a = site_pl(ta); plb, d2b = site_pl(tb)
    num_sites = sites.shape[0]; nups = 10
    home = torch.arange(num_sites).repeat_interleave(3 * nups)
    B, Ssite, U = pla.shape
    def stats(pl, d2):
        serv = pl.min(dim=1).values
        lin = 10 ** (-pl / 10)
        sir = 10*torch.log10(lin.max(dim=1).values / (lin.sum(dim=1) - lin.max(dim=1).values))
        dh = d2[:, home, torch.arange(U)]
        d_int = d2.clone(); d_int[:, home, torch.arange(U)] = float('inf')
        return serv, sir, dh, d_int.min(dim=1).values
    sa, ira, dha, dia = stats(pla, d2a); sb, irb, dhb, dib = stats(plb, d2b)
    q = lambda x: [round(v, 2) for v in torch.quantile(x.flatten(), torch.tensor([0.05, 0.5, 0.95], dtype=x.dtype)).tolist()]
    print(f"   distance UT->home site (2D, m): max |orig-fix| = {float((dha-dhb).abs().max()):.3e}")
    print(f"   distance UT->nearest non-home site (2D, m) 5/50/95%: orig {q(dia)} | fix {q(dib)}; UTs with different value: {int(((dia-dib).abs()>1e-3).sum())}/{dia.numel()}")
    print(f"   serving basic PL (min over sites, NLOS forced, dB) 5/50/95%: orig {q(sa)} | fix {q(sb)}")
    print(f"   geometric SIR (site-level, NLOS basic PL only, dB) 5/50/95%: orig {q(ira)} | fix {q(irb)}; mean diff = {float((ira-irb).mean()):+.2f} dB; max |diff| = {float((ira-irb).abs().max()):.2f} dB")
