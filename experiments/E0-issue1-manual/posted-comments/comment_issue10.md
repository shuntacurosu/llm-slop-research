## 検証結果（#1 の項目 7）

**結論: 再現した。記述も正確。ただし発生するのは `max_bs_ut_dist` が BS と UT の高さの差より小さいという特殊な入力に限られる。分類「A. 計算結果が静かに狂うもの（優先度高）」は過大で、実態は入力検査の漏れ（重要度は低〜中）。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 主張ごとの判定

| 主張 | 判定 | 根拠 |
|---|---|---|
| `r_max2 = max_bs_ut_dist² - cell_ut_max_dist_z²` が負になる入力を検査していない | ✅ 正しい | `topology.py:788`。直後の `check_tensor`（`topology.py:791` 付近）は `r_min2` 側しか見ていない。`torch.sqrt(r_max2)`（`topology.py:818`）が NaN になる |
| issue の例で、エラーにならずに NaN の UT 位置を返す | ✅ 再現 | `ut_loc` の x と y がすべて NaN（252/378 要素）。z は有限値。例外も警告も出ない |

### 発生条件と現実性

- 条件は「`max_bs_ut_dist` < BS と UT の高さの差の最大値」。つまり、指定した最大 3D 距離が、高さの差だけで既に届かない状態。
- 公開 API の `gen_hexgrid_topology` 経由でも NaN になる。3GPP の既定（UT 高 1.5 m）での境界は `max_bs_ut_dist < bs_height − 1.5` で、UMi なら 8.5 m 未満、UMa なら 23.5 m 未満。
  - `umi, min=5, max=8` → NaN、`umi, min=5, max=9` → 正常、`uma, min=10, max=20` → NaN
- **`max_bs_ut_dist` の既定（None → セル半径）や、ふつうの値では発生しない。** UT が地上にいる場合は幾何的に満たせない要求なので、実質的には利用者の設定ミスにあたる。
- 正しい挙動は、`r_min2` 側と同じように `check_tensor` でエラーにすること。実害は、設定ミスが NaN として下流に流れ、原因の特定が難しくなる点にとどまる。

### slop の分類（LLM レビューの評価用）

- 事象と原因の記述は正確で、例もそのまま再現した。
- **過剰な報告（重要度）**: 発生するのは幾何的に満たせない入力に限られるのに、「計算結果が静かに狂う（優先度高）」に分類している。どの範囲の入力で起きるかが書かれておらず、通常利用でも起きうるように読める。

<details><summary>再現スクリプト</summary>

```python
import torch
from sionna.sys import HexGrid, gen_hexgrid_topology

def nan_count(ut):
    return f"NaN={torch.isnan(ut).sum().item()}/{ut.numel()}"

# issue の例: isd=500, cell_height=25, min/max_bs_ut_dist=10/20, UT 高 0..22.5
g = HexGrid(isd=500, num_rings=1, cell_height=25.)
print("issue例        :", nan_count(g(2, 3, 10., 20., 0., 22.5)[0]))
print("対照 max=None  :", nan_count(g(2, 3, 10., None, 0., 22.5)[0]))
print("対照 max=30    :", nan_count(g(2, 3, 10., 30., 0., 22.5)[0]))

# 公開 API 経由（3GPP 既定: UT 高 1.5 m）。境界は max_bs_ut_dist < bs_height - 1.5
for sc, mn, mx in [("umi", 5., 8.), ("umi", 5., 9.), ("uma", 10., 20.)]:
    out = gen_hexgrid_topology(2, 1, 3, sc, min_bs_ut_dist=mn, max_bs_ut_dist=mx)
    print(f"gen_hexgrid_topology({sc}, min={mn}, max={mx}):", nan_count(out[0]))
```

出力:
```
issue例        : NaN=252/378
対照 max=None  : NaN=0/378
対照 max=30    : NaN=0/378
gen_hexgrid_topology(umi, min=5.0, max=8.0): NaN=252/378
gen_hexgrid_topology(umi, min=5.0, max=9.0): NaN=0/378
gen_hexgrid_topology(uma, min=10.0, max=20.0): NaN=252/378
```
</details>
