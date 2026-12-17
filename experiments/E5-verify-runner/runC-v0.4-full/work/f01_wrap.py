"""Finding 1: TR38.901 wraparound translation vectors vs the site lattice."""
import math, itertools, torch, numpy as np
from common import header
import sionna.sys.topology as topo
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy import config
header(gen_tr38901_multicell_topology, topo._tr38901_wrap_vectors, topo._tr38901_site_positions)
dt = torch.float64
isd = 1.0
A = np.array([[1.0, 0.5], [0.0, math.sqrt(3) / 2]]) * isd  # columns a1=(1,0), a2=(1/2, sqrt3/2)
Ainv = np.linalg.inv(A)
def lat(v):  # lattice coords (i, j) of vector v
    return Ainv @ np.asarray(v)
def hexdist(i, j):
    return max(abs(i), abs(j), abs(i + j))

def rot60(ij):
    i, j = ij; return (-j, i + j)
def ring_set(ij):
    out = [ij]
    for _ in range(5): out.append(rot60(out[-1]))
    return out

for nr in [1, 2]:
    sites = topo._tr38901_site_positions(nr, isd, dt, "cpu").numpy()
    W = topo._tr38901_wrap_vectors(nr, isd, dt, "cpu").numpy()
    print(f"\n=== num_rings={nr}: {len(sites)} sites")
    site_ij = [tuple(np.round(lat(s)).astype(int)) for s in sites]
    assert all(np.allclose(lat(s), np.round(lat(s)), atol=1e-9) for s in sites), "sites not on lattice"
    print("[F1] sites are on lattice a1=(1,0), a2=(1/2,sqrt3/2)*isd; max hex distance from origin:", max(hexdist(*x) for x in site_ij))
    for w in W[1:]:
        c = lat(w)
        print(f"[F1] wrap vector {np.round(w, 4)} -> lattice coords {np.round(c, 4)} integer? {np.allclose(c, np.round(c), atol=1e-9)} |w|^2/isd^2={np.dot(w, w):.3f}")
    # coverage of the ring-neighbour lattice points (hex distance <= nr+1)
    target = {(i, j) for i in range(-6, 7) for j in range(-6, 7) if hexdist(i, j) <= nr + 1}
    def coverage(Wv):
        covered = set()
        for w in Wv:
            for s in sites:
                c = lat(s + w)
                if np.allclose(c, np.round(c), atol=1e-9):
                    covered.add(tuple(np.round(c).astype(int)))
        return len(target - covered), len(target)
    print("[F1] code vectors: uncovered ring-neighbour lattice points = %d of %d" % coverage(W))
    # rotated-by-90deg alternative, as proposed
    Wr = np.stack([-W[:, 1], W[:, 0]], axis=-1) if nr == 1 else np.stack([W[:, 1], -W[:, 0]], axis=-1)
    print("[F1] proposed fix (swap rotation): uncovered = %d of %d" % coverage(Wr))
    # canonical tiling vectors: (2,1) for 7 sites, (3,2) for 19 sites, and their 60-deg rotations
    base = (2, 1) if nr == 1 else (3, 2)
    Wc = np.array([[0.0, 0.0]] + [A @ np.array(v, float) for v in ring_set(base)])
    print("[F1] canonical lattice tiling vectors", ring_set(base), ": uncovered = %d of %d" % coverage(Wc))
    print("[F1] proposed-fix vectors equal canonical set (as sets)?",
          sorted(map(tuple, np.round(Wr, 6))) == sorted(map(tuple, np.round(Wc, 6))))
    # do the 7 translated clusters overlap / tile without gaps? check bijection over a big window
    pts = {}
    for w in Wc:
        for s in sites:
            pts[tuple(np.round(lat(s + w)).astype(int))] = pts.get(tuple(np.round(lat(s + w)).astype(int)), 0) + 1
    print("[F1] canonical: max multiplicity of a lattice point among 7 clusters:", max(pts.values()))

# ------------- public API: bs_virtual_loc vs exact torus wraparound -------------
def torus_ref(ut_xy, site_xy, Wc):
    # exact minimum image over the full periodic lattice spanned by the canonical tiling vectors
    T1, T2 = Wc[1], Wc[2]
    shifts = np.array([k1 * T1 + k2 * T2 for k1 in range(-2, 3) for k2 in range(-2, 3)])
    imgs = site_xy[None, :, None, :] + shifts[None, None, :, :]
    d = np.linalg.norm(ut_xy[:, None, None, :] - imgs, axis=-1)
    k = d.argmin(-1)
    return d.min(-1), imgs[0, np.arange(site_xy.shape[0])[None, :], k] if False else np.take_along_axis(imgs[0][None].repeat(ut_xy.shape[0], 0), k[..., None, None].repeat(2, -1), axis=2)[:, :, 0, :]

def patched_wrap(nr, isd_, dtype, device):
    W = topo._orig_wrap(nr, isd_, dtype, device)
    if nr == 2:  # undo the 90-degree rotation
        return torch.stack([W[:, 1], -W[:, 0]], dim=-1)
    if nr == 1:  # apply the 90-degree rotation
        return torch.stack([-W[:, 1], W[:, 0]], dim=-1)
    return W
topo._orig_wrap = topo._tr38901_wrap_vectors

for scen in ["umi", "uma"]:
    for nr in [1, 2]:
        res = {}
        for name in ["code", "patched"]:
            topo._tr38901_wrap_vectors = topo._orig_wrap if name == "code" else patched_wrap
            config.seed = 123
            out, site_pos = gen_tr38901_multicell_topology(scen, 20, 3, 3.5e9, num_rings=nr, return_site_positions=True, device="cpu", precision="double")
            res[name] = out
        topo._tr38901_wrap_vectors = topo._orig_wrap
        assert torch.equal(res["code"][0], res["patched"][0]), "UT drop must be identical"
        isd_s = {"umi": 200.0, "uma": 500.0}[scen]
        sites = site_pos.numpy()
        base = (2, 1) if nr == 1 else (3, 2)
        Wc = np.array([[0.0, 0.0]] + [A @ np.array(v, float) * isd_s for v in ring_set(base)])
        ut = res["code"][0].numpy()           # [B, U, 3]
        B, U, _ = ut.shape
        S = sites.shape[0]
        for name in ["code", "patched"]:
            vl = res[name][7].numpy()          # [B, 3S, U, 3]
            vsite = vl[:, ::3, :, :2]          # one per site [B, S, U, 2]
            d_api = np.linalg.norm(ut[:, None, :, :2] - vsite, axis=-1)  # [B, S, U]
            dref = np.stack([torus_ref(ut[b, :, :2], sites, Wc)[0].T for b in range(B)])  # [B, S, U]
            mism = np.abs(d_api - dref) > 1e-6
            # is each selected virtual site a true image (site + integer combo of tiling vectors)?
            T = np.stack([Wc[1], Wc[2]], 1)
            coef = np.einsum("ij,bsuj->bsui", np.linalg.inv(T), vsite - sites[None, :, None, :])
            on_img = np.all(np.abs(coef - np.round(coef)) < 1e-6, axis=-1)
            print(f"[F1-api] {scen} num_rings={nr} {name}: links with wrap distance != exact torus distance: "
                  f"{mism.mean()*100:.2f}% ({mism.sum()}/{mism.size}); max |error|={np.abs(d_api-dref).max():.1f} m; "
                  f"virtual sites not at a periodic site image: {(~on_img).mean()*100:.2f}%; "
                  f"UTs with >=1 wrong link: {mism.any(axis=1).mean()*100:.1f}%")
            # geometry proxy: SIR with distance-only pathloss (UMa/UMi NLOS slope 35.3 / 39.08 dB/dec), omni, home site serving
            slope = 35.3 if scen == "umi" else 39.08
            h_bs = {"umi": 10.0, "uma": 25.0}[scen]
            d3 = np.sqrt(d_api**2 + (h_bs - ut[:, None, :, 2])**2)
            g = 10 ** (-slope * np.log10(d3) / 10)
            home = np.repeat(np.arange(S), 9 * 0 + 3 * 3)[:U] if False else np.repeat(np.arange(S), 3 * 3)
            sig = g[:, home, np.arange(U)]
            sir = 10 * np.log10(sig / (g.sum(1) - sig))
            res[name + "_sir"] = sir.flatten()
        a, b = res["code_sir"], res["patched_sir"]
        q = [5, 50, 95]
        print(f"[F1-api] {scen} num_rings={nr} SIR proxy percentiles {q} code={np.round(np.percentile(a, q), 2)} patched={np.round(np.percentile(b, q), 2)}; "
              f"UTs with |dSIR|>0.1 dB: {(np.abs(a-b) > 0.1).mean()*100:.1f}%, max |dSIR|={np.abs(a-b).max():.2f} dB")
