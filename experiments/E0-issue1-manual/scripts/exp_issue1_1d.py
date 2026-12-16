
import torch
import sionna; print("sionna from:", sionna.__file__)
import sionna.sys.topology as T
dt, dev, isd = torch.float64, "cpu", 500.0
cd = lambda a, b: torch.cdist(a, b, compute_mode="donot_use_mm_for_euclid_dist")
for nr in [1, 2]:
    S = T._tr38901_site_positions(nr, isd, dt, dev); W = T._tr38901_wrap_vectors(nr, isd, dt, dev)
    imgs_other = (S[:, None] + W[None, 1:]).reshape(-1, 2)
    d = cd(S, imgs_other).min(-1).values / isd
    print(f"num_rings={nr}: per-site nearest image  min={d.min():.4f} median={d.median():.4f} mean={d.mean():.4f} max={d.max():.4f}")
    print("   sorted:", [round(x, 4) for x in sorted(d.tolist())])
