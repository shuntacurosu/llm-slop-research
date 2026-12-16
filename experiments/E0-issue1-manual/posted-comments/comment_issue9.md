## 検証結果（#1 の項目 6）

**結論: 再現した。実態は issue の記述より広い。中心から少しずれた点だけでなく、`offset2euclid` で作った正確なセル中心でさえ、浮動小数点の誤差と 0 方向への切り捨てで隣のセルになる。公開 API では `HexGrid(center_loc_type="euclid")` を使ったときにグリッド全体が 1 セル分ずれる。既定の `center_loc_type="offset"` や `gen_hexgrid_topology` は影響を受けない。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 主張ごとの判定

| 主張 | 判定 | 根拠 |
|---|---|---|
| 最も近い六角形に丸めず、int32 で切り捨てている | ✅ 正しい | `topology.py:155-156` は `.to(torch.int32)`（0 方向への切り捨て）。負の座標では切り上げになる |
| 偶奇判定に丸める前の値を使っている | ✅ 正しい | `topology.py:153` は `col % 2` を float の `col` で計算している |
| r=1/3 で (1.4999, 0.2887) が (3,0) ではなく (2,0) になる | ✅ 再現 | (3,0) の中心は (1.5, 0.2887)。わずかに手前の点が (2,0) になる |

### issue が触れていない範囲（実際の影響はより広い）

1. **正確なセル中心でも往復で一致しない。** offset → euclid → offset で、-15〜15 の 961 点を調べた。
   - double: isd=200 で 206/961、isd=1732.05 で 298/961 が不一致（主に負の座標）。isd=500 と 5000 は 0。
   - single: isd=1 で 79/961、isd=0.577 で 78/961 が不一致。isd=200、500、5000 は 0。
   - 不一致になるかどうかは、半径と精度の組み合わせ次第（浮動小数点の誤差の向き）で決まる。
2. **中心からわずかにずれた点の判定はほぼ壊れている。** 中心から 1e-6·r ずらしただけで 1528/2000（76%）が元のセルと一致しなかった。0.4·r ずらしても同程度（1551/2000）。
3. **公開 API への波及: `HexGrid(center_loc_type="euclid")`。** `Hexagon.coord_euclid` の setter（`topology.py:349` 以降）は `euclid2offset` →（コメントにある「snap to grid」）→ `offset2euclid` の順に処理する。
   - 正確なセル中心を渡しても、double・isd=200 では 18/81 でグリッドが別のセルに置かれた（例: offset (-3,-4) の中心 → (-2,-4)）。
   - 任意の点を渡すと、`(10, 10)` は (0,0) にスナップされるが、`(-10, -10)` は (0,-1)、つまり euclid (0, -500) にスナップされた。原点から 14 m しか離れていない点なのに、グリッド全体が ISD 1 つ分ずれる。
   - いずれも例外も警告も出ない（静かに起きる）。

### 現実性

- `center_loc_type` の既定は `"offset"` で、`gen_hexgrid_topology` も既定（offset の (0,0)）を使う。**標準の経路では `euclid2offset` は呼ばれず、影響しない。**
- 影響を受けるのは、`convert_hex_coord(..., "euclid2offset")` を直接使う場合と、`HexGrid`/`Hexagon` を euclid 座標で指定する場合。
- docstring は `coord` を「Coordinates of the center of a hexagon」としている。一方、`Hexagon` の setter は任意の点のスナップに使っており、どちらの使い方でも誤る。

### slop の分類（LLM レビューの評価用）

- 事象、原因、例はいずれも正確で、再現した。
- **控えめな報告（過剰の逆）**: 影響は「ずれた点」に限られず、正確な中心でも、また公開 API の `HexGrid(center_loc_type="euclid")` でも起きる。ただし標準の経路では呼ばれないことにも触れていないので、影響範囲の記述は両方向に不足している。

<details><summary>再現スクリプト</summary>

```python
import torch, math, itertools
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import convert_hex_coord

# (1) issue の例
r = 1/3
p = torch.tensor([1.4999, 0.2887])
print("(1) issue例 (1.4999, 0.2887), r=1/3 ->", convert_hex_coord(p, "euclid2offset", hex_radius=r).tolist(),
      " / center(3,0) =", [round(v, 4) for v in convert_hex_coord(torch.tensor([3, 0]), "offset2euclid", hex_radius=r).tolist()])

# (2) 中心点の往復 offset -> euclid -> offset（docstring が想定する使い方）
offs = torch.tensor(list(itertools.product(range(-15, 16), range(-15, 16))), dtype=torch.int32)
for prec in ["single", "double"]:
    for isd in [200.0, 500.0, 1732.0508, 5000.0, 1.0, 1/3*math.sqrt(3)]:
        rad = isd / math.sqrt(3.0)
        e = convert_hex_coord(offs, "offset2euclid", hex_radius=rad, precision=prec).cpu()
        back = convert_hex_coord(e, "euclid2offset", hex_radius=rad, precision=prec).cpu()
        bad = (back != offs).any(-1)
        ex = offs[bad][:3].tolist()
        print(f"(2) {prec:6s} isd={isd:9.4f}: 往復不一致 {int(bad.sum())}/{len(offs)}  例={ex} -> {back[bad][:3].tolist()}")

# (3) 中心から少しずれた点（任意の点の所属セル判定として使った場合）
torch.manual_seed(0)
rad = 1.0
c = offs[torch.randint(len(offs), (2000,))]
e = convert_hex_coord(c, "offset2euclid", hex_radius=rad, precision="double").cpu()
for eps in [1e-6, 0.01, 0.1, 0.4]:
    ang = torch.rand(len(c), dtype=torch.float64) * 2 * math.pi
    q = e + eps * rad * torch.stack([ang.cos(), ang.sin()], -1)
    back = convert_hex_coord(q, "euclid2offset", hex_radius=rad, precision="double").cpu()
    print(f"(3) 中心から {eps:5}*r ずらした点: 元のセルと不一致 {int((back != c).any(-1).sum())}/{len(c)}")


from sionna.sys import HexGrid
for prec in ["single", "double"]:
    for isd in [200.0, 500.0]:
        rad = isd / math.sqrt(3)
        bad, tot, ex = 0, 0, None
        for off in itertools.product(range(-4, 5), range(-4, 5)):
            e = convert_hex_coord(torch.tensor(off), "offset2euclid", hex_radius=rad, precision=prec).cpu().tolist()
            g = HexGrid(isd=isd, num_rings=1, center_loc=e, center_loc_type="euclid", precision=prec)
            got = tuple(g.grid[0].coord_offset.cpu().tolist())
            tot += 1
            if got != off:
                bad += 1; ex = ex or (off, [round(v, 3) for v in e], got)
        print(f"HexGrid(center_loc=正確なセル中心, euclid) {prec:6s} isd={isd}: 別セルに配置 {bad}/{tot}  例: offset {ex[0]} の中心 {ex[1]} -> {ex[2]}" if ex else f"{prec} isd={isd}: 0/{tot}")
# 任意の点（例: 原点からわずかにずれた点）
for p in [(0.0, 0.0), (-0.001, 0.0), (0.0, -0.001), (10.0, 10.0), (-10.0, -10.0)]:
    g = HexGrid(isd=500.0, num_rings=1, center_loc=p, center_loc_type="euclid")
    print(f"HexGrid(center_loc={p}, euclid, isd=500): 中心セル offset={g.grid[0].coord_offset.cpu().tolist()} euclid={[round(v,2) for v in g.grid[0].coord_euclid.cpu().tolist()]}")
```

出力:
```
(1) issue例 (1.4999, 0.2887), r=1/3 -> [2, 0]  / center(3,0) = [1.5, 0.2887]
(2) single isd= 200.0000: 往復不一致 0/961  例=[] -> []
(2) single isd= 500.0000: 往復不一致 0/961  例=[] -> []
(2) single isd=1732.0508: 往復不一致 0/961  例=[] -> []
(2) single isd=5000.0000: 往復不一致 0/961  例=[] -> []
(2) single isd=   1.0000: 往復不一致 79/961  例=[[-15, -15], [-15, -14], [-15, -13]] -> [[-15, -14], [-15, -13], [-15, -12]]
(2) single isd=   0.5774: 往復不一致 78/961  例=[[-15, -15], [-15, -3], [-15, 15]] -> [[-15, -14], [-15, -2], [-15, 14]]
(2) double isd= 200.0000: 往復不一致 206/961  例=[[-15, -10], [-15, -9], [-15, -8]] -> [[-15, -9], [-15, -8], [-15, -7]]
(2) double isd= 500.0000: 往復不一致 0/961  例=[] -> []
(2) double isd=1732.0508: 往復不一致 298/961  例=[[-15, -14], [-15, -7], [-15, 3]] -> [[-15, -13], [-15, -6], [-15, 2]]
(2) double isd=5000.0000: 往復不一致 0/961  例=[] -> []
(2) double isd=   1.0000: 往復不一致 163/961  例=[[-14, -15], [-14, -14], [-14, -13]] -> [[-13, -15], [-13, -14], [-13, -13]]
(2) double isd=   0.5774: 往復不一致 156/961  例=[[-15, -14], [-15, -7], [-15, 3]] -> [[-15, -13], [-15, -6], [-15, 2]]
(3) 中心から 1e-06*r ずらした点: 元のセルと不一致 1528/2000
(3) 中心から  0.01*r ずらした点: 元のセルと不一致 1511/2000
(3) 中心から   0.1*r ずらした点: 元のセルと不一致 1496/2000
(3) 中心から   0.4*r ずらした点: 元のセルと不一致 1551/2000
single isd=200.0: 0/81
single isd=500.0: 0/81
HexGrid(center_loc=正確なセル中心, euclid) double isd=200.0: 別セルに配置 18/81  例: offset (-3, -4) の中心 [-519.615, -700.0] -> (-2, -4)
double isd=500.0: 0/81
HexGrid(center_loc=(0.0, 0.0), euclid, isd=500): 中心セル offset=[0, 0] euclid=[0.0, 0.0]
HexGrid(center_loc=(-0.001, 0.0), euclid, isd=500): 中心セル offset=[0, 0] euclid=[0.0, 0.0]
HexGrid(center_loc=(0.0, -0.001), euclid, isd=500): 中心セル offset=[0, 0] euclid=[0.0, 0.0]
HexGrid(center_loc=(10.0, 10.0), euclid, isd=500): 中心セル offset=[0, 0] euclid=[0.0, 0.0]
HexGrid(center_loc=(-10.0, -10.0), euclid, isd=500): 中心セル offset=[0, -1] euclid=[0.0, -500.0]
```
</details>
