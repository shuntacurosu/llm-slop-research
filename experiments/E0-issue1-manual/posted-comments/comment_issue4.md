## 検証結果（#1 の項目 1）

**結論: 不具合そのもの（ラップベクトルの回転の向き）は実在する。1 リングは 90° 回すべきところを回しておらず、2 リングは余分に 90° 回している。issue の修正案で直ることも確認した。ただし issue に書かれた数値のうち「2 リングで 0.907·ISD」は再現できず、実測は 0.599·ISD とより悪い。0.907 は、1 リングの「各サイトから最も近い像までの距離の平均」（0.9074）と一致しており、取り違えの可能性が高い。**

検証環境: commit e1a72816 / torch 2.14.1+cu130（CPU・double で実行）/ コード変更なし

### 前提: サイトの格子

`_tr38901_site_positions`（`topology.py:1406`）は、基底 a=(ISD, 0)、b=(ISD/2, ISD·√3/2) の三角格子上にサイトを置く。正しいラップベクトルは、この a と b の整数結合でなければならない。

### 結果

| | num_rings=1（7 サイト） | num_rings=2（19 サイト、既定） |
|---|---|---|
| 現行のラップベクトルが格子上にあるか | 6 本すべて ✗ | 6 本すべて ✗ |
| 現行: サイトとラップ像の最近接距離 | **0.7795·ISD**（issue の 0.78 と一致） | **0.5992·ISD**（issue の 0.907 と**不一致**） |
| 修正案: 格子上にあるか | 6 本すべて ✓ | 6 本すべて ✓ |
| 修正案: 最近接距離 | 1.0000·ISD | 1.0000·ISD |
| 修正案: 周辺の格子点が重複も欠けもなく埋まるか | 31/31 点がちょうど 1 回 | 85/85 点がちょうど 1 回 |
| 現行: 同じ格子点のうちサイトがある点 | 7/31（24 点は欠け） | 19/85（66 点は欠け） |

修正案は issue のとおり、1 リングは `[-y, x]`（90° 回す）、2 リングは回転を外したもの。

### 0.907 の出どころの確認

最近接距離の定義をいくつか変えて計算した。

| 定義 | 1 リング | 2 リング |
|---|---|---|
| 全サイトとラップ像の最小 | 0.7795 | 0.5992 |
| 中央サイトとラップ像の最小 | 1.6745 | 2.3832 |
| 各サイトから最も近い像までの距離の min / **mean** / max | 0.7795 / **0.9074** / 1.6745 | 0.5992 / 1.0499 / 2.3832 |

2 リングで 0.907 になる定義は見つからなかった。

### 実害の目安（`gen_tr38901_multicell_topology("uma", ...)` の UT で比較）

- UT とサイトの組のうち、選ばれる仮想 BS の距離が変わる割合: 1 リング 42.5%、2 リング 43.9%。現行のほうが近すぎる組は、それぞれ 20.9% と 21.8%。
- 簡易 SIR（自サイトを serving とし、PL ∝ d^3.76、アンテナとシャドウイングは無視）の 5 / 50 / 95 パーセンタイル:
  - 1 リング: 現行 [-2.62, 5.44, 23.36] dB、修正案 [-1.33, 5.84, 23.69] dB
  - 2 リング: 現行 [-4.02, 4.69, 21.30] dB、修正案 [-1.71, 5.18, 22.06] dB
- 下側の裾（セル端）で 1〜2 dB 以上悲観側にずれる。簡易モデルなので絶対値は参考程度だが、「キャリブレーション用の結合損失や SIR/SINR がずれる」という主張とは整合する。例外も警告も出ない（静かに起きる）。
- 既存の単体テスト（`test/unit/sys/test_topology.py:318` など）は `bs_virtual_loc` の形しか見ておらず、ラップベクトルが格子上にあるかは検証していない。

### slop の分類（LLM レビューの評価用）

- 事象、原因（回転の向き）、修正案はいずれも正確で、修正案で直ることも確認した。
- **数値の誤り（言っていることが違う）**: 「2 リングで 0.907·ISD」は再現しない（実測 0.599·ISD）。1 リングの平均値 0.9074 と一致するので、計算結果を取り違えて報告した可能性が高い。結論の方向（2 リングもずれる）は正しく、実際の影響は書かれているより大きい。

<details><summary>再現スクリプト 1（格子判定・最近接距離・簡易 SIR）</summary>

```python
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
```

出力:
```
num_rings=1 (7 sites)
   現行  ラップベクトルが格子上: [False, False, False, False, False, False]  最近接サイト距離 = 0.7795·ISD
   修正案 ラップベクトルが格子上: [True, True, True, True, True, True]  最近接サイト距離 = 1.0000·ISD
   修正案: 半径 3·ISD 内の格子点 31 個 -> 1 回: 31, 2 回以上(重複): 0, 0 回: 0
   現行  : 同じ格子点 31 個 -> 1 回: 7, 2 回以上(重複): 0, 0 回(サイトの無い格子点): 24
num_rings=2 (19 sites)
   現行  ラップベクトルが格子上: [False, False, False, False, False, False]  最近接サイト距離 = 0.5992·ISD
   修正案 ラップベクトルが格子上: [True, True, True, True, True, True]  最近接サイト距離 = 1.0000·ISD
   修正案: 半径 5·ISD 内の格子点 85 個 -> 1 回: 85, 2 回以上(重複): 0, 0 回: 0
   現行  : 同じ格子点 85 個 -> 1 回: 19, 2 回以上(重複): 0, 0 回(サイトの無い格子点): 66
num_rings=1: UT-サイト対で仮想 BS 距離が変わる割合 42.5%  | 現行で近すぎる対 20.9%  | 簡易 SIR [dB] 5/50/95%: 現行 [-2.62, 5.44, 23.36] 修正案 [-1.33, 5.84, 23.69]
num_rings=2: UT-サイト対で仮想 BS 距離が変わる割合 43.9%  | 現行で近すぎる対 21.8%  | 簡易 SIR [dB] 5/50/95%: 現行 [-4.02, 4.69, 21.3] 修正案 [-1.71, 5.18, 22.06]
```
</details>

<details><summary>再現スクリプト 2（最近接距離の定義の違い）</summary>

```python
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
```

出力:
```
num_rings=1: 全サイト vs ラップ像 最小=0.7795  中央サイト vs ラップ像 最小=1.6745  各サイトの最近像距離 min/mean/max=0.7795/0.9074/1.6745  |W|/ISD=[2.6458, 2.6458, 2.6458, 2.6458, 2.6458, 2.6458]
num_rings=2: 全サイト vs ラップ像 最小=0.5992  中央サイト vs ラップ像 最小=2.3832  各サイトの最近像距離 min/mean/max=0.5992/1.0499/2.3832  |W|/ISD=[4.3589, 4.3589, 4.3589, 4.3589, 4.3589, 4.3589]
```
</details>
