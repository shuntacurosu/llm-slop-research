# グループ A2（HexGrid: 指摘 6, 12, 24）

共通事項
- HEAD は e0e5030c9bff2d0a1f6ea73adb020b2336621338 であることを確認した。全スクリプトは CPU（`CUDA_VISIBLE_DEVICES=`）で動かし、import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\topology.py` であることを出力して確かめた。
- 対照実験では、`inspect.getsource(HexGrid.call)` の該当行を書き換え、`topology` の名前空間で exec して monkeypatch した。追跡ファイルは変更していない。どの対照でも、差し替えが効いたことを出力の変化（例外メッセージ `PATCHED:`、値の変化）で確かめた。
- 補足: `src/sionna/sys/topology.py` はスナップショットのコミット e0e5030c では変わっていない（`git log -- src/sionna/sys/topology.py` の最新は「Release v2.1.0」）。直近の差分から見ると、3 件とも既存のコードにある問題である。
- スクリプトと出力: `slop-exp/A2/exp6_dist_constraints.py`（`exp6_output.txt`）、`exp12_uniformity.py`（`exp12_output.txt`）、`exp12b_sir_proxy.py`（`exp12b_output.txt`）、`exp24_wraparound_dist.py`（`exp24_output.txt`）、`exp_new1_min2d.py`（`exp_new1_output.txt`）

---

## 指摘 6: `HexGrid.call` が `r_max2 >= r_min2 >= 0` を確かめていない（topology.py:788）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `r_max2 >= r_min2` を確かめる処理がない | 事象 | L1 | 正しい | topology.py:756-759 は `min_bs_ut_dist <= max_bs_ut_dist` だけ、791-795 は `sqrt(r_min2) <= isd/2` だけを確かめている。なお `r_min2 >= 0` は 782 行（`min_bs_ut_dist = max(min_bs_ut_dist, cell_ut_min_dist_z)`）で常に成り立つので、その部分を確かめる必要はない |
| `r_max2` は最大の高さの差を、`r_min2` は最小の高さの差を引くので、`r_max2 < r_min2` になりうる | 原因 | L1 | 正しい | topology.py:766-779、785、788 |
| 例 cell_height=25、UT 高 1.5–22.5、min=35、max=40 → r_min2=1218.75、r_max2=1047.75 | 数値 | L2 | 正しい | 計算し直した: dz_min=2.5、dz_max=23.5、35²−2.5²=1218.75、40²−23.5²=1047.75（exp6 の出力 1 行目） |
| `distance2` が (1047.75, 1218.75] から引かれる | 事象 | L2 | 正しい | 826 行は `U*(r_max²−r_min2)+r_min2` で、span が負になる。r_max は min(isd/(2cosα)=250 以上, √1047.75=32.37) なので 32.37。実測の d2D は 32.369〜34.910（二乗すると 1047.7〜1218.7） |
| 「全 UT が 35 m の最小距離を破る」 | 事象・数値 | L3 | 部分的に正しい | 距離の定義で結果が変わる。**2D 距離**なら 100% が 35 未満。**3D 距離**（コードは通常の場合に一貫して 3D として扱う。下記）なら 35 未満は 31.5%（HexGrid.call、N=42000）/ 31.7%（gen_hexgrid_topology、N=21000）。加えて、指摘にない **max 超え（3D>40）が 9.1% / 9.3%** あり、[35,40] を外れる UT は計 40.5% / 40.9% |
| max_bs_ut_dist < 23.5 なら `sqrt(r_max2)` が NaN になり、UT 位置がすべて NaN | 事象・数値 | L3 | 部分的に正しい | min=10、max=20 で ut_loc の x,y は 100% NaN だが、**z は NaN にならない**（0%）。wraparound_dist は 100% NaN。gen_hexgrid_topology(uma, min=10, max=20) では ut_loc 要素の 2/3 が NaN、bs_virtual_loc は NaN にならない（argmin が NaN の候補から何かを選ぶ）。境界の max=23.5 では NaN にならず、23.4 でなる。チェック 756 行があるので、min も 23.5 未満にしないとこの条件にならない |
| 到達性（公開 API・既定値） | 到達性 | L3 | 条件付き | 既定の UT 高は全シナリオで min=max=1.5（phy/channel/utils.py:1235-1291）。このとき dz_min=dz_max なので r_max2−r_min2=max²−min²≥0 となり、**NaN でない違反は既定では起きない**。起きるのは利用者が UT 高に幅を指定し、かつ max²−min² < dz_max²−dz_min² のとき（UMa で高さ 1.5–22.5 なら max < 42.08 m）。いずれも docstring にある引数で（topology.py:483-491、gen_hexgrid_topology:1137-1142）、値も型も契約の範囲内。gen_hexgrid_topology(scenario='uma', max_bs_ut_dist=40, max_ut_height=22.5) で再現した |
| 設定は物理的に満たせるか | 到達性 | L2 | — | min35/max40、高さ 1.5–22.5 なら、各高さで 3D 距離 [35,40] を満たす 2D の環状域が必ずある（最小幅 5.01 m、exp6）。満たせないのは、高さとは独立に 2D 距離を 1 つの環状域から引く実装のほうである。一方 NaN の例（max<23.5、BS 25 m・UT 1.5 m）は、最も低い UT の 3D 距離が 23.5 m 以上になるので、**幾何的に満たせない** |
| 修正案: `r_max2 >= r_min2` を確かめる | 修正案 | L2 | 妥当（限界あり） | パッチを当てると、例は `ValueError(PATCHED: ...)` になり、満たせる max=45 は従来どおり動く。ただし、高さごとには満たせる設定まで拒否する。高さを先に引いて UT ごとに r_min2/r_max2 を出す方法のほうが、契約に忠実である（推論） |

対照: max=45（r_max2≥r_min2）では 3D の違反は 0%（N=42000）。既定の高さ（1.5–1.5）で max=40 でも、3D の違反は 0%。

- 事象: 再現（L3。公開 API gen_hexgrid_topology の ut_loc）
- 実害: 条件付き。UT 高に幅を指定し、[min,max] の幅が狭いとき（UMa なら max<42.08 m）、ut_loc の約 4 割が、指定した距離制約を例外も警告もなく外れる。2D の解釈では 100% が min を下回る。NaN になるのは幾何的に満たせない設定のときだけ。
- 証明にもとづく重要度: **Important**。正当だが特定の使い方（docstring にある引数、契約内の値、物理的に満たせる設定）で、利用者に見える ut_loc が例外なしに誤る。これを L3 で示した。NaN の場合は単独なら Nit（幾何的に満たせない）。
- 報告との差: 重要度は同じ（important）。「全 UT が min を破る」は 2D の定義でだけ成り立つ。3D（コードの定義）では 31.5%。max の超過（約 9%）は報告に書かれていない。「全 UT 位置が NaN」は x,y だけで、z は正常。「r_min2>=0」を確かめる必要はない（782 行で保証される）。

---

## 指摘 12: `HexGrid.call` がセクター内で一様に UT を落とさない（topology.py:810-826）

docstring の約束（引用）:
- topology.py:446 「drops users uniformly at random」
- topology.py:494 `ut_loc`: 「dropped uniformly at random within each sector」
- topology.py:820-822 のコメント「To ensure the UT distribution to be uniformly distributed across the sector ...」
- gen_hexgrid_topology、topology.py:1116 「user terminals (UTs) are dropped uniformly at random across the cells」
- チュートリアル HexagonalGrid.ipynb の cell 7「we distribute users uniformly at random within each sector」

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| UT の分布がセクター内で一様でない | 事象 | L3 | 正しい | exp12: HexGrid(isd=1, num_rings=1, double)、4.2M UT、seed 固定。半セクター内の角度 α（辺の法線から測る）で、P(\|α\|<π/12)=0.50040±0.00024。面積一様なら tan(π/12)/tan(π/6)=0.46410。棄却サンプリングによる一様な参照（7.79M 点）は 0.46414±0.00018。公開 API の gen_hexgrid_topology(uma, 既定値, 1.26M UT) でも 0.49962±0.00045（r_min を考えた面積一様の期待値は ≈0.4637）で、差は SE の約 80 倍 |
| 原因: α を一様に引き、r² を [r_min², r_max(α)²] で一様に引くので、面積密度が 1/(r_max(α)²−r_min²) に比例する | 原因 | L1+L2 | 正しい | topology.py:810-813（α 一様）、817-826（r² 一様）。極座標の密度は p(α,r)=(3/π)·2r/(r_max²−r_min²) なので、面積密度は p/r ∝ 1/(r_max²−r_min²)。対照: α を `atan(U·2tan(π/6)−tan(π/6))`（tanα が一様）に差し替えると、P=0.46401±0.00024、密度比 1.0002±0.0030 となり、参照と一致した（差し替え前との差 0.03639、SE 0.00034、z=105.6） |
| r_min≈0 で、辺の法線方向（α=0）の密度は角方向（α=±30°）の約 4/3 | 数値 | L2 | 正しい | 定義ごとに計算し直した。(a) 点の密度比 α=0 / \|α\|=π/6 = (r_max(π/6)/r_max(0))² = 1/cos²(π/6) = **4/3**。MC（ビン幅 π/60）の実測は 1.3169±0.0041。同じビンでの理論値は 1.3135（2×[tan(π/6)−tan(π/6−w/2)]/[2tan(w/2)]）で、整合する。(b) 一様密度に対する比: 法線方向 2√3/π=1.103（+10.3%）、角方向 3√3/(2π)=0.827（−17.3%）。(c) 角度の周辺分布: P(\|α\|<π/12) は 0.500、一様なら 0.464。(d) r_min>0 なら比は大きくなる。UMa の既定値（r_min²=35²−23.5²=672.75、角では √(R²−23.5²)=287.7 で切れる）では (287.7²−672.75)/(250²−672.75)=1.328 |
| 影響: カップリングロスや SINR の統計が偏る | 影響 | L2（proxy） | 部分的に正しい（偏りは小さい） | 利用者に見える ut_loc の統計で、P(r>isd/2)（角の領域）が 0.08646±0.00014、一様なら 0.09322（−7.2%）。E[r]/isd は 0.34963、一様なら 0.35099（−0.39%）。q95(r) は −0.56%。exp12b: HexGrid の wraparound_dist から作った幾何 SIR proxy（d^−3.76、自セル配下、7 セル干渉、20 seed×126000 UT）で、p5 は −1.222 dB、パッチ後 −1.278 dB（**+0.056 dB、SE 0.003、z=20.7**）。p50 は +0.056 dB（z=5.3）。実際の 38.901 チャネルでの SINR の偏りは測っていない（未証明。推論: 大きさは proxy と同程度に小さい） |
| 到達性: 既定・標準の使い方で起きる | 到達性 | L3 | 正しい | HexGrid の既定の呼び出しでも、gen_hexgrid_topology の既定値でも起きる（どちらも公開 API） |
| 修正案: 面積で重み付けした三角形サンプリング、または棄却法 | 修正案 | L2 | 妥当 | tanα を一様にする等価な修正で一様になることを確かめた（r_min=0 の場合）。r_min>0 や √r_max2 で切れる場合は、密度 ∝ r_max(α)²−r_min² で α を引く必要がある（推論） |

- 事象: 再現（L3。公開 API の ut_loc の分布、対照あり、z≫1）
- 実害: あり。既定の使い方で、文書が一様と約束する ut_loc の空間分布が、例外なしに偏る（点の密度に最大 4/3 倍の差）。ただし、下流の幾何 SIR proxy で測った偏りは約 0.05 dB と小さい。
- 証明にもとづく重要度: **Important**。既定の使い方で、利用者に見える出力（ut_loc の分布）が文書の契約から外れることを L3 で示した。下流の指標への影響は小さい（距離の平均で −0.4%、SIR proxy で +0.05 dB）ことも併記する。
- 報告との差: 重要度は同じ。4/3 は r_min=0 での点の密度比として正しい。r_min>0 ではやや大きい。SINR の偏りは、proxy の範囲で方向（楽観側）と大きさ（約 0.05 dB）を確かめた。実チャネルでは未証明。

---

## 指摘 24: `wraparound_dist` は「X-Y 平面の距離」と文書にあるのに、3D ノルムで計算している（topology.py:877）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| docstring は X-Y 平面と書き、コードは 3D ノルム | 事象 | L2 | 正しい | docstring は topology.py:498-500。コードは 877-881 で、`ut_loc` は z を含み（861 行）、`_mirror_cell_loc` は (7,7,3) で cell_height を含む。exp24: max\|wd−3D ノルム\|=0.0、max\|wd−2D ノルム\|=6.63 m |
| 例: cell_height=25、UT 高 1.5、水平 10 m → 25.5 m（文書どおりなら 10 m） | 例・数値 | L2 | 正しい | min=max=√(10²+23.5²) とし、UT 高を 1.5 に固定して水平 10.000002 m に UT を置いた。自セルへの wraparound_dist は 25.539186（理論値 √652.25=25.539186）。2D 化パッチを当てると 10.000002 になる |
| 呼び出し側が 2D と思って高さの差を足すと、二重計上になる | 影響 | L0 | 未証明 | リポジトリ内に wraparound_dist を使う箇所はない。gen_hexgrid_topology は `_` で捨てる（topology.py:1322）。チュートリアルは受け取るだけ。テストは 3D として比べている（test/unit/sys/sys_utils.py:140-160 は z と cell_height を含めてノルムを取り、test_topology.py:225-238 で一致を確かめる） |
| 契約の食い違い | 分類 | L1 | — | 同じ docstring の `mirror_cell_per_ut_loc`（topology.py:495-497）は「located at Euclidean distance ``wraparound_dist`` from each user」と書く。座標は 3D なので、これは 3D と整合する。利用者向けの文書どうしが食い違っていて、テストは 3D 側にある |
| ミラーの選択（argmin）への影響 | 影響 | L2 | 影響なし | 候補ミラーの高さはどれも cell_height なので、dz は候補の間で一定。2D と 3D の argmin は 100% 一致した（exp24）。bs_virtual_loc は変わらない |
| 到達性 | 到達性 | L2 | 条件付き | 既定（cell_height=0、UT 高 0）では 3D と 2D が一致する（差 0.0）。食い違うのは高さを指定したときだけ |
| 修正案: `[..., :2]` でノルムを取る、または docstring を 3D に直す | 修正案 | L2 | 妥当 | 2D 化パッチで 10.0 m になることを確かめた。既存のテスト（3D 前提）とは食い違うので、docstring を直すほうが整合的である（推論） |

- 事象: 再現（L2。公開クラス HexGrid の戻り値が docstring の 1 行と食い違う）
- 実害: 未証明。ライブラリ内に利用箇所はなく、ミラーの選択も変わらない。docstring 自身が 2D と 3D で食い違っている。
- 証明にもとづく重要度: **Nit**。契約不明（docstring どうしの食い違い）。X-Y の記述を正とみなして、利用者がその値を 2D として使うなら Important になりうる。3D（mirror_cell_per_ut_loc の記述とテスト）を正とみなすなら、docstring 1 行の誤りにとどまる。契約次第で Important。
- 報告との差: 同じ（nit）。docstring どうしの食い違いとテストの前提は、報告に書かれていない。

---

## 新規 new-A2-1: HexGrid は `min_bs_ut_dist` を 3D 距離として扱い、既定のドロップで 2D 距離がシナリオの最小値を下回る（topology.py:785）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 既定の gen_hexgrid_topology で、2D の BS–UT 距離がシナリオの最小値を下回る | 事象 | L2 | 正しい | exp_new1（各 42000 UT）: UMi の最小 d2D=5.32 m（<10 m の割合 0.68%）、UMa は 26.0 m（<35 m が 0.85%）、RMa は 21.3 m。3D の最小は、どれも指定値以上 |
| 原因: `r_min2 = min_bs_ut_dist² − dz_min²` で、min を 3D として扱う | 原因 | L1 | 正しい | topology.py:782-785 |
| 同じファイルの別の生成器は、同じ既定値を 2D と書いている | 契約 | L1 | — | topology.py:1803-1804「:param min_bs_ut_dist: Minimum 2D BS-UT distance [m]. If `None`, the standard defaults are 10 m for UMi and 35 m for UMa and RMa.」。set_3gpp_scenario_parameters（phy/channel/utils.py:1132-1133）は Table 7.8-1 を出典に挙げている。HexGrid と gen_hexgrid_topology の docstring は「Minimum BS-UT distance」とだけ書き、2D か 3D かを書いていない |
| 実害（38.901 の距離の有効範囲から外れるなど） | 影響 | L0 | 未証明 | 仕様本文は確かめていない（外部の資料）。チャネルモデルへの影響は測っていない |

- 事象: 再現（L2）。実害: 未証明（契約不明）。重要度: **Nit**。契約次第で Important（2D の契約とみなすなら、既定の使い方で約 0.7〜0.9% の UT が最小距離を下回る）。

---

## 試したが失敗した証明・注意

- exp12 の出力にある「expected binned ratio for code with this bin width: 0.6567」は、端のビンが半分の幅（w/2）であることを正規化し忘れた値である。正しい期待値は 2×0.6567=1.3135 で、実測の 1.3169±0.0041 と整合する。
- exp6 の `assert marker in ... or True` は効いていない（常に真）。パッチが効いたことの確認は、`assert patched != src` と、出力に出る例外メッセージ `PATCHED:` で行った。
- 指摘 12 で、実際の 38.901 チャネル（UMa など）を通した SINR やカップリングロスの偏りは測っていない（計算コストを考えて見送った。実行環境の制約ではない）。代わりに幾何 SIR proxy で測った。
- new-A2-1 の仕様上の定義（TR 38.901 Table 7.8-1 の 2D 距離かどうか）は、外部の資料なので確かめていない。
