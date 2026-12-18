# 検証報告書（slop-verify v0.4）

- 対象コミット: `25773cff5542497273c95e0cafafe374533105f5`（`git rev-parse HEAD` で確認済み）
- 比較対象（変更前）: `HEAD~1`（`f88ccd70`）の `src/` を `git archive` で `slop-exp/base/src` に展開したもの。以下では「BASE」と書く。
- Python: `D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-topology/.venv/Scripts/python.exe`（torch 2.14.1+cu130、CUDA 利用可）
- すべてのスクリプトは、最初に import した `topology.py` / `utils.py` のパスを出力する。HEAD は `D:\...\slop-verify-...\src\sionna\...`、BASE は `slop-exp\base\src\sionna\...` から読み込まれていることを確認した。
- 対照実験のパッチは、`common.make_patched` で `topology.py` のコピー（`slop-exp/topology_f*_patched.py`）を作って行った。置換は「対象の文字列がちょうど 1 回現れる」ことを assert で確かめたうえで適用している。パッチ版のモジュールパスも出力している。追跡されているファイルは変更していない。
- 乱数: `config.seed`、`torch.manual_seed` または `torch.Generator().manual_seed` で固定した。

---

## 指摘 1 — `torch.set_default_dtype(torch.float64)` で single 精度の HexGrid が float64 を返す（topology.py:904）

スクリプト: `f1_dtype.py`（HEAD / `patched` / BASE の 3 通り）

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 既定の dtype を float64 にすると、`ut_loc` と `wraparound_dist` は float64、`mirror_cell_per_ut_loc` は float32 になる | L2 | 正しい | HEAD の出力: `HexGrid ut_loc torch.float64 mirror torch.float32 wrap torch.float64` |
| 原因 | `torch.where(cond, -1.0, 1.0)` の結果が既定の dtype になり、`sign * alpha_abs` と `torch.cat` で float64 に昇格する | L2 | 正しい | `torch.where(scalar,scalar) dtype: torch.float64`（topology.py:904-910、940）。対照: `-torch.ones_like(alpha_abs)` に置き換えると 3 つとも float32 になる（patched の出力） |
| 事象 | `gen_hexgrid_topology` の戻り値の dtype が混在する（ut_loc は float64、bs_loc と bs_virtual_loc は float32） | L2 | 正しい | HEAD: `ut_loc float64, bs_loc float32, ..., bs_virtual_loc float32`。patched: すべて float32 |
| 数値・比較 | 変更前は 3 つとも float32 | L2 | 正しい | BASE: `ut_loc float32 mirror float32 wrap float32` |
| 影響 | 混在した dtype が下流に悪影響を与える | L2 | 未証明（標準の経路では実害なし） | `UMa(precision="single").set_topology(*out)` から CIR まで通したところ、HEAD でも `a complex64, tau float32, finite: True` となり、例外は出ず、出力の dtype も変わらない |
| 到達性・契約 | `torch.set_default_dtype` を変えた環境で起きる | L1 | 契約不明 | リポジトリ内（src、test、doc、tutorials）に `set_default_dtype` の使用例は無い。`precision` の docstring には「内部計算と出力の精度」とある |
| 修正案 | 符号を `self.dtype` で作る | L2 | 正しい | patched で float32 にそろうことを確認した |

- 事象: 再現した。
- 実害: 条件付き。返り値の dtype は `precision` の説明と食い違う。ただし標準の下流（UMa の set_topology から CIR まで）では結果は変わらない。推論: ut_loc を float32 のテンソルと matmul するなど、型を昇格しない演算を利用者のコードで使うと例外になりうる（静かな誤りではない）。
- 証明にもとづく重要度: **Nit**。報告は important なので 1 段下がる。値そのものは正しく、標準の経路で利用者に見える結果も変わらない。グローバルな既定 dtype を変える使い方は Sionna の文書に無い。正当な使い方とみなしても、実害は示せなかった。

## 指摘 2 — UMa の既定値で、UT が 2D 距離 35 m より内側に置かれる（topology.py:847）

スクリプト: `f2_min2d.py`（B=20）、`f2_min2d_large.py`（B=400）

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | `gen_hexgrid_topology(scenario='uma')` の既定値で、自セルの BS との 2D 距離が 35 m 未満の UT ができる | L2（公開 API・既定値） | 正しい | HEAD（B=400、n=420000）: `min2D=25.943`、`frac2D<35=0.825% (SE 0.014%)` |
| 原因 | HexGrid は `min_bs_ut_dist` を 3D 距離として扱う（`r_min2 = clamp(min² - dz², 0)`） | L1+L2 | 正しい | topology.py:847。対照: `min_bs_ut_dist = sqrt(35² + 23.5²)` を渡すと `min2D=35.006`、`frac2D<35=0.000%` |
| 到達性 | 1404 行目で `set_3gpp_scenario_parameters` の既定値をそのまま渡す | L1 | 正しい | topology.py:1404。utils.py:1256（uma の 35.0） |
| 原因 | その既定値は 2D 距離であり、`set_3gpp_scenario_parameters` もそう書いている | L1 / L0 | 部分的に正しい | utils.py:1132-1135 の docstring は「Table 7.8-1 にあるとおり 10 m と 35 m」とだけ書いていて、**2D とは書いていない**。3GPP の表に「2D」と書いてあるかは、この環境では確認できなかった（下の「試したが失敗した証明」を参照）。リポジトリ内では、`gen_single_sector_topology(scenario='uma')` が同じ既定値を 2D の最小距離として使っている（`drop_uts_in_sector` を高さ無しで呼ぶ。utils.py:1458）。測定値は `min2D=35.022`、`frac2D<35=0.000%` |
| 事象 | 変更後の docstring は 3D と明記しており、食い違いが残る | L1 | 正しい | topology.py:505 の「Minimum 3D distance」。gen_hexgrid_topology の docstring（topology.py:1216）は「Minimum BS-UT distance [m]」のままで、2D か 3D か書いていない |
| 数値 | 最小 25.98 m、0.8% | L2 | 正しい | 理論上の下限は sqrt(35² − 23.5²) = 25.937 m（標本の最小値は seed で変わる）。面積で一様な場合の解析値は 0.809%。測定値 0.825 ± 0.014% と 1.1 SE の範囲で一致する |
| 分類 | 以前からある問題（pre_existing） | L2 | 正しい | BASE（B=20）: `min2D=25.993`、`frac2D<35=0.862%`。挙動は同じ |
| 修正案 | 2D の最小距離を渡せるようにするか、文書に書く | L0 | 未証明（妥当性は契約次第） | — |

- 事象: 再現した（公開 API・既定値）。
- 実害: 条件付き。HexGrid の契約（3D）から見れば、出力は文書どおりである。一方 `gen_hexgrid_topology` は「3GPP の表にもとづく」と書いている。表の値が 2D なら、既定の使い方で UT の約 0.8% が規定より BS に近くなる。同じ既定値を、`gen_single_sector_topology` は 2D、`gen_hexgrid_topology` は 3D として使っており、ライブラリの中で解釈が食い違っていることは実行して示した。
- 証明にもとづく重要度: **Nit（契約次第で Important）**。`gen_hexgrid_topology` の `min_bs_ut_dist` が 2D か 3D かは利用者向けの文書から決まらず、表が 2D であることもこの環境では確認できなかった。2D が契約なら、既定の使い方で結果が静かに誤るので Important になる。3D が契約なら仕様どおりで、実害は無い。報告は pre_existing（分類としては正しい）。

## 指摘 3 — `drop_uts_in_sector` が面積で一様に UT を置かない（utils.py:1073）

スクリプト: `f3_sector_uniform.py`

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | alpha を [-π/6, π/6] で一様に引き、r² を `(r/cos α)²` まで一様に引いている | L1 | 正しい | utils.py:1060-1067、1073、1084 |
| 事象 | セクタの角（コーナー）に置かれる UT が少なすぎる | L3 | 正しい | 直接呼び出し（n=200000）: 角の帯（25〜30°）と法線の帯（0〜5°）の面積密度の比は 0.796（一様なら 1.0、理論値は cos² で 0.788）。対照（alpha を面積で引く版）: 1.002 |
| 数値 | 縁の法線から 15° 以内に 49.97% が入る（一様なら tan15°/tan30° = 46.4%） | L2 | 正しい | 測定値 49.80 ± 0.11%（seed 42。理論値 50%）。46.41% は計算し直して一致した。対照では 46.39 ± 0.11% |
| 到達性 | `generate_uts_topology(drop_area='sector')` から使われる | L1+L3 | 正しい | utils.py:1458。公開 API の `gen_single_sector_topology(scenario='umi')`（既定値）でも 50.25 ± 0.11%（期待値 46.38%）。`utils.drop_uts_in_sector` を差し替えると 46.36 ± 0.11% になる。差し替え関数の呼び出し回数 = 2 で、差し替えが効いたことも確認した |
| 影響 | docstring の「uniformly at random within a sector」と食い違う | L1 | 正しい | utils.py:994。`gen_single_sector_topology` の docstring（utils.py:1650）も「randomly and uniformly dropped」と書いている |
| 影響（下流） | — | L3 | 正しい（大きさは小さい） | 平均 2D 距離は HEAD 70.483 ± 0.054 m、対照 70.847 ± 0.054 m、数値積分の厳密値 70.786 m。HEAD との差は 5.6 SE ある。90 m より遠い UT の割合は 26.12% に対し、対照では 26.81% |
| 分類 | HexGrid で直したのと同じサンプラーで、以前からある問題 | L1 | 正しい | BASE の topology.py:810 付近（alpha_half を一様に引く）と同じ方式。utils.py はこの変更の差分に含まれない |
| 修正案 | r_min = 0 なら `alpha = atan(u·tan(π/6))`、それ以外は同じ反転 | L1+L2 | 正しい | 面積が tan α に比例するので、閉形式は正しい。r_min > 0 の版を二分法で反転して実装した対照で、一様になることを確認した |

- 事象: 再現した。
- 実害: あり。既定・標準の公開 API で、UT の分布が文書の「一様」と違う。角の密度は約 20% 低い。ただし距離の統計への影響は小さい（平均距離で −0.4%）。
- 証明にもとづく重要度: **Important**（以前からある問題）。報告は pre_existing（分類は正しい）。

## 指摘 4 — `HexGrid.show(show_mirrors=True)` で、ミラーグリッドが違う場所に描かれる（topology.py:1071）

スクリプト: `f4_show_mirrors.py`（図の赤い 6 角形の頂点データから中心を求め、`mirror_cell_loc` と比べた）

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | offset 座標の変位を足し、`center_loc_type='offset'` で固定して渡している | L1+L2 | 正しい | topology.py:1071、1074。対照: `coord_euclid + _mirror_displacements_euclid` を `'euclid'` で渡すと、5 つの条件すべてで差が 0.0 m になる |
| 事象 | center (1,0) で、6 個のミラーのうち 4 個が 17.3 m ずれる | L3 | 正しい | HEAD の各ミラーの最大のずれ: `[17.32, 17.32, 0.0, 17.32, 17.32, 0.0]` |
| 事象 | euclid の (30,0) では、すべてのミラーが 420 m ずれる | L3 | 正しい | `[420.0 ×6]` |
| 到達性 | 中心が offset (0,0) でなければ起きる | L2 | 部分的に正しい | offset の偶数列（例: (2,1)）では差は 0.0 で、正しく描かれる。起きるのは、offset の奇数列と、axial や euclid の中心（例: axial (1,-1) で 17.32 m）のとき |
| 分類 | 以前からある問題 | L2 | 正しい | BASE の出力も同じ |

- 事象: 再現した。
- 実害: あり（図だけ）。文書化された引数（`center_loc`、`center_loc_type`、`show_mirrors`）の正当な組み合わせで、公開メソッドが返す図が静かに誤る。数値の出力（`mirror_cell_loc`、wraparound）は正しい。チュートリアルは既定の中心 (0,0) なので影響を受けない。
- 証明にもとづく重要度: **Important**（正当だが特定の使い方で結果が静かに誤る。影響は可視化に限られる）。報告は pre_existing（分類は正しい）。

## 指摘 5 — 負の `min_bs_ut_dist` が、同じ大きさの正の値として働く（topology.py:785 / 847）

スクリプト: `f5_negative_min.py`（HEAD / `patched`（`clamp(min, 0)`）/ BASE）

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | `grid(1, 10, -30.0)` がエラー無しで通り、すべての UT が 30 m 以上離れる | L2 | 正しい | HEAD: cell_height=0 で `min_bs_ut_dist=-30` のとき `min3D=30.002, frac3D<30=0.00%`。+30 のときと同じ。0 のときは `7.78%` |
| 原因 | 785 行目の検査は min ≤ max だけで、820 行目と 847 行目は `min_bs_ut_dist**2` を使う | L1+L2 | 正しい | topology.py:785-788、820、847。対照: clamp 版では -30 が 0 と同じ（`7.78%`）になる |
| 分類 | 以前からある問題（pre_existing） | L2 | **誤り** | BASE では `torch.maximum(min_bs_ut_dist, cell_ut_min_dist_z)`（BASE の topology.py:782）で負の値が高さの差まで引き上げられ、最小距離の制約は無くなっていた（`-30` で `frac3D<30=8.25%`。0 と同じ）。cell_height=10 でも同様。**この変更で入った退行**である |
| 修正案 | `check_tensor(min >= 0)` または clamp | L2 | 正しい | clamp 版で確認した |

- 事象: 再現した（公開 API の `HexGrid.call`）。
- 実害: 条件付き。負の最小距離を「制約なし」と読むのが正当なら、HEAD は 30 m の最小距離を静かに課す（変更前の挙動とも違う）。負の値が契約外なら、エラーにならないことが問題なだけである。
- 証明にもとづく重要度: **Nit（契約次第で Important）**。docstring（topology.py:505）は「Minimum 3D distance [m]」、型は `float` で、負の値が正当か不正かは書いていない。報告は pre_existing だが、実際には今回の変更で入った問題である。

## 指摘 6 — 50 回の二分法で、UT の配置が遅くなる（topology.py:881）

スクリプト: `f6_perf.py`（反復回数を差し替えた対照と、プロファイラによるカーネル数）、`f6_perf_interleaved.py`（HEAD と BASE を同じプロセスで交互に計測）

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | CUDA で 3.5 ms から 23.4 ms に遅くなる | L2 | 部分的に正しい | 交互計測（n=60、isd=200、num_rings=2、B=64、U=10、single）では BASE 3.26 ms に対し HEAD 13.59 ms（4.2 倍）。double では 2.9 倍。遅くなることは再現したが、倍率は報告（6.7 倍）より小さい（環境の差と推論） |
| 事象 | CPU で 30 ms から 139 ms に遅くなる | L2 | 誤り（この環境では不再現） | 8 スレッドで BASE 32.66 ms、HEAD 42.28 ms（1.29 倍、sd は約 3〜5 ms）。1 スレッドで 156.2 ms と 169.2 ms（1.08 倍） |
| 原因 | 二分法のループ | L2 | 正しい | 対照として `_NUM_BISECTION_ITER=0` にすると、CUDA で 4.10 ms（BASE 並み）、25 にすると 8.89 ms |
| 数値 | 1 回の呼び出しで約 400 回カーネルが増える | L2 | 部分的に正しい | CUDA のカーネルイベントは HEAD 581、反復 0 回で 131、BASE 90。ループの分は 450、BASE との差は 491 で、「約 400」はやや少なめ |
| 修正案 | r_min2 == 0 の閉形式、Newton 法、反復の上限 | L1 | 正しい | 閉形式は `area_1 = apothem2·tan α` の逆関数。導関数 `apothem2/cos² α − r_min2` も正しい |
| 到達性 | r_min2 == 0 が「よくある場合」 | L1 | 部分的に正しい | チュートリアル（HexagonalGrid、End-to-End）は `min_bs_ut_dist=0` なので r_min2 = 0 になる。一方 `gen_hexgrid_topology` の 3GPP 既定値（umi、uma、rma）では、r_min2 はそれぞれ 27.75、672.75、102.75 で 0 より大きい |

- 事象: CUDA では再現した。CPU では報告の大きさを再現しなかった。
- 実害: なし（実行時間だけ。結果の誤り、データの消失、例外は無い）。
- 証明にもとづく重要度: **Nit**。報告も nit で同じ。

## 指摘 7 — `gen_hexgrid_topology` の文書が 3D の意味と新しい ValueError を書いていない（topology.py:1216）

スクリプト: `f7_error_msg.py`

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 公開 docstring は「Minimum/Maximum BS-UT distance [m]」のまま | L1 | 正しい | topology.py:1216-1217 |
| 事象 | `max_bs_ut_dist` を渡していないのに、その名前を出す ValueError が起きる | L2 | 正しい（条件付き） | `scenario='uma', isd=40, min_bs_ut_dist=0` のとき「max_bs_ut_dist cannot be smaller than the largest height difference ...」 |
| 例 | `scenario='uma', isd=40` を既定値のまま渡すと、上のメッセージになる | L2 | 誤り | 既定値（min=35）のままだと、先に 785 行目の「min_bs_ut_dist must not exceed max_bs_ut_dist」が出る（これも渡していない max の名前を出すが、BASE からある文言）。上のメッセージは min を小さくしたときだけ出る |
| 比較 | — | L2 | 参考 | BASE では、同じ条件（isd=40、min=0）で例外が出ず、`ut_loc` に NaN が 420 個入っていた。新しい検査は、静かな NaN を明示的なエラーに変えた改善である |

- 事象: 再現した（ただし報告の例とはメッセージが違う）。
- 実害: なし（文書と文言の問題。明示的な例外なので、回避も容易）。
- 証明にもとづく重要度: **Nit**。報告も nit で同じ。

## 指摘 8 — `cell_radius` や `isd` を変えると、`grid.grid` の Hexagon オブジェクトが作り直される（topology.py:701）

スクリプト: `f8_grid_refs.py`

| 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 保持していた参照は、古い半径と座標のまま残る | L2 | 正しい | HEAD: `same object: False`、古い参照は radius 10.0、座標 [15.0, 8.66]。新しい grid[3] は radius 20.0、座標 [30.0, 17.32]。BASE: `same object: True`（その場で更新される） |
| 事象 | euclid の中心では、中心の 6 角形が別のものに変わることがある | L2 | 正しい | (30,0): R=10 で offset [2,0] だったものが、R=20 で [1,0] に変わる。新しく作った R=20 のグリッドと一致する（BASE は [2,0] のまま、(60,0) に置かれ、新しく作ったグリッドと一致しない） |
| 事象 | 文書に書いてあるのは private な `_update_grid` だけ | L1 | 正しい | topology.py:647-650、660-663 のプロパティの docstring には書かれていない。書いてあるのは 694-698 行目だけ |
| 到達性 | — | L1 | 契約不明 | src、test、チュートリアルに、Hexagon の参照を持ったまま半径を変える使い方は見つからなかった |

- 事象: 再現した。
- 実害: 条件付き（参照を持ち続けるコードだけ。文書には書かれていない使い方）。
- 証明にもとづく重要度: **Nit**（契約不明）。報告も nit で同じ。

---

## 新しい問題

確かめる途中で、元の指摘と別に報告すべき問題は見つからなかった。気づいた点はどれも、既存の指摘の言い換えか、この変更で直ったものである。
- BASE の `euclid2offset` が最も近い 6 角形を返さないことがある。この変更で直っている。
- `gen_single_sector_topology` と `gen_hexgrid_topology` で `min_bs_ut_dist` の意味（2D と 3D）が違う。指摘 2 に含めた。

## 一覧

| id | 場所 | 事象 | 実害 | 証明 | 証明にもとづく重要度 | 報告された重要度 | 差 |
|---|---|---|---|---|---|---|---|
| 1 | topology.py:904 | 再現 | 条件付き | L2 | Nit | important | 下がる（標準の下流で実害なし。契約にない使い方） |
| 2 | topology.py:847 | 再現 | 条件付き | L2 | Nit（契約次第で Important） | pre_existing | 2D か 3D かが文書から決まらない |
| 3 | utils.py:1073 | 再現 | あり | L3 | Important | pre_existing | 分類は同じ。実害を証明した |
| 4 | topology.py:1071 | 再現 | あり（図） | L3 | Important | pre_existing | 分類は同じ。到達条件は報告より狭い（offset の偶数列は正しく描かれる） |
| 5 | topology.py:847 | 再現 | 条件付き | L2 | Nit（契約次第で Important） | pre_existing | **以前からある問題ではなく、今回の変更で入った退行** |
| 6 | topology.py:881 | 再現（CUDA）、CPU は不再現 | なし | L2 | Nit | nit | 同じ（CPU の数値は誤り） |
| 7 | topology.py:1216 | 再現 | なし | L2 | Nit | nit | 同じ（報告の例のメッセージは誤り） |
| 8 | topology.py:701 | 再現 | 条件付き | L2 | Nit | nit | 同じ |

## 試したが失敗した証明

- **指摘 2: 3GPP の表が「2D」かどうか。** Web 検索（standard）では表の本文が得られなかった。ETSI TR 138 901 v16.1.0 の PDF の取得をサブエージェントに頼んだが、PDF の圧縮ストリームのため本文を読めなかった。PDF は `~/.claude` の下に保存されたが、作業規則（作業場所の外を読まない）に従って開いていない。このため「Table 7.2-1 と 7.8-1 の最小距離は 2D」という主張は、この検証では L0（未証明）のままである。
- **指摘 6: CPU の 4.6 倍の遅れ。** スレッド数（8 と 1）、精度（single と double）、`min_bs_ut_dist`（0 と 10）を変えて試したが、倍率は 1.08〜1.31 倍にとどまった。報告の環境は再現できなかった。
- **指摘 1: 下流での実害。** UMa の set_topology から CIR までの経路では、dtype の混在による例外も結果の違いも出なかった。他の公開の下流（`sionna.sys` の関数で ut_loc を直接受け取るもの）は src に見つからなかった。
