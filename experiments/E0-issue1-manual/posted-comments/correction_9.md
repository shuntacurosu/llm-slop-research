## 訂正: 上記コメントの「HexGrid でグリッド全体がずれる」実害について

上のコメントで私は、`HexGrid(center_loc_type="euclid")` ではグリッド全体が 1 セル（ISD 1 つ）分ずれることを、静かに起きる実害として挙げた。**これは影響を最終的な使われ方まで追っていない過大評価だった。**

独立した検証で指摘を受け、自分でも確かめた。中心が 1 セル違う 2 つのグリッド（offset (1,1) と (1,2)）で、同じ seed から UT を配置した。UT の位置は平行移動するだけで、`wraparound_dist`（3 つ目の出力）は完全に一致した。

訂正後の判定:
- `HexGrid` の経路での影響は**平行移動だけ**で、距離に基づくシミュレーション結果は変わらない。影響が出るのは、絶対位置に依存する使い方だけ（例: 外部の地図やシーンと重ねる場合。未検証）。
- `convert_hex_coord(..., "euclid2offset")` を直接使った場合の誤り（正確な中心でも隣のセルを返す）についての判定は変わらない。

<details><summary>確認スクリプト</summary>

```python
import torch
import sionna
from sionna.phy import config
from sionna.sys import HexGrid, convert_hex_coord
print("sionna from:", sionna.__file__)
isd = 200.0; rad = isd / 3 ** 0.5
outs = {}
for name, kw in [("offset (1,1)", dict(center_loc=(1, 1), center_loc_type="offset")),
                 ("euclid center of (1,2)", dict(center_loc=convert_hex_coord(torch.tensor([1, 2]), "offset2euclid", hex_radius=rad, precision="double").cpu().tolist(), center_loc_type="euclid")),
                 ("offset (1,2) [intended]", dict(center_loc=(1, 2), center_loc_type="offset"))]:
    g = HexGrid(isd=isd, num_rings=1, precision="double", device="cpu", **kw)
    config.seed = 7
    ut, mirror, wd = g(4, 5, 10.0, None, 1.5, 1.5)
    outs[name] = (g.grid[0].coord_offset.tolist(), ut, wd)
    print(f"{name:26s}: grid center offset={g.grid[0].coord_offset.tolist()}")
a, b, c = outs["euclid center of (1,2)"], outs["offset (1,2) [intended]"], outs["offset (1,1)"]
print("euclid-path vs intended: wraparound_dist equal:", torch.allclose(a[2], b[2]), " ut_loc shift (unique):", torch.unique((a[1] - b[1]).round(decimals=6).reshape(-1, 3), dim=0).tolist()[:3])
print("euclid-path vs offset(1,1): wraparound_dist equal:", torch.allclose(a[2], c[2]), " ut_loc equal:", torch.allclose(a[1], c[1]))
```

出力:
```
offset (1,1)              : grid center offset=[1, 1]
euclid center of (1,2)    : grid center offset=[1, 2]
offset (1,2) [intended]   : grid center offset=[1, 2]
euclid-path vs intended: wraparound_dist equal: True  ut_loc shift (unique): [[0.0, 0.0, 0.0]]
euclid-path vs offset(1,1): wraparound_dist equal: True  ut_loc equal: False
```
</details>
