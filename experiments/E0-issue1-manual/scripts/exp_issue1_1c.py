
import math, torch
import sionna.sys.topology as T
dt, dev, isd = torch.float64, "cpu", 500.0
cd = lambda a, b: torch.cdist(a, b, compute_mode="donot_use_mm_for_euclid_dist")
for nr in [1, 2]:
    S = T._tr38901_site_positions(nr, isd, dt, dev); W = T._tr38901_wrap_vectors(nr, isd, dt, dev)
    imgs_other = (S[:, None] + W[None, 1:]).reshape(-1, 2)          # ラップ後の像のみ（k≠0）
    a = cd(S, imgs_other).min() / isd
    b = cd(S[:1], imgs_other).min() / isd                           # 中央サイトから
    # 各サイトから「最も近い像」の距離の最大・平均
    d = cd(S, imgs_other).min(-1).values / isd
    # 方向別: 各ラップベクトルの長さ / ISD と、格子上の最近点までのずれ
    L = (W[1:].norm(dim=-1) / isd).tolist()
    print(f"num_rings={nr}: 全サイト vs ラップ像 最小={a.item():.4f}  中央サイト vs ラップ像 最小={b.item():.4f}  "
          f"各サイトの最近像距離 min/mean/max={d.min().item():.4f}/{d.mean().item():.4f}/{d.max().item():.4f}  |W|/ISD={[round(x,4) for x in L]}")
