
import math, torch
import sionna; print("sionna from:", sionna.__file__)
import sionna.sys.topology as T
dt, dev = torch.float64, "cpu"
isd = 500.0

def lattice_coeffs(v):
    # v = m*(isd,0) + n*(isd/2, isd*sqrt3/2)
    n = v[1] / (isd * math.sqrt(3) / 2); m = v[0] / isd - n / 2
    return m, n

def is_lattice(v, tol=1e-6):
    m, n = lattice_coeffs(v)
    return abs(m - round(m)) < tol and abs(n - round(n)) < tol

def min_nn(sites, wraps):
    imgs = (sites[:, None, :] + wraps[None, :, :]).reshape(-1, 2)
    d = torch.cdist(sites, imgs, compute_mode="donot_use_mm_for_euclid_dist")
    d[d < 1e-6] = float("inf")            # 自分自身（ラップ 0）を除外
    return (d.min() / isd).item()

def fixed_wraps(nr):
    w = T._tr38901_wrap_vectors(nr, isd, dt, dev)
    if nr == 1:   # 90° 回す
        return torch.stack([-w[:, 1], w[:, 0]], -1)
    if nr == 2:   # 回転を外す（= 現在の値を -90° 戻す）
        return torch.stack([w[:, 1], -w[:, 0]], -1)
    return w

for nr in [1, 2]:
    sites = T._tr38901_site_positions(nr, isd, dt, dev)
    w_cur, w_fix = T._tr38901_wrap_vectors(nr, isd, dt, dev), fixed_wraps(nr)
    print(f"num_rings={nr} ({sites.shape[0]} sites)")
    print("   現行  ラップベクトルが格子上:", [is_lattice(v.tolist()) for v in w_cur[1:]], f" 最近接サイト距離 = {min_nn(sites, w_cur):.4f}·ISD")
    print("   修正案 ラップベクトルが格子上:", [is_lattice(v.tolist()) for v in w_fix[1:]], f" 最近接サイト距離 = {min_nn(sites, w_fix):.4f}·ISD")
    # 修正案で平面が重複なく敷き詰められるか: 中央クラスタ周辺の格子点がちょうど 1 回ずつ現れるか
    imgs = (sites[:, None, :] + w_fix[None]).reshape(-1, 2)
    R = (nr + 0.5) * isd * 2
    pts = [(m*isd + n*isd/2, n*isd*math.sqrt(3)/2) for m in range(-12, 13) for n in range(-12, 13)]
    pts = torch.tensor([p for p in pts if math.hypot(*p) < R], dtype=dt)
    cnt = (torch.cdist(pts, imgs, compute_mode="donot_use_mm_for_euclid_dist") < 1e-6).sum(-1)
    print(f"   修正案: 半径 {R/isd:.0f}·ISD 内の格子点 {len(pts)} 個 -> 1 回: {(cnt == 1).sum().item()}, 2 回以上(重複): {(cnt > 1).sum().item()}, 0 回: {(cnt == 0).sum().item()}")
    imgs_c = (sites[:, None, :] + w_cur[None]).reshape(-1, 2)
    cnt_c = (torch.cdist(pts, imgs_c, compute_mode="donot_use_mm_for_euclid_dist") < 1e-6).sum(-1)
    print(f"   現行  : 同じ格子点 {len(pts)} 個 -> 1 回: {(cnt_c == 1).sum().item()}, 2 回以上(重複): {(cnt_c > 1).sum().item()}, 0 回(サイトの無い格子点): {(cnt_c == 0).sum().item()}")

# 実害の目安: gen_tr38901_multicell_topology の UT で、仮想 BS の選択と簡易 SIR を比べる
torch.manual_seed(0)
for nr in [1, 2]:
    out, sites = T.gen_tr38901_multicell_topology("uma", 20, 10, 3.5e9, num_rings=nr, return_site_positions=True, precision="double", device=dev)
    ut = out[0]; site_ids = out[8]
    sites = sites.to(dt)
    vb_cur = T._tr38901_virtual_bs_locations(ut, sites, 25.0, T._tr38901_wrap_vectors(nr, isd, dt, dev))[:, ::3, :, :2]
    vb_fix = T._tr38901_virtual_bs_locations(ut, sites, 25.0, fixed_wraps(nr))[:, ::3, :, :2]
    # vb: [batch, num_sites, num_ut, 2]
    d_cur = torch.linalg.norm(ut[:, None, :, :2] - vb_cur, dim=-1)
    d_fix = torch.linalg.norm(ut[:, None, :, :2] - vb_fix, dim=-1)
    diff = (d_cur - d_fix).abs() > 1e-6
    home = torch.arange(sites.shape[0]).repeat_interleave(30)
    # 簡易 SIR: 自サイトのみ serving、PL ∝ d^3.76、アンテナ・シャドウイングなし
    def sir_db(d):
        g = d.clamp_min(10.0) ** -3.76
        s = g.gather(1, home.view(1, 1, -1).expand(g.shape[0], 1, -1)).squeeze(1)
        return 10 * torch.log10(s / (g.sum(1) - s))
    sc, sf = sir_db(d_cur).flatten(), sir_db(d_fix).flatten()
    q = torch.tensor([0.05, 0.5, 0.95], dtype=dt)
    print(f"num_rings={nr}: UT-サイト対で仮想 BS 距離が変わる割合 {diff.float().mean().item()*100:.1f}%  "
          f"| 現行で近すぎる対 {( (d_cur < d_fix - 1e-6)).float().mean().item()*100:.1f}%  "
          f"| 簡易 SIR [dB] 5/50/95%: 現行 {[round(x,2) for x in torch.quantile(sc, q).tolist()]} 修正案 {[round(x,2) for x in torch.quantile(sf, q).tolist()]}")
