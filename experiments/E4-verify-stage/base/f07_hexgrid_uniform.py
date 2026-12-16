"""Finding 7: HexGrid UT drop is not uniform within a sector."""
import math
import numpy as np
import torch
import sionna.sys.topology as topo
from sionna.phy import config
from sionna.sys import HexGrid, gen_hexgrid_topology

config.device = "cpu"
print("topology module:", topo.__file__)
PI = math.pi

# --------- control patch: draw alpha_half with density ∝ r_max(alpha)^2 - r_min^2 ---------
orig_rand = topo.rand
state = {"k": 0, "isd": None, "rmax2": None, "rmin2": None, "used": 0}


def patched_rand(shape, dtype=None, device=None, generator=None):
    u = orig_rand(shape, dtype=dtype, device=device, generator=generator)
    state["k"] += 1
    if state["k"] % 3 == 1:  # first rand() of HexGrid.call = alpha_half
        a = np.linspace(-PI / 6, PI / 6, 200001)
        rm2 = np.minimum(state["isd"] ** 2 / (4 * np.cos(a) ** 2), state["rmax2"])
        dens = np.clip(rm2 - state["rmin2"], 0, None)
        cdf = np.concatenate([[0], np.cumsum(0.5 * (dens[1:] + dens[:-1]) * np.diff(a))])
        cdf /= cdf[-1]
        alpha = np.interp(u.cpu().numpy().ravel(), cdf, a).reshape(u.shape)
        state["used"] += 1
        return torch.tensor((alpha + PI / 6) / (PI / 3), dtype=u.dtype, device=u.device)
    return u


def wedge_density(xy, isd, edges_deg):
    """Normalized density (uniform == 1) in angular wedges of sector 0 (0..120 deg)."""
    th = np.degrees(np.arctan2(xy[:, 1], xy[:, 0])) % 360
    R = isd / math.sqrt(3)
    A = math.sqrt(3) / 2 * R ** 2  # rhombus area
    out = []
    for a, b in edges_deg:
        m = np.mean((th >= a) & (th < b))
        # area of wedge in the rhombus
        t = np.radians(np.linspace(a, b, 2001))
        c = np.where(t < PI / 3, np.cos(t - PI / 6), np.cos(t - PI / 2))
        area = np.trapezoid(0.5 * (isd / 2 / c) ** 2, t)
        out.append(m / (area / A))
    return out


wedges = [(0, 5), (25, 35), (55, 60), (60, 65), (85, 95), (115, 120)]
isd = 1.0
for label, patch in (("code", False), ("control", True)):
    config.seed = 21
    grid = HexGrid(num_rings=1, isd=isd, cell_height=0.0)
    if patch:
        topo.rand = patched_rand
        state.update(k=0, isd=isd, rmax2=(isd / math.sqrt(3)) ** 2, rmin2=0.0)
    try:
        ut, _, _ = grid(2000, 50, 0.0)
    finally:
        topo.rand = orig_rand
    xy = (ut[:, 0, 0, :, :2] - grid.cell_loc[0, :2]).reshape(-1, 2).numpy()
    d = wedge_density(xy, isd, wedges)
    print(f"[{label}] N={len(xy)} normalized density per wedge (uniform=1): " +
          ", ".join(f"{a}-{b}deg: {v:.3f}" for (a, b), v in zip(wedges, d)))
print("patched alpha draws used:", state["used"])

# theory for the code: density ∝ 1/r_max(theta)^2 (r_min = 0)
for (a, b) in [(25, 35), (55, 60)]:
    t = np.radians(np.linspace(a, b, 2001))
    c = np.where(t < PI / 3, np.cos(t - PI / 6), np.cos(t - PI / 2))
    area = np.trapezoid(0.5 * (isd / 2 / c) ** 2, t)
    mass = (b - a) / 120
    print(f"theory code wedge {a}-{b}: normalized density = {mass/area*(math.sqrt(3)/2*(isd/math.sqrt(3))**2):.4f}")
print("theory pointwise ratio edge-midpoint/corner = 1/cos^2(30deg) =", 1 / math.cos(PI / 6) ** 2)

# --------- downstream: gen_hexgrid_topology('uma') statistics ---------
def sir_stats(topology):
    ut_loc, bs_loc, _, bs_ori, _, _, _, bs_vl = topology[:8]
    ut = ut_loc.numpy(); vl = bs_vl.numpy(); yaw = bs_ori[..., 0].numpy()
    d = ut[:, None, :, :] - vl  # [B, BS, UT, 3]
    d2 = np.linalg.norm(d[..., :2], axis=-1); d3 = np.linalg.norm(d, axis=-1)
    fc = 3.5
    pl = 13.54 + 39.08 * np.log10(d3) + 20 * np.log10(fc) - 0.6 * (ut[:, None, :, 2] - 1.5)
    phi = np.degrees(np.arctan2(-d[..., 1], -d[..., 0]) - yaw[..., None])  # BS->UT azimuth rel. boresight
    phi = (phi + 180) % 360 - 180
    ag = -np.minimum(12 * (phi / 65) ** 2, 30)
    rx = -pl + ag
    g = 10 ** (rx / 10)
    serv = g.max(axis=1)
    sir = 10 * np.log10(serv / (g.sum(axis=1) - serv))
    cl = rx.max(axis=1)
    dserv = np.take_along_axis(d2, g.argmax(axis=1)[:, None, :], axis=1)[:, 0]
    return sir.ravel(), cl.ravel(), dserv.ravel()


res = {}
for label, patch in (("code", False), ("control", True)):
    config.seed = 33
    if patch:
        topo.rand = patched_rand
        isd_u = 500.0
        r_max2 = (isd_u / math.sqrt(3)) ** 2 - (25 - 1.5) ** 2
        r_min2 = 35.0 ** 2 - (25 - 22.5) ** 2
        state.update(k=0, isd=isd_u, rmax2=r_max2, rmin2=r_min2, used=0)
    try:
        tp = gen_hexgrid_topology(batch_size=200, num_rings=1, num_ut_per_sector=20, scenario="uma")
    finally:
        topo.rand = orig_rand
    res[label] = sir_stats(tp)
    if patch:
        print("patched alpha draws used in gen_hexgrid_topology:", state["used"])
for name, i in (("geometry SIR [dB]", 0), ("coupling gain [dB]", 1), ("serving 2D dist [m]", 2)):
    c, f = res["code"][i], res["control"][i]
    print(f"{name}: " + "; ".join(f"p{p}: code {np.percentile(c,p):.2f} vs uniform {np.percentile(f,p):.2f}" for p in (5, 50, 95)))
print("N UTs per run:", res["code"][0].size)
