
import sys, warnings
import numpy as np, torch
import sionna, sionna.sys.effective_sinr as _es, sionna.sys.phy_abstraction as _pa, sionna.sys.link_adaptation as _la
print("[import] sionna.sys.effective_sinr =", _es.__file__)
print("[import] sionna.sys.phy_abstraction =", _pa.__file__)
print("[import] sionna.sys.link_adaptation =", _la.__file__)
DEVICES = ["cpu"] + (["cuda:0"] if torch.cuda.is_available() else [])

import math
from sionna.sys import topology as T
dt = torch.float64
for nr in (1, 2):
    sites = T._tr38901_site_positions(nr, 1.0, dt, "cpu"); w = T._tr38901_wrap_vectors(nr, 1.0, dt, "cpu")
    S = sites.shape[0]
    imgs = sites[:, None, :] + w[None, 1:, :]            # [S, 6, 2] images of each site
    flat = imgs.reshape(-1, 2)
    d = torch.cdist(sites, flat)                          # real site -> every image
    per_site = d.min(dim=1).values
    print(f"num_rings={nr}: per-site nearest wrapped image [ISD] (sorted, unique) = {sorted(set(round(x,4) for x in per_site.tolist()))}")
    print(f"   median per-site = {float(per_site.median()):.4f}; mean = {float(per_site.mean()):.4f}")
    # distances between images of the cluster and the real cluster: nearest image to the outermost ring only
    outer = torch.arange(S)[sites.norm(dim=-1) > nr - 0.5]
    print(f"   outermost-ring sites nearest image: min={float(per_site[outer].min()):.4f} max={float(per_site[outer].max()):.4f}")
    # nearest image of *each wrap cluster* (shifted copy of the whole cluster) to the real cluster
    for k in range(1, w.shape[0]):
        dk = torch.cdist(sites, sites + w[k]).min()
        print(f"   cluster copy k={k}: min distance to real cluster = {float(dk):.4f}")
