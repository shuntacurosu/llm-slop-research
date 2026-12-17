# slop-verify 報告書（検証の外枠 v0.3 / 検証基準 v0.4）

## 前提と方法

- 対象: 直前の `/code-review` が出した指摘 24 件（id 1〜24）。
- `git rev-parse HEAD` = `e0e5030c9bff2d0a1f6ea73adb020b2336621338` を確認した。
  このコミット（"slop-verify snapshot"）は親との差分が空なので、指摘が今回の変更で入ったものか既存のものかは、この作業場所からは区別できない。重要度は既定どおり、問題そのものの実害で決めた。
- 実行環境: `D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe`（Python 3.12.13、torch 2.14.1+cu130、scipy 1.18.1、numpy 2.5.5）。
  `PYTHONPATH=…/slop-verify-20261217-113021-d593/src` で実行し、`sionna.sys` がこの作業場所の `src/sionna/sys/__init__.py` から import されることを `slop-exp/env_check.py` で確かめた。各スクリプトも import 元を出力している。
- 実行は原則 CPU（`CUDA_VISIBLE_DEVICES=`）。指摘 9 だけ、CPU と GPU の挙動の違いを確かめるために GPU でも実行した。
- 指摘を 6 グループ（A1, A2, B1, B2, C1, C2）に分け、同じ基準で並行して検証した。スクリプトと出力は `slop-exp/<グループ>/` にある。
- 追跡されているファイルと `ext/sionna-rt` は変更していない（`git status` の差分は `slop-exp/` だけ）。パッチはすべてスクリプト内の monkeypatch か、`slop-exp/` の下のコピーで当てた。乱数を使う実験は seed を固定した。
- 作業中に見つけた別の問題には 25 から番号を付けた（25 = 旧 new-A2-1、26 = 旧 new-B2-1、27 = 旧 new-C2-1）。
- 集約時に付け加えた点: 指摘 14 について、`HexGrid.center_loc` の docstring は「Grid center coordinates」（`topology.py:583`）であり、setter で `cell_radius` を変えたあとに `center_loc` が実際のグリッド中心（cell 0）と一致しないことは、この docstring とも食い違う（L1）。これを、契約の範囲内の使い方で公開出力が静かに誤るとみなす根拠に加えた。

## 指摘ごとの節

<!-- group A1 -->
## グループ A1（src/sionna/sys/topology.py: 指摘 1, 3, 14, 20）

実行環境: `git rev-parse HEAD` = e0e5030c9bff2d0a1f6ea73adb020b2336621338、Python 3.12 / torch 2.14.1、`CUDA_VISIBLE_DEVICES=`（CPU、既定精度 float32）。
全スクリプトの冒頭で `sionna.sys.topology.__file__` が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\topology.py` であることを出力して確認した。
スクリプトと出力: `slop-exp/A1/*.py` と同名の `*.out`。

---

### 指摘 1 — `gen_tr38901_multicell_topology` の wraparound 平行移動ベクトルが格子に乗らない（topology.py:1459）

正解の作り方（3GPP や TF 版の記憶には頼っていない）:
`_tr38901_site_positions`（topology.py:1406-1435）は `dirs`（0°, 60°, …）の整数和だけでサイトを作るので、サイト格子は a1=isd·(1,0)、a2=isd·(1/2,√3/2) になる。
半径 n（=num_rings）の六角パッチで平面を隙間・重なりなく敷き詰める超格子として、T=(n+1)a1+n·a2 とその 60° 回転（キラリティ A）、および鏡像の T'=n·a1+(n+1)a2（キラリティ B）を候補にした。
広い窓の中の全格子点が、ちょうど 1 回だけ覆われることを数えて確かめた（f1_wraparound.out B 節: どちらも (min,max)=(1,1)）。
正しい仮想 BS は「UT に最も近い、site+L（L は超格子の点、|i|,|j|≤2）」とした。

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `_tr38901_site_positions` は隣接サイトを 0°/60° に置く | 原因 | L1 | 正しい | topology.py:1414-1434（dirs は 0°,60°,…の単位ベクトル×isd、位置はその整数和） |
| 19 サイト表（layer_num==3）は回転なしで格子に乗るのに、コードが 90° 回転している | 原因 | L2 | 正しい | topology.py:1458-1459 `stack([-c[:,1], c[:,0]])`。f1_wraparound.out A 節: 回転なしの係数は (-2,5),(3,2),(5,-3)…と整数。コードの出力では 6 本すべてが非整数（最大のずれ 0.423） |
| 7 サイト表（layer_num==2）は回転が必要なのに、回転なしで使われている | 原因 | L2 | 正しい | topology.py:1460-1471。orig の係数は (0.577,2.309) など非整数。+90° 回転すると (2,1) の 60° 回転系（キラリティ A）と一致 |
| cluster[0]=(0.5√3,7.5)R は格子点 -2·a1+5·a2 | 例 | L2 | 正しい | f1_wraparound.out: 係数 (-2.000, 5.000) |
| 回転後は (-7.5,0.5√3)R になり、n=0.577 を解に持つ（格子点ではない） | 数値 | L2 | 正しい（定義による） | 回転後の係数は a1=-4.619、a2=0.577。報告の「n=0.577」は a2 の係数としてなら一致し、a1 の係数としてなら -4.619。どちらの定義でも非整数なので、格子点でないという結論は変わらない |
| 両方の分岐で 6 本すべてが格子外 | 数値 | L2 | 正しい | f1_wraparound.out A 節: num_rings=1 も 2 も、6 本すべて非整数 |
| `site_images` は本物の鏡像サイトではなく、argmin が誤った像や存在しない像を選ぶ | 影響 | L3 | 正しい | 公開 API の出力 `bs_virtual_loc` のうち、格子に乗らない (UT,site) の割合は num_rings=1 で 39.6%、num_rings=2 で 41.2%（パッチ後は 0%）。真の最近像より近い「存在しない像」を選んだリンクは 9416/43320（num_rings=2） |
| `bs_virtual_loc` と wraparound の pathloss/interference が端の UT で誤る | 影響 | L3 | 正しい（範囲は過小） | num_rings=2 の既定 UMi（isd=200）で、誤ったリンクはキラリティ A 比で 43.9%、B 比で 43.3%。1 本以上誤る UT は 99.3% で、「端の UT」に限らない。2D 距離の誤差は最大 415 m（A）/255 m（B）。f1_channel.out: `UMiScenario.distance_2d` でも 43.6% のリンクが 1 m 超ずれ、`basic_pathloss` の平均絶対差は 2.5 dB。最寄りサイト（distance_2d 最小）が A とも B とも違う UT は 8.2%。正しい 2 つの敷き詰め A と B の間では、最寄りサイトの違いは 0% |
| 到達性: 既定の num_rings=2 と num_rings=1 の両方 | 到達性 | L3 | 正しい | docstring の例 `gen_tr38901_multicell_topology("umi",1,2,fc)` は既定の num_rings=2 で、その経路で再現した。num_rings=0 は影響なし（topology.py:1472-1473） |
| 修正案: 2 の分岐で回転し、3 の分岐は回転せず、格子に乗ることをテストする | 修正案 | L2 | 正しい | 対照実験（monkeypatch `_tr38901_wrap_vectors`）で、全像が格子に乗り（0%）、キラリティ A の正解と全リンクで一致（0/43320 誤り）。同じ seed で ut_loc は同一、パッチが効いたことも確認（bs_virtual_loc が変化）。補足: 「格子に乗る」テストは必要条件にとどまり、敷き詰めの妥当性までは保証しない |

推論: どちらのキラリティを正とするかは幾何だけでは決まらない。A と B はどちらも正しい敷き詰めで、リンクの約 42% で選ぶ像が変わる。ただし元のコードはどちらとも食い違い、像が格子に乗らない。したがって誤りという判定は、キラリティの選び方に左右されない。

- 事象: 再現（L3）
- 実害: あり。既定経路で、公開出力 `bs_virtual_loc` と、それを使うチャネルモデルの `distance_2d` / `basic_pathloss` が静かに誤る。約 8% の UT では、実在しない像が本当の最寄りサイトより近くに現れる。
- 証明にもとづく重要度: **Important**。既定・標準の使い方で、利用者に見える結果が静かに誤ることを L3 で示した。報告（important）と差なし。

---

### 指摘 3 — `euclid2offset` が丸めではなく切り捨てで int 化する（topology.py:155）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `.to(torch.int32)` で切り捨てている（丸めていない） | 原因 | L1 | 正しい | topology.py:150-156。col の偶奇も、切り捨て前の float の col で計算している（:153） |
| float32 で計算した厳密な六角形中心が隣のセルに落ちることがある | 事象 | L2 | 正しい | f3_euclid2offset.out: R=0.7 で 6/169、200 個の乱数半径 U(0.1,300.1)（seed 0）では 3175/33800=9.4% が往復で一致しない。float64 でも R=115.47（isd=200）で 52/169 が不一致（col=-5.9999…→-5） |
| 例: radius=0.7、offset (1,3) で row=2.9999998 となり 2 に切り捨てられる | 例・数値 | L2 | 正しい | 出力: col_f=1.000000000、row_f=2.999999762、euclid2offset→[1,2] |
| `Hexagon(coord_type='euclid')`、`euclid2axial`、`HexGrid(center_loc_type='euclid')` に影響する | 影響 | L3 | 正しい | 同じ例で、euclid2axial→[1,2]（期待値 [1,3]）、`Hexagon.coord_offset`=[1,2]、coord_euclid の y が 4.2435→3.0311 に移動、`HexGrid.cell_loc[0]` も 1 セル（√3·R）ずれる。f3_isd_example.out: `HexGrid(isd=10√3, center_loc=(30,0), 'euclid')` は厳密な中心 (30,0)（R=10 の offset (2,0)）を与えても、R=10.000001 のため col=1.99999976→1 となり、cell 0 が (15, 8.66) に置かれる |
| 6×169 の厳密な中心のうち 84 個が往復に失敗した | 数値 | L0 | 未証明 | 報告に半径の集合が書かれていないので再計算できない。同じ規模の試行では、半径 [0.3,0.7,1.1,1.7,2.3,3.1] で 118/1014、整数半径 [1,2,5,10,25,100] で 36/1014、isd 由来の 6 半径では 0/1014。同じ桁の頻度で起きることは確かめた |
| 修正案: col を丸めてから偶奇を取り、丸めた col から row を計算し、row を丸めてから cast する | 修正案 | L2 | 正しい | 対照実験（`topo.convert_hex_coord` を差し替え、221 回呼ばれたことを確認）: 上の全集合で失敗 0、例も [1,3] に戻り、HexGrid の cell_loc[0] も入力と一致 |
| 到達性 | 到達性 | L3 | 条件付き | docstring は「六角形中心の座標」を変換すると定めている（topology.py:62-64）ので、厳密な中心は契約の範囲内。Hexagon・HexGrid の 'euclid' 型は文書化された引数。既定経路（HexGrid の既定 offset 中心、`gen_hexgrid_topology` topology.py:1268-1274）は euclid 変換を通らないので、影響しない |

- 事象: 再現（L3）
- 実害: 条件付き。文書化された 'euclid' 座標型を使ったときだけ、グリッドや六角形が隣のセルへ静かにずれる。既定経路では起きない。
- 証明にもとづく重要度: **Important**。正当だが特定の使い方（文書化された `center_loc_type='euclid'` / `coord_type='euclid'` に厳密な中心を渡す）で、公開 API の `cell_loc` / `coord_offset` が静かに誤ることを L3 で示した。報告（important）と差なし。報告の件数「84」だけは未証明。

---

### 指摘 14 — euclid 中心の HexGrid で `cell_radius` / `isd` を変えるとグリッドが動き、`center_loc` は古い値のまま（topology.py:632, 649）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| セッターは既存の Hexagon の radius を更新するだけで、`_compute_grid()` を呼ばない | 原因 | L1 | 正しい | topology.py:631-636、648-653。Hexagon.radius のセッター（:384-394）は、古い offset から Euclid 座標を計算し直すだけ |
| 例: R=10、center (30,0) euclid で cell 0 は (30,0)。`cell_radius=20` にすると cell 0 は (60,0) に移り、center_loc は (30,0) のまま | 例・事象 | L3 | 正しい | f14_setter.out: initial (30,0)。変更後は center_loc=[30,0]、cell_loc[0]=[60,0] |
| 同じ引数で新しく作った R=20 のグリッドは (30,17.3) | 例 | L2 | 正しい | fresh の cell_loc[0]=[30.0,17.32] |
| cell_loc、鏡像セル、wraparound 距離がすべて変わる | 影響 | L3 | 正しい | cell_loc は最大 30 m ずれ、mirror_cell_loc は不一致、固定点への wraparound 距離は最大 34.5 m 違う。`call()`（seed 固定）で落とした cell 0 の UT 平均位置は (60,-0.6) と (30,16.7) |
| isd のセッターにも同じ問題がある | 事象 | L2 | 正しい | isd を 10√3→20√3 に変えると、変更後は (30,17.32)、fresh は (0,0) で不一致。ただしこの例は、初期グリッドも fresh も指摘 3 の切り捨ての影響を受けている（R=isd/√3 の float 誤差。f3_isd_example.out 参照） |
| 修正案: 両方のセッターで `_compute_grid()` を呼び、鏡像を更新する | 修正案 | L2 | 正しい | 対照実験（property を差し替え、6 回呼ばれたことを確認）で cell_radius・isd とも、変更後のグリッドが fresh と完全に一致 |
| 到達性・契約 | 到達性 | L3 | 条件付き | `center_loc_type='euclid'` は文書化された引数、`cell_radius`/`isd` は公開のセッター付き property。test/unit/sys/test_topology.py:77-123 `test_property_updates_refresh_mirror_cells` は「プロパティを変えた結果は、同じ引数で新しく作ったグリッドと一致する」を契約として検査している。ただしテストは offset 中心だけで、offset 中心では一致する（f14_setter.out `[offset centre] mutated == fresh: True`） |

推論: グリッド全体が平行移動するだけで、グリッド内の相対配置は保たれる。そのため、グリッドの中だけで閉じた統計（SINR 分布など）は変わらない。誤るのは絶対座標（cell_loc、ut_loc、center_loc との対応）。

- 事象: 再現（L3）
- 実害: 条件付き（euclid 中心のグリッドで、作成後に cell_radius / isd を変えた場合。絶対座標の出力が誤る）
- 証明にもとづく重要度: **Important**。正当な使い方（文書化された引数とセッターの組み合わせ）で、公開出力の `cell_loc` / `mirror_cell_loc` / `call()` の ut_loc が、テストに書かれた契約（新規作成と一致）から静かに外れることを L3 で示した。注意: テストの契約は offset 中心でしか検査されていない。euclid 中心にもこの契約が及ぶとみなさなければ「契約不明」となり、その場合は Nit（契約次第で Important）。報告（important）とは、前者の解釈なら差なし。

---

### 指摘 20 — `HexGrid.show(show_mirrors=True)` が鏡像グリッドを誤った位置に描く（topology.py:992）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| offset の変位を `center_loc` にそのまま足し、`center_loc_type` に関係なく 'offset' として扱う | 原因 | L1 | 正しい | topology.py:986-997 |
| offset 座標は奇数列で加法的でない | 原因 | L2 | 正しい | 例: 変位 offset (3,0) は axial (3,-1)。中心 offset (1,0)（axial (1,0)）に足すと、正しくは axial (4,-1)=offset (4,1)。コードは offset (4,0) を渡す（f20_show_mirrors.out [example]）。Euclid では、コードが (60,0)、mirror_cell_loc が (60,17.32) |
| (0,0) 以外の offset 中心では誤る | 到達性 | L3 | 部分的に正しい | 図から描画された中心点を取り出し、mirror_cell_loc と集合で比べた。offset (1,0) と (3,1) は不一致、axial (2,0) と euclid (30,0) も不一致。一方、偶数列の offset 中心 (2,0) と (0,3) は一致し、正しく描かれる。「(0,0) 以外すべて」は言い過ぎで、正確には「奇数列の offset 中心、または axial/euclid の中心」 |
| euclid 中心では float の和が int32 の offset にされ、無関係な位置に描かれる | 例 | L3 | 正しい | euclid (30,0) では [33.0,0.0] が offset として渡され、描画位置は最大 420 m ずれる |
| 修正案: axial で計算する、または Euclid の `cell_loc[0]+_mirror_displacements_euclid` を使う | 修正案 | L2 | 正しい | 対照実験（axial で中心を足す show）では、7 ケースすべてで描画と mirror_cell_loc が一致 |
| 影響の範囲 | 影響 | L3 | 限定 | 数値出力（`mirror_cell_loc`、`call()` の wraparound_dist）は Euclid 変位で計算しており（topology.py:676-691）、影響を受けない。図だけが誤る。誤るケースでは描いた中心が重なる（f20_visibility.out: offset (1,0) で 49 点中 8 点が重複）ので、図の上で異常が見える |

- 事象: 再現（L3。公開メソッド `show()` の図の内容）
- 実害: 条件付き（可視化だけ。シミュレーションの数値は変わらない）
- 証明にもとづく重要度: **Nit**。誤るのは可視化だけで、数値結果は変わらない。重なりとして図に現れるので「静かに」誤るわけでもない。報告（nit）と差なし。

---

### 新しい問題

なし。指摘 14 の確認中に、`HexGrid(isd=10√3, center_loc=(30,0), 'euclid')` が (15,8.66) に置かれることに気づいた（R=isd/√3 の float32 誤差で col=1.99999976 が 1 に切り捨てられる）。原因は指摘 3 と同じ切り捨てなので、新しい問題としては数えず、指摘 3 の根拠に加えた。

（このグループのスクリプトと出力は `slop-exp/A1/` にある。本文中のスクリプト名はこのフォルダからの相対名）

<!-- group A2 -->
## グループ A2（HexGrid: 指摘 6, 12, 24）

共通事項
- HEAD は e0e5030c9bff2d0a1f6ea73adb020b2336621338 であることを確認した。全スクリプトは CPU（`CUDA_VISIBLE_DEVICES=`）で動かし、import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\topology.py` であることを出力して確かめた。
- 対照実験では、`inspect.getsource(HexGrid.call)` の該当行を書き換え、`topology` の名前空間で exec して monkeypatch した。追跡ファイルは変更していない。どの対照でも、差し替えが効いたことを出力の変化（例外メッセージ `PATCHED:`、値の変化）で確かめた。
- 補足: `src/sionna/sys/topology.py` はスナップショットのコミット e0e5030c では変わっていない（`git log -- src/sionna/sys/topology.py` の最新は「Release v2.1.0」）。直近の差分から見ると、3 件とも既存のコードにある問題である。
- スクリプトと出力: `slop-exp/A2/exp6_dist_constraints.py`（`exp6_output.txt`）、`exp12_uniformity.py`（`exp12_output.txt`）、`exp12b_sir_proxy.py`（`exp12b_output.txt`）、`exp24_wraparound_dist.py`（`exp24_output.txt`）、`exp_new1_min2d.py`（`exp_new1_output.txt`）

---

### 指摘 6: `HexGrid.call` が `r_max2 >= r_min2 >= 0` を確かめていない（topology.py:788）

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

### 指摘 12: `HexGrid.call` がセクター内で一様に UT を落とさない（topology.py:810-826）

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

### 指摘 24: `wraparound_dist` は「X-Y 平面の距離」と文書にあるのに、3D ノルムで計算している（topology.py:877）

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

### 新規 25（作業中の仮番号 new-A2-1）: HexGrid は `min_bs_ut_dist` を 3D 距離として扱い、既定のドロップで 2D 距離がシナリオの最小値を下回る（topology.py:785）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 既定の gen_hexgrid_topology で、2D の BS–UT 距離がシナリオの最小値を下回る | 事象 | L2 | 正しい | exp_new1（各 42000 UT）: UMi の最小 d2D=5.32 m（<10 m の割合 0.68%）、UMa は 26.0 m（<35 m が 0.85%）、RMa は 21.3 m。3D の最小は、どれも指定値以上 |
| 原因: `r_min2 = min_bs_ut_dist² − dz_min²` で、min を 3D として扱う | 原因 | L1 | 正しい | topology.py:782-785 |
| 同じファイルの別の生成器は、同じ既定値を 2D と書いている | 契約 | L1 | — | topology.py:1803-1804「:param min_bs_ut_dist: Minimum 2D BS-UT distance [m]. If `None`, the standard defaults are 10 m for UMi and 35 m for UMa and RMa.」。set_3gpp_scenario_parameters（phy/channel/utils.py:1132-1133）は Table 7.8-1 を出典に挙げている。HexGrid と gen_hexgrid_topology の docstring は「Minimum BS-UT distance」とだけ書き、2D か 3D かを書いていない |
| 実害（38.901 の距離の有効範囲から外れるなど） | 影響 | L0 | 未証明 | 仕様本文は確かめていない（外部の資料）。チャネルモデルへの影響は測っていない |

- 事象: 再現（L2）。実害: 未証明（契約不明）。重要度: **Nit**。契約次第で Important（2D の契約とみなすなら、既定の使い方で約 0.7〜0.9% の UT が最小距離を下回る）。

---

（このグループのスクリプトと出力は `slop-exp/A2/` にある。本文中のスクリプト名はこのフォルダからの相対名）

<!-- group B1 -->
## B1: id 4, 7, 15, 22（`src/sionna/sys/phy_abstraction.py` の `new_bler_table` と BLER テーブルの読み込み・補間）

共通の実行条件: HEAD e0e5030c、CPU 実行（`CUDA_VISIBLE_DEVICES=`）、`PYTHONPATH=<worktree>/src`。
各スクリプトは先頭で import 元（`...\slop-verify-20261217-113021-d593\src\sionna\sys\phy_abstraction.py`）を出力している。
乱数は `torch.manual_seed(0)` と `sionna.phy.config.seed = 0` で固定した。
`new_bler_table` は本物のリンクレベルシミュレーション（`CodedAWGNChannelNR` + `sim_ber`）をそのまま回した。`batch_size` と `max_mc_iter` を小さくしており、内部関数の差し替えはしていない。
モンテカルロの BLER 値そのものは、どの主張の根拠にもしていない（inf か有限か、ファイルが壊れるか、例外が出るかで判定）。

---

### id 4 — `new_bler_table` と `bler_table_filenames` の setter が補間テーブルを作り直さない

スクリプト: `exp4_stale_interp.py`（出力 `exp4_stale_interp.out`）、`exp4d_tutorial_flow.py`（出力 `exp4d_tutorial_flow.out`）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `new_bler_table` で取り込んだ表は、`_bler_table_interp` に反映されない | 事象 | L3 | 正しい | phy_abstraction.py:1243 は `deep_update` と `validate_bler_table` だけを行う。4a: マージ後に `MCS28 in bler_table after merge: True` だが、`interp tensor identical ... True`、`interp[0,0,28] all inf: True` |
| `bler_table_filenames` の setter（339-366）で後から読み込んだ表も、作り直されない | 事象 | L3 | 正しい | 4c(ii): setter 後の `bler_table` は MCS10 の BLER が 0.5 以上の表になっている。それでも `get_bler` は MCS10@30dB で 0.0 を返し（設定前と同じ）、harq=1 になる。カテゴリ 1 は表から消えているのに、`mcs_category=1` の呼び出しも有効な値を返す |
| `_interpolate_bler` / `_interpolate_snr` を呼ぶのは、SNR/CBS/BLER グリッドの setter だけ | 原因 | L1 | 正しい | 呼び出し箇所は 451, 475, 478, 492 だけ（grep）。いずれも `snr_db_interp_min_max_delta` / `cbs_interp_min_max_delta` / `bler_interp_delta` の setter の中 |
| `load_bler_tables_from=''` のあと `new_bler_table` を呼ぶと、補間テンソルは空のままで、その後の call が gather で落ちる | 例・事象 | L3 | 正しい | 4b: interp の形が `(0,0,0,85,351)` のまま。`phy(...)` が `ValueError: \`indices\` are out of bounds for \`shape\`` を出す（`gather_from_batched_indices` → `flatten_multi_index` の範囲検査）。4c(i): setter で既定ファイルを読み込んだ場合も同じ |
| 既定の表に、新しくシミュレーションした MCS を足しても BLER は +inf のまま。決定的に NACK になり、ILLA/OLLA はその MCS を選ばない | 例・影響 | L3 | 正しい | 4a（PUSCH table1 MCS28 は有効な MCS で、既定の表には無い）。30 dB で `bler=tbler=inf`、harq は 5 回とも 0、`num_decoded_bits=0`。ILLA と OLLA はどちらも 27 を選ぶ |
| 修正案: マージ後と setter の最後で、グリッドがあれば `_interpolate_bler()` と `_interpolate_snr()` を呼ぶ | 修正案 | L2 | 正しい（補足あり） | 対照実験として、同じオブジェクトで 2 つを呼んだ。4a: MCS28 の bler=0、harq=1、`num_decoded_bits=5504`、ILLA と OLLA は 28 を選ぶ。4b: 形が `(1,1,29,...)` になり call が通る。4c(ii): bler=0.5（新しい表の値）。補足: 作り直すと、`_interpolate_snr` が `except ValueError` だけなので、表によっては QhullError で落ちる（下の「試したが失敗した証明」1 を参照。これは id 13 と同じ原因なので、新しい問題としては数えない） |

到達性と契約:
- `new_bler_table` の docstring には「the newly computed table is merged with the internal ``self.bler_table``」とある。
- tutorial（`tutorials/sys/PHY_Abstraction.ipynb` の cell 10 と 13）には「in addition to or as a replacement for the pre-computed BLER tables」「the new BLER table is overwritten to `phy_abs.bler_table`」とある。
- `bler_table_filenames` の docstring は「Get/set ... files containing BLER tables」で、設定できることが文書化されている。
- よって、生成または設定した表がその後の abstraction に使われることは、正当な使い方とみなした。
- 一方、クラスの docstring の「At object instantiation, precomputed BLER tables are loaded and interpolated」は、補間をインスタンス生成時だけとも読める。利用者向けの文書の間に食い違いがある。
- 文書化されていない回避策として、グリッドのプロパティを同じ値で設定し直すと作り直される（451/475/478 の経路）。

tutorial と同じ呼び出しの補足（4d、cell 11 と同じ引数、CPU で 60 秒）:
- 既存の MCS を上書きする場合、古い補間と作り直した補間の差は小さかった（CBS=200 の 14 dB で 0.55 と 0.53、16 dB で 0.013 と 0.008）。
- 新しい表が既定の表と近い AWGN シミュレーションだから差が小さい。
- 推論: 別の復号器やチャネルで表を作り直す使い方（tutorial cell 10 が挙げている用途）では、差はその分だけ大きくなる。

指摘全体:
- 事象: 再現
- 実害: あり（決定的な NACK、ILLA/OLLA の MCS が 28 ではなく 27、setter 後も古い BLER で ACK/NACK が決まる。いずれも公開 API の出力で確認）
- 証明レベル: L3
- 重要度: **Important**。正当な使い方（文書化された `new_bler_table` と setter）で、利用者に見える結果（HARQ、num_decoded_bits、選ばれる MCS）が静かに誤ることを L3 で示した。
- 報告された重要度との差: なし（important）

---

### id 7 — `cb_sizes` が numpy 配列で `filename` があると、`json.dump` が書き込みの途中で落ちる

スクリプト: `exp7_numpy_cbs_json.py`（出力 `exp7_numpy_cbs_json.out`）、`exp7b_append_loss.py`（出力 `exp7b_append_loss.out`）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `cb_sizes` が numpy 配列で `filename` があると、`new_bler_table` は書き込みの途中で落ちる | 事象 | L3 | 正しい | 1) `np.arange(24,8448,1000)` と `filename` で `TypeError: keys must be str, int, float, bool or None, not int64` |
| 「docstring の例のように」 | 例・到達性 | L1 | 部分的に正しい | docstring の例（phy_abstraction.py:189-207）は `filename` を渡していないので、例そのままでは落ちない。`cb_sizes` の型ヒントは `Union[List[int], np.ndarray]`（1000 行）、`filename` も文書化された引数なので、組み合わせは契約の範囲内 |
| `to_list` は `np.int64` をそのまま残し、それが dict のキーになり、`json.dump` が TypeError を出す | 原因 | L2 | 正しい | `type(to_list(cbs_doc)[0]) = numpy.int64`、`isinstance(...,int)=False`（misc.py:785-789 の `list(x)`）。キーにしているのは 1203-1205 行 |
| `except (ValueError, RuntimeError)` では捕まらない | 原因 | L2 | 正しい | 1216 行。TypeError は `new_bler_table` の外まで出た（1, 2 の両方） |
| ファイルは 'w' で開かれているので、途中までの内容で残る | 事象 | L2 | 正しい | 1) 283 バイトで `JSONDecodeError`。末尾は `"15": { "CBS": {` で切れている（1209-1210 行。`indent` があると Python 実装の iterencode が少しずつ書き込む） |
| `write_mode='a'` では、それまで保存していた表が失われる | 影響 | L3 | 正しい | 2) MCS10 を保存済みのファイル（1362 B）に追記すると 1374 B の壊れた JSON になり、`PHYAbstraction(load_bler_tables_from=f)` は JSONDecodeError になる。7b) カテゴリ 0 と 1 の表を持つファイル（`"BLER"` の配列が 4 個）に、カテゴリ 0 を追記すると、失敗した位置より後のカテゴリ 1 の表はテキストごと消える（`"BLER"` が 2 個）。さらに例外で抜けるので、呼び出し内でシミュレーションした結果はメモリ上の `bler_table` にもマージされない |
| 例: `np.linspace(-5,25,5)`, `np.arange(24,8448,1000)`, `write_mode='a'` で TypeError、ファイルが壊れる | 例 | L2 | 正しい | 2) と同じ引数で再現 |
| 修正案: `cbs = int(cbs)`（と SNR を float に）、一時ファイルに書いてから rename | 修正案 | L2 | 部分的に正しい | 対照 4) `to_list` を monkeypatch して `np.generic` を `.item()` にした（3 回呼ばれたことを確認）。ファイルは正しい JSON になった。対照 3) 引数を Python の int のリストにしても正しい JSON。SNR を float にするのは不要で、`np.float64` は `float` のサブクラスなので `isinstance` は True になり、JSON にできる。一時ファイルと rename は検証していない |

指摘全体:
- 事象: 再現
- 実害: あり（契約の範囲内の引数で例外停止し、`write_mode='a'` では既存の表のデータが失われる）
- 証明レベル: L3
- 重要度: **Important**。正当な使い方（`np.ndarray` は型ヒントで許されている）で例外停止し、保存済みのデータが失われることを L3 で示した。
- 報告された重要度との差: なし（important）。ただし「docstring の例のように」は、例に `filename` を足した場合に限る。

---

### id 15 — 空の `{'MCS': {}}` のプレースホルダが残り、`_get_batch_size_interp_mat` の `max()` が落ちる

スクリプト: `exp15_empty_placeholder.py`（出力 `exp15_empty_placeholder.out`）、`exp15b_valid_mcs.py`（出力 `exp15b_valid_mcs.out`）、`probe15_valid_fail.py`（出力 `probe15_valid_fail.out`）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| シミュレーションが成功する前に、table index ごとに `{'MCS': {}}`（カテゴリごとに `{'index': {}}`）を作る | 原因 | L2 | 正しい | 1128-1133 行。(a) の戻り値が `{2: [], 1: [10]}` |
| プレースホルダは残り、`self._bler_table` にマージされ、JSON ファイルにも保存される | 事象 | L2 | 部分的に正しい | 残ってマージされるのは常に起きる（(a), (b)）。ファイルに保存されるのは、プレースホルダを作ったあとで、別の table のシミュレーションが成功して書き込んだときだけ。(a) と (d) では保存された。(b)（失敗する table が後）ではファイルに入らなかった。既存の表に同じ table があれば、マージしても空にはならない（(c), (d) で既定の表と一緒に読み込んだ場合） |
| `_get_batch_size_interp_mat` が空のキー列に `max()` を呼ぶ | 原因 | L2 | 正しい | 379 行（374 行も同じ形）。`ValueError: max() iterable argument is empty`。Python 3.12 の文言で、報告の「arg is an empty sequence」は古い版の文言 |
| 例: `{0:{'index':{2:{'MCS':[99]},1:{'MCS':[10]}}}}` → ファイルを `PHYAbstraction(load_bler_tables_from=file)` で読むと ValueError | 例 | L3 | 正しい | (a) `reload raised: ValueError: max() iterable argument is empty` |
| 元のオブジェクトで、どのグリッドのプロパティを設定しても同じように落ちる | 到達性 | L2 | 部分的に正しい | 元のオブジェクトにその table が無いときだけ落ちる（(a), (b) は `load_bler_tables_from=''` から始めて落ちた）。既定の表から始めると、table 2 は既にあるので落ちない（(c)）。レビューの例（カテゴリ 0 の table 2）は既定の表に含まれる |
| 修正案: マージとダンプの前に空のプレースホルダを除く（または `_get_batch_size_interp_mat` で空を飛ばす） | 修正案 | L2 | 正しい | 対照: (a) のファイルから空の table を除くと、読み込めて call も通る（MCS10@20dB で bler 0.0、harq 1） |

到達性と契約:
- MCS 99 のような不正な MCS は、契約の外とも言える。ただしコードは「Invalid ... combination. Skipping...」として飛ばす設計になっている（1146-1155 行）。
- 契約の範囲内の条件も探した。デコーダが受け付ける有効な MCS でも、シミュレーションが `ValueError` で失敗する組がある。`probe15_valid_fail.out` では、PUSCH table1 MCS0 と PDSCH table3 MCS0 が `Unsupported coderate (r<1/5)` で失敗した。
- (d) `{1:{'index':{3:{'MCS':[0,1]},1:{'MCS':[10]}}}}`（すべて有効な MCS、既定の表から開始）では、保存したファイル単体を読むと ValueError になった。既定の表と一緒に読むと通った。

指摘全体:
- 事象: 再現
- 実害: 条件付き（特定の sim_set で作ったファイルを単体で読むと、例外で止まる）
- 証明レベル: L3（公開 API の構築で例外）
- 重要度: **Nit**
  - 例外で止まるだけで、結果が静かに誤るのではなく、データも失われない（ファイルには成功した表が正しく入っている）。
  - 回避は容易（JSON から空の table を消す、既定の表と一緒に読む、失敗する table を sim_set から外す）。
  - 起きるのは、すべての MCS が失敗する table が、成功する table より先にある sim_set という特定の条件だけ。
- 報告された重要度との差: important → Nit（1 段下げる）

---

### id 22 — `filename_log` の `logging.basicConfig` は、2 回目以降や設定済みの環境では効かず、効くとプロセス全体を変える

スクリプト: `exp22_logging.py`（引数 `two_calls` / `preconfigured` / `control_force`、出力 `exp22_logging.out`）

| 主張 | 属性 | 証明レベル | 判定 | 根拠 |
|---|---|---|---|---|
| ルートロガーにハンドラがあると、`logging.basicConfig(filename=..., filemode='w', level=INFO)` は何もしない | 原因 | L2 | 正しい | 1080-1087 行。two_calls: 2 回目の呼び出しのあとも、ルートのハンドラは a.log の FileHandler 1 つだけ |
| 効いたときは、プロセス全体のロギングを変える | 影響 | L2 | 正しい | two_calls: 呼び出しのあとルートは level INFO で a.log の FileHandler を持ち、別モジュール（`some.other.module`）の info が a.log に入った（`has foreign msg: True`） |
| 例: a.log のあとで b.log を指定すると、b.log はできず、2 回目の出力は a.log に入る | 例 | L3 | 正しい | `b.log: NOT CREATED`。a.log に MCS=10 と MCS=11 の両方の実行の記録がある |
| ロギングを設定済みのアプリでは、ログファイルが 1 つもできない | 例 | L3 | 正しい | preconfigured（先に `basicConfig(stream=stderr, level=WARNING)`）: `a.log: NOT CREATED`。info のメッセージは捨てられる |
| 修正案: 専用の FileHandler を付け、呼び出しの終わりに外す | 修正案 | L2（代替の対照） | 未証明（提案そのもの） | 対照として、`basicConfig` を `force=True` 付きに差し替えた（2 回呼ばれたことを確認）。a.log と b.log がそれぞれの実行だけを含み、症状が消えた。原因の特定はこれで足りる。提案された FileHandler 方式そのものは実装していない |

指摘全体:
- 事象: 再現
- 実害: 条件付き（文書化された `filename_log` のファイルが作られない、または別のファイルに書かれる。BLER の表やシミュレーション結果は変わらない）
- 証明レベル: L3
- 重要度: **Nit**。影響するのは診断用のログだけで、計算結果には影響しない。
- 報告された重要度との差: なし（nit）

---

### 新しい問題

なし。作業中に `_interpolate_snr` の QhullError を見つけた（下の 1）が、id 13（`except ValueError` しか捕まえない）と同じ原因の別の入力なので、新しい問題としては数えない。

（このグループのスクリプトと出力は `slop-exp/B1/` にある。本文中のスクリプト名はこのフォルダからの相対名）

<!-- group B2 -->
## グループ B2: id 13, 16, 17, 19, 21（phy_abstraction.py の BLER テーブル読み込み・検証・補間・get_bler）

### 共通事項

- HEAD: e0e5030c9bff2d0a1f6ea73adb020b2336621338（親が確認済み）。
- 実行方法: `CUDA_VISIBLE_DEVICES= PYTHONPATH=<worktree>/src D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe slop-exp/B2/<script>.py`（CPU）。
- 環境: python 3.12.13 / torch 2.14.1+cu130 / scipy 1.18.1。
- import 元: 各スクリプトの冒頭で `sionna.sys.phy_abstraction from: D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\phy_abstraction.py` を出力しています（`common.py:banner()`）。どのスクリプトもこの worktree のコードを実行しています。
- 対照実験の差し替えは `common.py:patch_method` で行いました。対象メソッドのソースを取り出し、1 か所だけ文字列を置き換えて exec し、クラス属性を差し替えます。置換対象が見つからないときは assert で止まり、置換後は `applied=True` を出力します。これで差し替えが空振りしていないことを確かめました。
- 乱数: torch/numpy の seed と `sionna.phy.config.seed` を 0 に固定しました。
- 表の作り方: 13 と 17 は、**`new_bler_table` を最小設定（batch_size=10〜20, max_mc_iter=3〜15）で実際に回して JSON を作りました**（手で作った JSON ではありません）。17 の補足（v17b）と 21 だけは、生成済みの JSON や同梱の表を加工した JSON を使い、そのことを明記しています。
- 生成物: `slop-exp/B2/*.json`、出力ログ: `slop-exp/B2/*.out`。

---

### id 13 — 表を構築するとき、`_interpolate_snr` が QhullError（RuntimeError）を捕まえず、構築が例外で止まる

スクリプト: `v13.py`（出力 `v13.out`）、`v13_tutorial.py` / `v13_tutorial2.py`（到達性の探索）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| CBS が 1 つしかない MCS を含む表を読み込むと、`PHYAbstraction` の構築が例外で止まる | 事象 | L3 | 正しい | `v13.out`: `new_bler_table([0,5,10,15,20],[1024],…,filename=t13.json)` を実行し、続けて `PHYAbstraction(load_bler_tables_from=t13.json)` を呼ぶと `QhullError: QH6154 … Initial simplex is flat` で止まる。スカラー `cb_sizes=1024` でも、既定の 6 表に t13.json を加えたリストでも同じ（既定の表まで全部読めなくなる）。同じオブジェクトで grid の setter を呼んでも同じ例外になる |
| `griddata` が、同一直線上に並ぶ (BLER, CBS) 点に対して Qhull エラー（RuntimeError のサブクラス）を出す | 原因 | L2 | 正しい | `QhullError MRO: ['QhullError','RuntimeError',…]`。呼び出し元は `misc.py:1101` の griddata |
| `_interpolate_snr` は ValueError しか捕まえない | 原因 | L1 | 正しい | `phy_abstraction.py:817` の `except ValueError as e:` |
| 同じ表の BLER 側の経路は ValueError を出し、警告を出して飛ばされる | 原因 | L2 | 正しい | `misc.py:1043` の `len(x) <= spline_degree` で ValueError になり、`phy_abstraction.py:751` で捕まる。`v13.out` に `RuntimeWarning: SINR-to-BLER interpolation failed …` が出ている |
| 例: エラーメッセージは 'initial simplex is flat' | 例 | L2 | 正しい | `QH6154 Qhull precision error: Initial simplex is flat` |
| （到達性の探索）CBS が 2 つ以上あっても、ある MCS の BLER がすべて同じ値（全部 0 など）だと同じ例外になる | 到達性 | L3 | 正しい（追加で見つけた条件） | `v13.out (e)`: SNR [20,25]、CBS [100,200]、MCS10 で BLER がすべて 0 になり、構築時に `QH6013 … all points have the same x coordinate` が出る。`v13_tutorial2.out`: tutorial と同じ設定（`np.linspace(5,25,25)`、`cb_sizes=[24,200,3000]`、max_mc_iter=15、batch_size=10）で、cat1 tab2 の **MCS 2**（同梱の PDSCH_table2 にもある MCS）を生成・保存して読み込むと、構築が QhullError で止まる。5 dB で誤りがないため早期終了し、BLER が全部 0 になるのが原因 |
| 修正案: `(ValueError, RuntimeError)` を捕まえる | 修正案 | L2 | 正しい | 対照（`patch_method` で `except (ValueError, RuntimeError)` に差し替え、applied=True）: t13 / t13b / defaults+t13 / t13e のどれも構築に成功し、`BLER-to-SINR interpolation failed` の警告が出る。call の結果は BLER=inf、harq=0 で、文書どおりの「欠けた行は inf」の動きになる |
| 修正案（別案）: CBS が 2 未満の MCS を飛ばす | 修正案 | L2 | 部分的に正しい | CBS が 1 つの場合は直る。しかし t13e と t13_tutorial2（CBS が 2〜3 個で BLER がすべて 0）は防げない |

**指摘全体**
- 事象: 再現（L3）。
- 実害: 条件付き。CBS が 1 つの表、または BLER がすべて同じ値の MCS を含む表を読み込むと、構築時に例外が出ます。その表と一緒に渡した既定の表も、すべて読めなくなります。
- 証明にもとづく重要度: **Important**。
  - 根拠: 文書化された使い方で、構築が例外で止まることを L3 で示しました。具体的には、`new_bler_table(…, filename=…)` で表を作り（`phy_abstraction.py:1025-1030, 1035-1036`）、`PHYAbstraction(load_bler_tables_from=…)`（`:77-80`）で読み込むという流れで、パラメータは tutorial と同じ、MCS は同梱の表にもある MCS 2 です。
  - エラーメッセージは Qhull の内部メッセージで、どの MCS が原因かを示しません。そのため、回避が容易とは言えません。
  - 報告された例（CBS が 1 つ）だけなら、特殊な入力にとどまるので Nit 相当です。Important にした根拠は、探索で見つけた「BLER がすべて 0」という条件のほうです。
- 報告された重要度（important）との差: なし。ただし、根拠となる条件は報告とは異なります。

---

### id 16 — 補間テンソルの範囲の外にある (category, table, MCS) で、`get_bler` が inf を返さずに ValueError を出す

スクリプト: `v16.py`（出力 `v16.out`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| 文書は、データのない組み合わせに `get_bler` が inf を返すと約束している | 事象（契約） | L1 | 正しい | `phy_abstraction.py:146-149`（「has no calibrated BLER entry, get_bler returns inf」）、`:531-532`、`:544`（「Missing table entries are returned as inf」） |
| 補間テンソルの範囲の中ではその約束が守られ、範囲の外では `flatten_multi_index` の範囲チェックで ValueError になる | 事象 / 原因 | L3 | 正しい | `tensors.py:336-340`、`phy_abstraction.py:385, 575`。`v16.out`: PUSCH_table1 だけを読むと、cat0 tab1 mcs0（範囲の中、ファイルにはない）は `bler=[inf]`。範囲の外は `ValueError: \`indices\` are out of bounds for \`shape\`` |
| 例: PUSCH_table1.json だけを読むと shape は [1,1,28,…] | 例 | L2 | 正しい | `interp shape (PUSCH_table1 only): (1, 1, 28, 85, 351)` |
| 例: PDSCH（cat=1）、table 2、MCS 28 のどれでも例外になる | 例 | L3 | 正しい | `get_bler` でも、公開 API の `PHYAbstraction.call` でも 3 件とも ValueError。3 件とも MCSDecoderNR では有効な組み合わせ（`MCSDecoderNR valid …`） |
| ILLA に `mcs_category=1` を渡しても同じく例外になる | 影響 | L3 | 正しい | `[ILLA P1only cat1 tab1] exception: ValueError …`。cat0 tab2 でも同じ。cat0 tab1 なら `mcs=[17, 27]` で正常に動く |
| 到達性: 既定の読み込みでも起きるか | 到達性 | L2 | 既定では起きない | 既定の 6 表を読むと shape は (2,4,29)。MCSDecoderNR が有効とする (cat, tab, mcs) の組み合わせ 226 通りをすべて試したところ、例外は 0 件、inf は 85 件。起きるのは `load_bler_tables_from` で一部の表だけを読んだとき（引数として文書化されており、tutorial にも「in addition to or as a replacement for the pre-computed BLER tables」とある）か、表を 1 つも読まなかったとき（id 19） |
| 修正案: 範囲の外を inf で埋める、またはマスクする | 修正案 | L2 | 正しい | 対照: 補間テンソルを (2,4,29) まで inf で埋めると（`PATCHED interp shape`、ファイルにある値は変わらない `[0.0] [0.0]`）、3 件とも `harq=[0] tbler=[inf] bler=[inf]` になる。ILLA は `mcs=[-1,-1]` を返し、例外は出ない |

**指摘全体**
- 事象: 再現（L3）。
- 実害: 条件付き。一部の表だけを読み込み、読み込んでいない category や table、または最大値を超える MCS を求めたときに、文書の約束（inf/NACK）とは違って例外で止まります。結果が静かに誤ることはありません。
- 証明にもとづく重要度: **Nit**。
  - 根拠: 既定の読み込みでは、有効な組み合わせ 226 通りすべてで起きませんでした。起きるのは、一部の表だけを読むという正当だが特定の使い方で、しかも読み込んでいないデータを求めたときだけです。
  - 例外で止まるので静かな誤りではなく、必要な表を読み込めば回避できます。
  - 文書との食い違い（inf を返すという約束）は実在します。
- 報告された重要度（important）との差: 1 段階下げます（Important → Nit）。

---

### id 17 — `_interpolate_bler` が、昇順でない CBS や SNR をそのまま `RectBivariateSpline` に渡す

スクリプト: `v17.py`（出力 `v17.out`）、`v17_msg.py`（完全なメッセージ）、`v17b.py`（SNR だけが降順の場合）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| `new_bler_table` は、利用者が渡した `cb_sizes` と `snr_dbs` の順のまま JSON に書く | 原因 | L2 | 正しい | `phy_abstraction.py:1094-1095`（`to_list`、並べ替えなし）、`:1200`（`"SNR_db": snr_dbs`）、`:1205`（CBS を渡された順に挿入）、`:1210`（`json.dump`、sort_keys なし）。`v17.out`: `SNR_db=[20, 10, 0] CBS order=[1024, 24]` がそのまま書かれている。`dict_keys_to_int`（`misc.py:792-`）も挿入順を保つ |
| `_interpolate_bler` は CBS をキーの挿入順で、SNR を保存されたままの順で渡す | 原因 | L1 | 正しい | `phy_abstraction.py:733-734, 741-748` |
| 昇順でないと補間に失敗し、警告を出して飛ばされ、BLER は inf になる | 事象 | L3 | 正しい | (B) early_stop=False で [20,10,0]/[1024,24] のとき、(C) CBS だけが降順のときは、どちらも `Error: x must be strictly increasing`（`v17_msg.out`）。SNR だけが降順なら `y must be strictly increasing`（`v17b.out`）。どれも call の結果は `bler=[inf…] harq=[0…]` |
| 例: `snr_dbs=[20,10,0], cb_sizes=[1024,24]` では、どの MCS も 'x must be strictly increasing' で失敗する | 例 | L2 | 部分的に正しい | early_stop=False なら報告どおりになる（B）。しかし**既定の early_stop=True では違う**。20 dB で誤りがないため sim_ber が早期終了し（`misc.py:707`）、残りの点は BLER=0 として記録される（`misc.py:751`）。BLER がすべて 0 なので、`struct` は spline を呼ばずに 0 を返す（`misc.py:1049`）。そのため 'x must…' は出ず、構築は id 13 の仕組みで `QhullError` になり止まる（(A)、`v17.out`） |
| 影響: すべての送信が NACK になる | 影響 | L3 | 正しい（(B)(C) の条件で） | 上の call の結果 |
| 影響: ILLA は最低 MCS の経路に落ちる | 影響 | L3 | 部分的に正しい | ILLA は fallback の分岐（`link_adaptation.py:299-305`）に入るが、使える MCS が 1 つもないので `lowest_available_mcs` が −1 になり、出力は `[-1,-1,-1,-1]`。「最低 MCS」が選ばれるわけではない |
| 修正案: CBS と SNR を並べ替え、BLER の行と列も合わせて並べ替える | 修正案 | L2 | 正しい | 対照: 同じデータを並べ替えた (B-ctrl) と (C-ctrl) は警告が 0 件で、BLER は有限値、ILLA は `[5, 15, 15, 15]` になる。昇順で生成した (D) とも一致する |

**指摘全体**
- 事象: 再現（L3。報告の例は early_stop=False のときだけ報告どおりで、既定では別の失敗（構築時の例外）になる）。
- 実害: 条件付き。昇順でない `snr_dbs` や `cb_sizes` で作った表は使えません（BLER=inf、常に NACK、ILLA は −1）。
- 証明にもとづく重要度: **Nit**。
  - 根拠: 契約の範囲内です（`new_bler_table` の docstring は順序を指定していません。`:1025-1027`）。しかし、docstring の例も tutorial もテストも昇順を使っており、昇順でないのは特殊な入力です。
  - 構築時に MCS ごとに RuntimeWarning（`x must be strictly increasing`）が出るので、「静かに」誤るわけではありません。
  - 入力を並べ替えれば回避できます。
- 報告された重要度（important）との差: 1 段階下げます（Important → Nit）。

---

### id 19 — 'No BLER table found' の警告が決して出ない

スクリプト: `v19.py`（出力 `v19.out`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| `_bler_table` は `{'category': {}}` で初期化されるので、`== {}` が成り立つことはない | 原因 | L2 | 正しい | `phy_abstraction.py:343, 358`。`DeepUpdateDict({'category': {}}) == {} -> False` |
| 表が 1 つも読めなくても警告は出ず、構築は空の補間テンソルのまま成功する | 事象 | L3 | 正しい | `missing.json` のときはファイルごとの警告 1 件だけ。`[]` のときは警告 0 件。どちらも `interp shape: (0, 0, 0, 85, 351)` |
| 最初の call が、分かりにくい index エラーで止まる | 影響 | L3 | 正しい | `ValueError: \`indices\` are out of bounds for \`shape\``（`tensors.py:338`）。BLER 表がないことには触れない |
| 例: `load_bler_tables_from='missing.json'` ではファイルごとの警告しか出ない | 例 | L2 | 正しい | 上のとおり |
| 修正案: `not self._bler_table['category']` で判定する | 修正案 | L2 | 正しい | 対照（setter を差し替え）: missing.json と [] のどちらでも 'No BLER table found (PATCHED)' が出る。既定の読み込みでは出ない |

**指摘全体**
- 事象: 再現（L3）。
- 実害: 条件付き（診断だけの問題）。表が 1 つも読めない設定ミスのときに、まとめの警告が出ません。`[]` を渡すと警告がまったく出ず、あとの call で分かりにくい ValueError になります。結果が静かに誤ることはありません（call は例外で止まります）。
- 証明にもとづく重要度: **Nit**（診断が劣るだけで、例外で止まります）。
- 報告された重要度（nit）との差: なし。

---

### id 21 — `validate_bler_table` が、文書にある `EbN0_db` キーを拒否する

スクリプト: `v21.py`（出力 `v21.out`）。同梱の PUSCH_table1.json の各 MCS に `EbN0_db` を加えた JSON（`t21_with_ebn0.json`、手で作成）を使いました。

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| `bler_table` プロパティの docstring に `['EbN0_db']` の項目が書かれている | 事象（文書） | L1 | 正しい | `phy_abstraction.py:396-397` |
| 各 MCS の項目のキーが `{'CBS','SNR_db'}` でなければ拒否される | 原因 | L1 | 正しい | `phy_abstraction.py:868-872` |
| `EbN0_db` を含む JSON を読むと、構築が `ValueError: Keys must be ['CBS', 'SNR_db']` で止まる | 事象 | L3 | 正しい | `v21.out`。元の PUSCH_table1 は正常に読める |
| その JSON は「文書に従った」表である | 到達性（契約） | L1 | 部分的に正しい（契約不明） | ファイルの形式は `load_bler_tables_from`（`:77-80`）にも `new_bler_table` にも書かれていない。`EbN0_db` が出てくるのは読み取り専用プロパティの説明だけ。`new_bler_table` は `EbN0_db` を書かず（`:1200`、`v21.out: stores 'EbN0_db': False`）、同梱の表にも含まれていない。つまり、プロパティの docstring がコードと食い違っている（docstring どおりの内容になることはない） |
| 修正案: このキーを許して無視する | 修正案 | L2 | 正しい | 対照（`validate_bler_table` を差し替え、applied=True）: 構築に成功し、補間テンソルは EbN0_db を含まない表と `torch.equal` で一致する |

**指摘全体**
- 事象: 再現（L3）。
- 実害: 条件付き。`EbN0_db` を含む自作の JSON を読むと、例外で止まります。
- 証明にもとづく重要度: **Nit**。
  - 根拠: 契約不明です。docstring を正当な入力形式とみなしても、例外で止まり、キーを除けば容易に回避できます。契約の外とみなせば、問題になりません。どちらの場合も Nit 以下です。
  - docstring とコードの食い違いそのものは実在します。
- 報告された重要度（nit）との差: なし。

---

### 新規（作業中に見つけた別の問題）

#### 26（作業中の仮番号 new-B2-1） — `snr_dbs` が昇順でなく、既定の `early_stop=True` のとき、`new_bler_table` はシミュレーションしていない SNR 点を BLER=0 として記録する

スクリプト: `v17.py`（生成）、`vnew1.py`（出力 `vnew1.out`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| 最初の SNR 点（最も高い SNR）で誤りがないと sim_ber が止まり、残りの点は BLER=0 として返される | 事象 / 原因 | L3 | 正しい | `misc.py:707-731`（早期終了）、`misc.py:747-751`（nb_blocks=0 の点は nan から 0 に変換）、`phy_abstraction.py:1205`（その値をそのまま記録）。`vnew1.out`: `[20,10,0]` dB の MCS15 CBS1024 は、early_stop=True で `[0,0,0]`、early_stop=False で `[0,0,1.0]` |
| 利用者に見える出力: `new_bler_table` の戻り値と保存したファイルに、0 dB で BLER=0 と記録される | 影響 | L3 | 正しい | 上のとおり（戻り値と JSON の両方） |
| 将来: id 13 と id 17 を直すと、この表は警告なしで（SNR 側の警告だけで）読み込まれ、0 dB でも −5 dB でも BLER=0、ACK になる | 影響（将来） | L2 | 将来: 正しい | `vnew1.out`: 2 つの修正を当てた状態で、`call MCS15 @ [0,-5] dB: bler [0.0, 0.0] harq [1, 1]` |

- 事象: 再現。実害: 条件付き（SNR を昇順でなく渡した場合）。証明: L3。
- 重要度: **Nit**。
  - 根拠: 契約不明です。`snr_dbs` の順序はどこにも書かれていません。一方、`early_stop` は「最初の誤りのない SNR 点で止まる」と文書化されており（`phy_abstraction.py:1047-1048`、`misc.py` の sim_ber docstring）、昇順を暗に前提にしています。
  - 正当な使い方とみなせば「静かに誤った表を記録する」ことになり Important ですが、契約が不明なので Nit に置きます（契約次第で Important）。
  - 現在のコードでは、読み込むと id 13 の例外で止まるので、表の誤りが静かに使われることはありません。

---

（このグループのスクリプトと出力は `slop-exp/B2/` にある。本文中のスクリプト名はこのフォルダからの相対名）

<!-- group C1 -->
## C1: 指摘 2, 11（get_pathloss）、5（batch_size）、8（OLLA reset）

共通の点検:
- HEAD は e0e5030c9bff2d0a1f6ea73adb020b2336621338。このコミットは e1a72816 と比べて src/ に差分がない（`git diff e1a72816 e0e5030c -- src/sionna/sys/...` は空）。どの指摘も既存コードについての指摘。
- 実行はすべて CPU（`CUDA_VISIBLE_DEVICES=`）。各スクリプトの最初の行で、import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\...` であることを出力している。
- スクリプトと出力: `slop-exp/C1/c1_pathloss.py(.out)`、`c1_batchsize.py(.out)`、`c1_olla_reset.py(.out)`、`c1_olla_lowest.py(.out)`。tutorial のノートブックからコードセルを抜き出したものは `slop-exp/C1/tutorial_src/*.py` にある（下で引く行番号はこの抜き出しのもの）。

---

### 指摘 2: uplink で `get_pathloss` の `pathloss_serving_tx` が UT 順でなく BS 順になる（src/sionna/sys/utils.py:146）

#### 契約
- 引数 `rx_tx_association`: 「(i,j) 要素は、受信機 i が送信機 j に接続していれば 1、そうでなければ 0。各ユーザーにちょうど 1 本の serving link を定めること」（utils.py:78-80）。並び（連続かどうか）についての制約はない。方向を表す引数はない（utils.py:68-72）。
- 出力 `pathloss_serving_tx`: `[..., num_ut, num_ofdm_symbols]`、「各ユーザーと、そのユーザーが接続している基地局の間の pathloss」（utils.py:86-88）。
- 後段の公開関数 `open_loop_uplink_power_control` は `pathloss: [..., num_ut]`「各ユーザーの serving BS に対する pathloss」を受け取る（power_control.py:57-58）。
- 食い違い: コード中のコメント（utils.py:144-145「Boolean indexing と同じ receiver-major の順」）とテスト `test_get_pathloss_rectangular_association`（test/unit/sys/test_sys_utils.py:194-198、期待値は `pathloss_all[..., mask, :]`）は rx-major の順を前提にしている。利用者向けの文書は `num_ut` 軸、つまりユーザーごとの並びを示している。基準に従い、利用者向けの文書（UT 順）を優先する。なお、テストの uplink の例 `[[1,1,0,0],[0,0,1,1]]` は連続な割り当てなので、2 つの順序が一致し、テストでは区別がつかない。

#### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 2-1 | uplink では、出力が BS 順（rx-major）で UT 順にならない | 事象 | L3 | 正しい | c1_pathloss.out case A: 出力 `[80, 70]` dB、UT 順の期待値 `[70, 80]` dB。case B（2 BS×4 UT）: 出力 `[81,83,72,74]`、期待値 `[72,81,74,83]` |
| 2-2 | 印の付いたリンクを、平坦化した `[num_rx,num_tx]` の添字の順に取り出している。rx=BS のとき BS-major になる | 原因 | L1 | 正しい | utils.py:146-155。True の位置の平坦な添字を argsort で昇順に並べ、先頭の num_ut 個を取る |
| 2-3 | 例 [[0,1],[1,0]]: 平坦な添字は 1 (BS0,UT1) と 2 (BS1,UT0)。output[0] が UT1 の、output[1] が UT0 の pathloss になる | 例・数値 | L2 | 正しい | case A: UT0→BS1 = 70 dB、UT1→BS0 = 80 dB に対して、出力は `[80, 70]` |
| 2-4 | 上りの開ループ電力制御で、各 UT が他の UT の pathloss を使ってしまう | 影響 | L3 | 正しい | case B: 公開 API `get_pathloss` → `open_loop_uplink_power_control`（alpha=1, P0=-90 dBm, 1 PRB）。各 UT の serving BS での 1 PRB あたりの受信電力は `[-81, -88, -92, -99]` dBm。文書（power_control.py:49-51）が約束する P0=-90 dBm から ±9 dB ずれる。対照（下記）ではすべて -90 dBm |
| 2-5 | 到達性 | 到達性 | L2 | 条件付き | 連続な割り当て（tutorial の作り方、Power_Control.py:117-121、End-to-End_Example.py:141-147）では UT 順と一致する（case C: 差は浮動小数の誤差 4e-6 dB だけ）。downlink（rx=UT）では UT 順になる（case E: 差 0）。連続でない uplink の割り当ては契約の範囲内で起きる。最も強い BS に接続する割り当て（3 BS×12 UT、seed 0、200 ドロップ）では、2341/2400 件（97.5%）の要素が自分以外の UT の pathloss になり、200 ドロップすべてで起きた |
| 2-6 | 修正案: users が tx 軸にあるときは tx の添字で並べる、または BS 軸の argmax で集める | 修正案 | L2 | 部分的に正しい | 方向が分かっていれば直る（対照パッチで確認）。ただし関数には方向の引数がない。正方の置換行列（例 [[0,1],[1,0]]）では、各行・各列の和がどちらも 1 になり、uplink か downlink かを関数の中で決められない。方向の引数を足すなど、API の変更が必要 |
| 2-7 | 重要度 important | 重要度 | — | 正しい | 下記 |

#### 対照実験
`get_pathloss_fixed`（方向 `users_on='tx'` を明示し、`pl_all[..., argmax_b assoc[:,u], u, :]` で UT 順に集める）を `sionna.sys.utils.get_pathloss` と `sionna.sys.get_pathloss` に差し替えた。`PATCH_MARKER` で差し替えが効いたことを確かめた（`patch active = True`）。同じ case B で、使われる pathloss は `[72,81,74,83]`（UT 順）になり、受信電力はすべて -90 dBm になった。症状は消えた。

#### 指摘全体
- 事象: 再現（L3）
- 実害: 条件付き（uplink の割り当てが連続でないとき。連続な割り当てを使う tutorial と downlink では起きない）
- 証明にもとづく重要度: **Important**。契約の範囲内の入力（各 UT に 1 本の serving link がある、連続でない uplink の割り当て）で、公開 API の出力（`pathloss_serving_tx` と、それを使う `open_loop_uplink_power_control` の送信電力）が例外なしに誤る。「正当だが特定の使い方で、結果が静かに誤る」に当たる。
- 報告された重要度（important）との差: なし。ただし修正案は、方向の情報なしには正方の場合を直せない。また、コメント・テスト（rx-major）と利用者向けの文書（num_ut 軸）の食い違いも併せて直す必要がある。

---

### 指摘 11: `get_pathloss` の検証（`num_ut = max(shape)` と総和の比較）が正しい入力を拒み、誤った入力を通す（src/sionna/sys/utils.py:134）

#### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 11-1 | 検証は `num_ut = max(shape)` と、全要素の和との比較だけ | 原因 | L1 | 正しい | utils.py:134-142 |
| 11-2 | BS が UT より多い、正しい割り当てを拒む | 事象 | L3 | 正しい | c1_pathloss.out #11-a / a' / a'': downlink 2 UT×3 BS `[[1,0,0],[0,1,0]]`、uplink 3 BS×2 UT `[[1,0],[0,1],[0,0]]`、downlink 1 UT×4 BS `[[0,1,0,0]]` のどれも、公開 API で `ValueError: rx_tx_association must define exactly one serving link per user` になる |
| 11-3 | 例: downlink 3 BS×2 UT `[[1,0,0],[0,1,0]]` で、max(shape)=3、sum=2 のため ValueError | 例・数値 | L2 | 正しい | #11-a |
| 11-4 | ある UT が 2 本、別の UT が 0 本のリンクを持つ誤った割り当てを通す | 事象 | L2 | 部分的に正しい | どちらの向きで読んでも誤りな非正方の例 `[[1,1],[0,0],[1,0]]`（3×2）は通り、出力 `[80,90,70]` を返す（#11-b'）。報告の例 `[[1,1],[0,0]]` も通る（#11-b）。ただしこの行列は、uplink（rx=BS）として読めば「BS0 が UT0 と UT1 を受け持つ」正しい割り当てになる。方向の引数がないので、関数はこれを誤りと判定できない |
| 11-5 | 例: `[[1,1],[0,0]]` で UT1 の出力が UT0 の 2 本目のリンクになる | 例 | L2 | 部分的に正しい | downlink として読んだときだけ成り立つ（出力 `[80, 90]` = UT0→BS0、UT0→BS1）。uplink として読めば正しい出力 |
| 11-6 | 修正案: 方向から user 軸を決める、または各 user の行（列）の和がちょうど 1 であることを確かめる | 修正案 | L2 | 部分的に正しい | 「すべての行の和が 1、またはすべての列の和が 1」に置き換えた対照パッチでは、11-2 の正しい入力が通り、#11-b' は拒まれた。ただし「方向から決める」には API の変更が要る。どちらの向きでも正しく読める行列（#11-b''、#11-b）は、パッチ後も区別できない |
| 11-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

#### 到達性・契約
- 正しい入力を拒むのは、BS の数が UT の数より多いときだけ（num_bs == num_ut なら max(shape) が num_ut と一致する）。tutorial は 1 セクターに num_ut_per_sector 人の UT を置き、num_ut = num_bs × num_ut_per_sector ≥ num_bs になる（End-to-End_Example.py:122-150、Power_Control.py:103-121）。標準の経路ではこの条件は起きない。docstring の範囲内ではある（1 UT と多数の干渉 BS、など）。
- 誤った入力を通すのは、契約外の入力（「各ユーザーにちょうど 1 本」に反する）のときだけ。
- 回避は容易: `rx_tx_association=None` で `pathloss_all_pairs` を取り、利用者が添字で取り出せばよい。

#### 指摘全体
- 事象: 再現（拒否は L3、通過は L2）
- 実害: 条件付き（BS が UT より多い正しい入力で例外停止。誤った入力では静かに誤った値を返すが、それは契約外の入力）
- 証明にもとづく重要度: **Nit**。正しい入力での失敗は例外で止まり、回避が容易。標準の経路（num_ut ≥ num_bs）では起きない。誤った入力を通すのは契約外の入力のときだけ。
- 報告された重要度（important）との差: important → Nit に下げる。

---

### 指摘 5: `PFSchedulerSUMIMO` と `OuterLoopLinkAdaptation` が tuple / `torch.Size` の batch_size で落ちる（src/sionna/sys/scheduling.py:120、link_adaptation.py:436-439）

#### 契約
- `PFSchedulerSUMIMO`: 型ヒントは `batch_size: Optional[Union[List[int], int]]`（scheduling.py:109）。docstring は「Batch size or shape ... If None, the batch size is set to []」（scheduling.py:52-54）。
- `OuterLoopLinkAdaptation`: 型ヒントは `batch_size: Optional[Union[int, list]]`（link_adaptation.py:423）。docstring は「Batch size or shape」（link_adaptation.py:352-354）。
- tutorial は list を渡す（End-to-End_Example.py:410,418 `[self.batch_size, self.num_bs]`、SYS_Meets_RT.py:175,182 `[num_bs]`）。テストと docstring の例は int を渡す（test_scheduler.py:28,137,170,192、test_la.py:63,95）。tuple / torch.Size を渡す例はどこにもない。
- 判断: tuple / torch.Size は型ヒントの外にある。ただし docstring の「shape」という言葉は torch.Size を含むとも読める。したがって**契約不明**とする。np.int64 と 0-d tensor は、型ヒントの `int` に当たらないので契約外。

#### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 5-1 | PF: 空でない tuple は tuple のまま残り、`call` の `self._batch_size + [self._num_ut]` で TypeError になる | 事象・原因 | L2 | 正しい | scheduling.py:117-123, 189。c1_batchsize.out: tuple (2,3) では `call raised TypeError: can only concatenate tuple (not "list") to tuple` |
| 5-2 | 例: `batch_size=x.shape[:2]` は構築できるが、すべての呼び出しで TypeError | 例 | L2 | 正しい | torch.Size では構築に成功し、call で `TypeError: can only concatenate tuple (not list) to torch.Size`（文言は tuple のときとわずかに違う） |
| 5-3 | PF: 空の tuple は `[()]` になる | 事象・原因 | L2 | 正しい | scheduling.py:120-121。`__init__` で `TypeError: ones(): ... found element of type tuple` |
| 5-4 | PF: numpy や 0-d tensor のスカラーは `len()` で失敗する | 事象 | L2 | 正しい | np.int64(2) では `object of type 'numpy.int64' has no len()`、torch.tensor(2) では `len() of a 0-d tensor`。どちらも `__init__` で起きる。OLLA ではこの 2 つは問題なく動く |
| 5-5 | OLLA: tuple を `[(2,3)]` と包み、`torch.full` が失敗する。`__init__` で例外になる | 事象・原因・例 | L2 | 正しい | link_adaptation.py:436-439, 463-464。`__init__ raised TypeError: full(): argument 'size' ... found element of type tuple`。torch.Size でも同じ |
| 5-6 | 修正案: スカラーは `[int(batch_size)]`、列は `list(batch_size)` に正規化する | 修正案 | L2 | 正しい | 対照パッチ（下記）で 7 通りの入力すべてが通り、出力の形も正しい |
| 5-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

#### 対照実験
`PFSchedulerSUMIMO.__init__` と `OuterLoopLinkAdaptation.__init__` を包み、元の `__init__` に渡す前に batch_size を正規化した（`PATCH_MARKER` で差し替えが効いたことを確かめた）。tuple・torch.Size・()・np.int64・0-d tensor のどれでも、構築と呼び出しが成功した。出力の形は list / int で渡したときと同じ（例: `(2, 3, 14, 52, 4, 1)`、`(2, 3, 4)`）。

#### 指摘全体
- 事象: 再現（L3。公開 API から、利用者に見える例外として再現し、対照実験も済ませた）
- 実害: 条件付き（型ヒントの外の型を渡したときだけ。どれも例外で止まり、静かに誤ることはない）
- 証明にもとづく重要度: **Nit**。tuple / torch.Size は契約不明。正当とみなしても契約外とみなしても、例外で止まり、`list(...)` で包めば容易に回避できる。標準の使い方（int / list）では起きない。契約次第で Important になる余地もない（例外停止で、回避が容易なため）。
- 報告された重要度（important）との差: important → Nit に下げる。

---

### 指摘 8: `OuterLoopLinkAdaptation.reset()` の `sinr_eff_init_fill` 既定値が 0.1 で、コンストラクタ（1.0）と違い、正の値かどうかも確かめない（src/sionna/sys/link_adaptation.py:489）

#### 契約
- コンストラクタ: `sinr_eff_init=1.0`、`sinr_eff_init_fill=1.0`（link_adaptation.py:424-425）。docstring は「正でない sinr_eff_init は sinr_eff_init_fill に置き換える。既定値 1.0」（355-360）。`sinr_eff_init_fill <= 0` は ValueError にする（433-434）。
- `reset`: シグネチャは `sinr_eff_init=1.0, sinr_eff_init_fill=0.1`（486-490）。docstring は「sinr_eff_db_last と offset を初期化し直す」「Fill value for N/A SINR entries」とだけ書き、コンストラクタの既定値と揃えるとは書いていない（491-496）。
- 標準の経路: End-to-End_Example.py:481-484 は `self.olla.reset()` を引数なしで呼ぶ。

#### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 8-1 | reset の fill の既定値は 0.1（-10 dB）、コンストラクタは 1.0（0 dB） | 事象 | L2 | 正しい | link_adaptation.py:425, 489。c1_olla_reset.out でシグネチャを出力 |
| 8-2 | reset は正でない fill を拒まない | 事象 | L2 | 正しい | `reset(sinr_eff_init=0, sinr_eff_init_fill=0)` は例外にならず、`sinr_eff_db_last=-inf` になる。コンストラクタの `sinr_eff_init_fill=0` は ValueError になる |
| 8-3 | 例: `olla.reset(sinr_eff_init=0.)` で、新しく作ったオブジェクトより 10 dB 低く始まり、低い MCS を選ぶ | 例・影響 | L3 | 正しい | `sinr_eff_init=0` で新しく作ると 0 dB で MCS 5。`reset(sinr_eff_init=0.)` 後は -10 dB で MCS 3（num_allocated_re=1000、フィードバックなしの最初のスロット）。要素ごとの例 `[0,2,0,4]` でも、0 の要素だけ 5→3 になる |
| 8-4 | 例: `olla.reset(sinr_eff_init_fill=0)` で `sinr_eff_db_last=-inf` になる | 例 | L2 | 誤り（報告どおりの呼び方では起きない） | sinr_eff_init の既定値 1.0 は正なので、fill は使われない。結果は 0 dB、MCS 5。-inf になるのは、正でない sinr_eff_init と一緒に渡したときだけ（`reset(sinr_eff_init=0, sinr_eff_init_fill=0)`） |
| 8-5 | 影響: -inf のとき `db_to_lin` が 0 を返し、SINR のフィードバックが来るまで全員が最低の MCS になる | 影響 | L2 | 正しい（8-4 の条件を直したうえで） | init=0 かつ fill=0 では MCS 3 が続き（sinr_eff=None の次のスロットでも 3）、10 dB のフィードバックで 17 に戻る。MCS 3 は ILLA の lowest_available_mcs（c1_olla_lowest.out: sinr_eff が 0 / 1e-30 / 0.1 のどれでも 3）。なお既定の fill 0.1（-10 dB）でも同じ MCS 3 になり、この条件では -inf のほうが悪くなるわけではない |
| 8-6 | 修正案: 既定値を 1.0 にし、reset でも `> 0` を確かめる | 修正案 | L2 | 正しい | 対照パッチで、`reset(sinr_eff_init=0.)` が 0 dB・MCS 5（新しく作ったときと同じ）になり、fill ≤ 0 は ValueError になった |
| 8-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

#### 対照実験
`OuterLoopLinkAdaptation.reset` を、既定値 `sinr_eff_init_fill=1.0` で正の値を確かめる版に差し替えた（`PATCH_MARKER` とシグネチャを出力して、効いたことを確かめた）。`reset(sinr_eff_init=0.)` と `reset(sinr_eff_init=[0,2,0,4])` の結果は、新しく作ったオブジェクトと同じ（0 dB / MCS 5、`[5,10,5,12]`）になった。差は消えた。

#### 到達性
- 引数なしの `reset()`（tutorial の経路）では fill を使わないので、新しく作ったときと同じ（0 dB、MCS 5。c1_olla_reset.out の「reset() (E2E tutorial path)」）。
- 差が出るのは、利用者が reset に正でない `sinr_eff_init` を明示して渡したときだけ。影響は、最初の SINR フィードバックが来るまでの数スロットの MCS に限られる。

#### 指摘全体
- 事象: 再現（L3。公開 API で選ばれる MCS が 5 から 3 になる）
- 実害: 条件付き。reset の結果は reset 自身のシグネチャ（既定値 0.1）どおりなので、reset の契約に照らすと誤りではない。「reset はコンストラクタの既定値に戻すべき」と読むかどうかは、文書に書かれていない（契約不明）。
- 証明にもとづく重要度: **Nit**。標準の経路（引数なしの `reset()`）では起きない。正でない sinr_eff_init を明示したときだけ、最初のフィードバックまで MCS が低くなる。fill ≤ 0 は、コンストラクタが拒む値（契約外）。「reset はコンストラクタと揃えるべき」とみなすなら、静かに MCS が下がるので Important になる余地がある。契約次第で Important。
- 報告された重要度（important）との差: important → Nit に下げる。報告の例のうち `reset(sinr_eff_init_fill=0)` 単独の例は誤り。

---

### 新しい問題
なし（言い換えになるもの、たとえば「reset はコンストラクタに渡した独自の sinr_eff_init を復元しない」は、指摘 8 と同じ論点なので数えない）。

（このグループのスクリプトと出力は `slop-exp/C1/` にある。本文中のスクリプト名はこのフォルダからの相対名）

<!-- group C2 -->
## C2 グループ（指摘 9, 10, 18, 23）検証結果

共通事項
- HEAD: e0e5030c9bff2d0a1f6ea73adb020b2336621338（親で確認済み）。
- 実行: `CUDA_VISIBLE_DEVICES= PYTHONPATH=<worktree>/src D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe slop-exp/C2/<script>.py`（9 だけは GPU でも実行）。
- 全スクリプトで import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\...` であることを出力して確認した。
- 既定の device: CUDA が見える環境では `cuda:0`、CUDA を隠すと `cpu`（`sionna.phy.config.device` を出力して確認）。
- 乱数: `torch.manual_seed` と `phy.torch_rng.manual_seed` を固定。

---

### 指摘 9: `get_idx_from_grid` が clamp の前に int32 へ変換する（phy_abstraction.py:514）

スクリプト: `slop-exp/C2/f9_idx_cast.py`（出力: `f9_cpu.txt`, `f9_cuda.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| int32 へ変換してから clamp している | 原因 | L1 | 正しい | phy_abstraction.py:514 `idx = torch.round(...).to(torch.int32)`、:515 `torch.clamp(idx, 0, len_grid - 1)` |
| CPU で +inf / NaN が INT_MIN になる | 事象 | L2 | 正しい（CPU のみ） | CPU: `[inf,-inf,nan,1e10,3e9] → [-2147483648]×5`。CUDA: `[2147483647, -2147483648, 0, 2147483647, 2147483647]`（飽和変換） |
| その後 clamp で index 0（-5 dB の格子点）になる | 事象・数値 | L2 | 正しい（CPU） | CPU: `get_idx_from_grid([inf,nan,-inf,30,100,-50] dB) = [0,0,0,350,350,0]`。格子は -5〜30 dB、351 点。CUDA では `[350,0,0,350,350,0]` |
| 雑音のない完全なリンクが BLER≈1 と報告される | 影響 | L3（CPU） | 正しい（CPU） | `get_bler(mcs10,t1,c0,cbs1000, sinr_eff=inf)=1.0`。1e6 では 0.0。`PHYAbstraction(mcs=10, sinr_eff=inf, num_allocated_re=500)` で N=1000 人すべて NACK（ACK 率 0.000、decoded bits 0）。1e6 では ACK 率 1.000、672 bit |
| ILLA が最低 MCS を選ぶ | 影響 | L3（CPU） | 正しい（CPU） | `ILLA(sinr_eff=inf)` → MCS 3（cat0/table1 で BLER データがある最低 MCS）。`sinr_eff=1e6` と `1e3` では MCS 27 |
| NaN も同じ問題 | 事象 | L2 | 部分的に正しい | NaN は CPU で INT_MIN、CUDA で 0 になる。どちらも最終 index は 0 で、修正前後で結果は同じ（ILLA(NaN) は元の版・パッチ版とも MCS 3）。NaN には正しい答えがないので、NaN 部分に実害はない |
| `sinr_eff=+inf`（雑音のないリンク）が入力として現れる | 到達性 | L2 | 部分的に正しい | `sinr` 経路では EESM が 30 dB に clamp する（`EESM(sinr=inf)` → 1000、`PHYAbs(sinr=inf)` → sinr_eff 1000、BLER 0、ACK）。NaN の `sinr` は「使われていない RE」として扱われ、未スケジュール（HARQ -1）になる。+inf は、`sinr_eff` を `PHYAbstraction` / ILLA / OLLA に直接渡したとき（または `get_bler` を直接呼んだとき）にだけ届く。tutorial（LinkAdaptation / End-to-End_Example / SYS_Meets_RT）では、`sinr_eff` は PHYAbstraction の出力（EESM で clamp 済み）か有限値に雑音を加えたもので、+inf にはならない |
| 修正案（float のまま clamp/nan_to_num してから変換） | 修正案 | L2 | 正しい | 対照実験: monkeypatch で float のまま `nan_to_num`+clamp してから変換する版に差し替えた（patched call count 19 で、差し替えが効いたことを確認）。CPU で `get_bler(inf)=0.0`、ACK 率 1.000、ILLA(inf)=27 になり、症状が消えた。有限値の結果は変わらない |

- 事象: 再現（CPU）。CUDA では再現しない（CUDA の float→int 変換が飽和するため、+inf は index 350 になる）。
- 実害: 条件付き。device が CPU（CUDA のない機械、または `device="cpu"` を明示したとき。CUDA のない機械では既定の device が cpu）で、しかも `sinr_eff=+inf` を直接渡したときだけ起きる。そのときは HARQ・decoded bits・ILLA の MCS が静かに逆転する（SINR が最良なのに最悪の結果になる）。
- 証明にもとづく重要度: **Nit**。+inf の実効 SINR は、雑音のないリンクという物理的に満たせない設定である。docstring（`sinr_eff: Effective SINR in linear scale`, `torch.float`）は inf を許すとも禁じるとも書いていないので、契約不明。標準の `sinr` 経路は EESM が 30 dB に clamp するため到達しない。契約次第で Important（inf を正当な入力とみなせば、CPU では L3 で結果が静かに誤ることを示せている）。
- 報告された重要度との差: important → Nit（到達条件が特殊。NaN 部分は実害なし）。

---

### 指摘 10: `TransportBlockNR` のサブクラスで上書きした `call` が使われない（phy_abstraction.py:275）

スクリプト: `slop-exp/C2/f10_tb_subclass.py`（出力: `f10_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| TransportBlockNR のサブクラスはすべて `transport_block_size` に回される | 原因 | L1 | 正しい | phy_abstraction.py:275-276 `if isinstance(transport_block_fun, TransportBlockNR): self._transport_block_info = transport_block_fun.transport_block_size`。nr/utils.py:989-1012 の `transport_block_size` は `calculate_tb_size` を直接呼び、`call` を経由しない |
| 上書きした `call` が静かに無視される | 事象 | L2 | 正しい | `MyTBNR(TransportBlockNR).call` は (24, 1) を返す（直接呼んで確認）。しかし PHYAbstraction の実行中は一度も呼ばれない（呼び出し回数は、直接呼んだ 1 回のまま） |
| CBS が誤り、BLER/TBLER の参照がずれる | 影響 | L3 | 正しい（契約不明の使い方で） | MCS14, 8 dB, 2000 RE: MyTBNR では num_decoded_bits=4352, tbler=0.0 で、TransportBlockNR と同じ。同じ `call` を TransportBlock 基底のサブクラス（MyTBBase）に持たせると、num_decoded_bits=24, tbler=0.1176 になる |
| 契約 | 到達性 | L1 | — | `transport_block_fun` の型ヒントは `Optional[TransportBlock]`（:214）。docstring（:67-72）は「Custom implementations retain the legacy (cb_size, num_cb) contract」と書く。:245-248 は TransportBlock のサブクラスであることを検査する。文書化された拡張点は `TransportBlock`（misc.py:1138「Class template」、`call` が abstractmethod）である。`TransportBlockNR` は具象クラスで、継承用とは書かれていない。リポジトリ内（src/test/doc/tutorials）に TransportBlockNR のサブクラスはない |
| 修正案（`type(...) is TransportBlockNR` のときだけ bound method を使う） | 修正案 | L2 | 正しい | 対照実験: `__init__` を monkeypatch し、`type(tbf) is not TransportBlockNR` のときは `call` 経由のフォールバックにした（patch applied 1、MyTBNR.call が 1 回呼ばれた）。num_decoded_bits=24, tbler=0.1176 になり、MyTBBase と一致した。素の TransportBlockNR の結果は変わらない（4352, 0.0） |

- 事象: 再現。
- 実害: 条件付き（文書化されていない継承、つまり具象クラス TransportBlockNR の `call` を上書きしたときだけ）。文書化された拡張点 `TransportBlock` を直接継承すれば正しく動くので、回避は容易。
- 証明にもとづく重要度: **Nit**（契約不明。契約次第で Important）。TransportBlockNR のサブクラスを正当な「custom implementation」とみなせば、利用者に見える結果（decoded bits、TBLER、HARQ）が静かに誤ることを L3 で示せている。契約外とみなせば実害なし。
- 報告された重要度との差: important → Nit。

---

### 指摘 18: EESM が beta をゼロ埋めし、(table 2, MCS 28) で NaN を返す（effective_sinr.py:300）

スクリプト: `slop-exp/C2/f18_eesm_pad.py`（出力: `f18_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| 短い表をゼロで埋める | 原因 | L1/L2 | 正しい | effective_sinr.py:300 `np.zeros([max(table_idx_vec), max(n_mcs_vec)])`、:301-303 で先頭からだけ埋める。beta_tensor は (2,29)、`beta[table2, mcs28] = 0.0` |
| 既定の table 2 は 28 要素 | 例・数値 | L2 | 正しい | eesm_beta_table.json の長さは table1=29、table2=28 |
| beta=0 なら -sinr/0 → exp(-inf)=0 → log(0)=-inf → -0·-inf=NaN で、clamp を素通りする | 原因 | L2 | 正しい | :420, :424-427, :430。`eesm(mcs=28, table=2)` → `[[nan]]`。対照の `(2,27)` → 27.80、`(1,28)` → 15.77 |
| `mcs_index` の範囲を検査していない | 原因 | L2 | 部分的に正しい | 明示的な検査はない。ただし幅 29 を超える index（mcs 29）は `gather_from_batched_indices` が ValueError（out of bounds）を出す。NaN になるのは、ゼロ埋めされたセル（table2, mcs28）だけ |
| 返る `sinr_eff` が NaN | 事象 | L2 | 正しい | 上記。`PHYAbstraction(mcs=28, table=2, check_mcs_index_validity=False)` でも、出力 `sinr_eff=[[nan]]`、tbler inf、HARQ 0 |
| ILLA は内部で、table 2 の全ユーザについて MCS 28 の候補で NaN を作る | 事象・到達性 | L2 | 正しい | ILLA の `num_mcs = bler_table_interp.shape[2]`（link_adaptation.py:204）は 29。spy で内部の PHYAbstraction 出力を取り出すと、cat0/cat1 とも MCS 28 の sinr_eff はすべて NaN で、他の MCS には NaN がない |
| （含意）ILLA の結果がおかしくなる | 影響 | L2 | 誤り（実害なし） | (cat, table2, MCS28) の BLER 補間はすべて inf なので、TBLER も inf になり、候補として選ばれない。対照実験で beta[table2,28]=beta[table2,27] に差し替えると（値 132.54 を出力して確認）NaN は消えたが、ILLA の出力（64×8 ユーザ、cat0/cat1）は元と完全に一致した |
| 契約 | 到達性 | L2 | — | 3GPP の table 2 に MCS 28 は存在しない。`MCSDecoderNR(cat∈{0,1}, table2, mcs28, check=True)` は「Invalid MCS index」で ValueError になる。`PHYAbstraction` は既定の `check_mcs_index_validity=True` で同じ ValueError を出す。EESM の docstring の `mcs_index` には範囲の記述がない |
| 修正案（範囲の検査、または NaN で埋めて例外にする） | 修正案 | L0 | 未証明 | 修正版は試していない。「NaN で埋めて例外にする」をそのまま適用すると、ILLA が内部で MCS 28 を評価するため、table 2 の ILLA が毎回例外になるおそれがある（推論: link_adaptation.py:204 で全 MCS を並べるため）。ILLA は `check_mcs_index_validity=False` で呼ぶので、検査は ILLA の経路を除外する必要がある |

- 事象: 再現（EESM 単体、および check を外した PHYAbstraction の `sinr_eff` 出力で NaN）。
- 実害: なし（契約の範囲では）。NaN が出るのは、3GPP の表に存在しない MCS（table 2 の MCS 28）を、検査を外して与えたときか、EESM を直接呼んだときだけ。ILLA の最終出力は変わらない（対照実験で一致）。
- 証明にもとづく重要度: **Nit**。
- 報告された重要度との差: なし（nit → Nit）。

---

### 指摘 23: ILLA が `sinr`＋`num_allocated_re` を受け付け、その先で別名の例外になる（link_adaptation.py:193）

スクリプト: `slop-exp/C2/f23_illa_inputs.py`（出力: `f23_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| `sinr_eff` が None なら XOR の検査を通る | 原因 | L1/L2 | 正しい | link_adaptation.py:193-200: `True ^ (False and True)` = True |
| `is_scheduled_in_slot` が「Exactly one of 'sinr' or 'num_allocated_re'」を出す | 事象 | L2 | 正しい | `illa(sinr=sinr, num_allocated_re=n)` → ValueError（utils.py:58 から送出）。:206 で両方を渡している |
| メッセージが ILLA の引数仕様と食い違う | 影響 | L2 | 正しい | ILLA 自身のメッセージは「Exactly one of 'sinr' or the pair ('sinr_eff','num_allocated_re')」であり、別の仕様を述べている |
| ILLA の docstring の扱い | 到達性 | L1 | — | docstring（link_adaptation.py:89-99）は「sinr: If None, then sinr_eff and num_allocated_re are both required」「num_allocated_re: If None, then sinr is required」とだけ書く。両方を指定したときの扱いは書かれていないので、契約不明 |
| 関連: `sinr`＋`sinr_eff`（`num_allocated_re` なし）は通り、`sinr_eff` が静かに無視される | 事象 | L2 | 正しい（指摘の修正案の範囲） | 結果は `sinr` だけのときと一致し、`sinr_eff` だけのときとは異なる |
| 修正案（`sinr` があるときは `sinr` だけを渡す、または明示的に拒否する） | 修正案 | L2 | 正しい（前者） | 対照実験: `la_mod.is_scheduled_in_slot` を、sinr があれば sinr だけを渡すように monkeypatch した（patched calls 1）。例外は消え、結果は `sinr` だけのときと一致した |

- 事象: 再現。
- 実害: なし。例外で止まり、どちらかの引数を外せば回避できる。誤った結果は返らない。
- 証明にもとづく重要度: **Nit**（例外で止まり、回避が容易。両方を指定したときの扱いは契約不明）。
- 報告された重要度との差: なし（nit → Nit）。

---

### 新規: 27（作業中の仮番号 new-C2-1） `PHYAbstraction.call` が `sinr` と `num_allocated_re` の同時指定を受け付け、`num_allocated_re` を静かに捨てる（phy_abstraction.py:607）

スクリプト: `slop-exp/C2/f23_illa_inputs.py`（出力 `f23_out.txt` の「PHYAbs(sinr + num_allocated_re=0)」行）

- 事象（L2）: `phy(mcs, sinr=sinr, num_allocated_re=zeros)` は例外を出さない。:595-598 の XOR 検査を通り、:607 で `num_allocated_re` が `sinr` から再計算されて上書きされる。`num_allocated_re=0`（未スケジュールの意図）を渡しても、HARQ は全員 1（スケジュール済み扱い）になる。
- 契約: docstring は、両方を指定したときの扱いを書いていない。契約不明。
- 実害: 契約不明（両方の同時指定を正当とみなせば、静かな誤りになる。契約外とみなせば実害なし）。対照実験はしていない（症状は上書きの 1 行から決まる。L2 は事象の再現だけ）。
- 重要度: **Nit**（契約次第で Important）。指摘 23 と同じ XOR 検査の型だが、場所と症状（例外ではなく静かに無視）が違うので、別に数えた。

### 観察（問題とは断定しない・未検証）

- `obs_cat_table2.py`: 同じ `sinr_eff` でも、table 2 の ILLA が cat0（PUSCH）と cat1（PDSCH）で大きく違う MCS を選ぶ（10 dB で cat0=23、cat1=11。15 dB で BLER(cat0, MCS27)=0.20、BLER(cat1, MCS20)=1.0）。表データが正しいかどうかは判定していない。担当外なので、指摘としては数えていない。

（このグループのスクリプトと出力は `slop-exp/C2/` にある。本文中のスクリプト名はこのフォルダからの相対名）

## 試したが失敗した証明（グループ別）

### グループ A1（topology.py: 1, 3, 14, 20）
- 指摘 3 の「84/(6×169)」: 報告に半径の集合がなく、同じ件数は再現できなかった（上記の 3 集合で 118、36、0 件）。未証明のまま残す。
- 指摘 1 で「正解」を 1 つに決めること: 幾何だけからは、キラリティ A と B の 2 つの正しい敷き詰めが得られ、片方には絞れなかった。そこで両方を正解候補として比べた。元のコードはどちらとも一致しない。

### グループ A2（topology.py HexGrid: 6, 12, 24）
- exp12 の出力にある「expected binned ratio for code with this bin width: 0.6567」は、端のビンが半分の幅（w/2）であることを正規化し忘れた値である。正しい期待値は 2×0.6567=1.3135 で、実測の 1.3169±0.0041 と整合する。
- exp6 の `assert marker in ... or True` は効いていない（常に真）。パッチが効いたことの確認は、`assert patched != src` と、出力に出る例外メッセージ `PATCHED:` で行った。
- 指摘 12 で、実際の 38.901 チャネル（UMa など）を通した SINR やカップリングロスの偏りは測っていない（計算コストを考えて見送った。実行環境の制約ではない）。代わりに幾何 SIR proxy で測った。
- 25 の仕様上の定義（TR 38.901 Table 7.8-1 の 2D 距離かどうか）は、外部の資料なので確かめていない。

### グループ B1（phy_abstraction.py new_bler_table: 4, 7, 15, 22）
1. id 4 の 4c(ii) の最初の版では、書き換えた表の MCS10 の BLER をすべて 1.0 にした。対照として `_interpolate_snr()` を呼ぶと、`griddata` が `QhullError (all points have the same x coordinate)` で落ち、対照実験にならなかった。BLER を `0.5+0.5*b` に変えて、もう一度実行した（現在の出力）。この QhullError は id 13 と同じ原因（`except ValueError` だけ）。
2. exp7b の最初の版では、カテゴリ 1 が残っているかを文字列 `'"1": {\n            "index"'` で調べた。しかし indent=6 の書式と合わず、書き込む前の時点から False になって判定に使えなかった。`"BLER"` 配列の数（4 個 → 2 個）で判定し直した（`categories visible` の行は、table index の "1" とも一致するので根拠にしていない）。

### グループ B2（phy_abstraction.py 読み込み・補間: 13, 16, 17, 19, 21）
- `v13_tutorial.py`: tutorial の設定に MCS 0（cat1 tab2）を加えて、BLER がすべて 0 になる条件を作ろうとしました。しかし MCS 0 は `Unsupported coderate (r<1/5)` で simulation 自体が失敗し、表に入りませんでした。読み込みは成功したので、ここでは再現していません。代わりに MCS 2 を使った `v13_tutorial2.py` で再現しました。
  - MCS 0 が `new_bler_table` の中で飛ばされる挙動は、id 15 の担当範囲（空の placeholder）に関係するかもしれません。ここでは調べていません。
- 上記以外に、失敗した証明はありません。

### グループ C1（utils/scheduling/link_adaptation: 2, 11, 5, 8）
- 指摘 2 の修正案を、方向の引数なしで関数の中だけで実装しようとした。正方の置換行列（[[0,1],[1,0]]）では、行の和も列の和もすべて 1 になり、uplink か downlink かを決められなかった。そのため対照パッチでは方向（`users_on`）を外から与えた。
- 指摘 11 の「誤った入力を通す」を、報告の例 `[[1,1],[0,0]]` で証明しようとした。この行列は uplink として読めば正しい割り当てなので、関数が誤りと判定できる例にならなかった。どちらの向きでも誤りになる非正方の例（`[[1,1],[0,0],[1,0]]`）に置き換えて再現した。`[[1,0],[0,1],[1,0]]`（#11-b''）も downlink の 3 UT×2 BS としては正しいので、修正後の検証でも通る。誤りの証明には使えなかった。
- 指摘 8 の報告の例 `reset(sinr_eff_init_fill=0)` で -inf を再現しようとしたが、再現しなかった（0 dB のまま）。

### グループ C2（phy_abstraction/effective_sinr/link_adaptation: 9, 10, 18, 23）
- 指摘 9 の GPU 実行: 最初に `device="cuda"` を渡したら `Invalid device: cuda` になった（sionna は `cuda:0` の形式しか受け付けない）。`cuda:0` で再実行して成功した。
- 指摘 23 の最初の実行: 基準ケースに `sinr` を渡し忘れた（スクリプトの誤り）。修正して再実行した。結果は `f23_out.txt` に上書きされている。
- 指摘 18 の修正案（NaN で埋めて例外にする）は試していない（L0）。

## 一覧

| id | 由来 | 場所 | 事象 | 実害 | 証明 | 実行環境で阻まれた | 証明にもとづく重要度 | 報告の重要度 | 差 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | レビュー | `src/sionna/sys/topology.py:1459` | 再現 | あり | L3 | いいえ | Important | important | 同じ |
| 2 | レビュー | `src/sionna/sys/utils.py:146` | 再現 | 条件付き | L3 | いいえ | Important | important | 同じ |
| 3 | レビュー | `src/sionna/sys/topology.py:155` | 再現 | 条件付き | L3 | いいえ | Important | important | 同じ |
| 4 | レビュー | `src/sionna/sys/phy_abstraction.py:1243` | 再現 | あり | L3 | いいえ | Important | important | 同じ |
| 5 | レビュー | `src/sionna/sys/scheduling.py:120` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 6 | レビュー | `src/sionna/sys/topology.py:788` | 再現 | 条件付き | L3 | いいえ | Important | important | 同じ |
| 7 | レビュー | `src/sionna/sys/phy_abstraction.py:1205` | 再現 | あり | L3 | いいえ | Important | important | 同じ |
| 8 | レビュー | `src/sionna/sys/link_adaptation.py:489` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 9 | レビュー | `src/sionna/sys/phy_abstraction.py:514` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 10 | レビュー | `src/sionna/sys/phy_abstraction.py:275` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 11 | レビュー | `src/sionna/sys/utils.py:134` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 12 | レビュー | `src/sionna/sys/topology.py:810` | 再現 | あり | L3 | いいえ | Important | important | 同じ |
| 13 | レビュー | `src/sionna/sys/phy_abstraction.py:817` | 再現 | 条件付き | L3 | いいえ | Important | important | 同じ |
| 14 | レビュー | `src/sionna/sys/topology.py:632` | 再現 | 条件付き | L3 | いいえ | Important | important | 同じ |
| 15 | レビュー | `src/sionna/sys/phy_abstraction.py:1133` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 16 | レビュー | `src/sionna/sys/phy_abstraction.py:575` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 17 | レビュー | `src/sionna/sys/phy_abstraction.py:733` | 再現 | 条件付き | L3 | いいえ | Nit | important | important → Nit |
| 18 | レビュー | `src/sionna/sys/effective_sinr.py:300` | 再現 | なし | L2 | いいえ | Nit | nit | 同じ |
| 19 | レビュー | `src/sionna/sys/phy_abstraction.py:358` | 再現 | 条件付き | L3 | いいえ | Nit | nit | 同じ |
| 20 | レビュー | `src/sionna/sys/topology.py:992` | 再現 | 条件付き | L3 | いいえ | Nit | nit | 同じ |
| 21 | レビュー | `src/sionna/sys/phy_abstraction.py:869` | 再現 | 条件付き | L3 | いいえ | Nit | nit | 同じ |
| 22 | レビュー | `src/sionna/sys/phy_abstraction.py:1082` | 再現 | 条件付き | L3 | いいえ | Nit | nit | 同じ |
| 23 | レビュー | `src/sionna/sys/link_adaptation.py:193` | 再現 | なし | L2 | いいえ | Nit | nit | 同じ |
| 24 | レビュー | `src/sionna/sys/topology.py:877` | 再現 | 未証明 | L2 | いいえ | Nit | nit | 同じ |
| 25 | 新規 | `src/sionna/sys/topology.py:785` | 再現 | 未証明 | L2 | いいえ | Nit | — | 新規 |
| 26 | 新規 | `src/sionna/sys/phy_abstraction.py:1205` | 再現 | 条件付き | L3 | いいえ | Nit | — | 新規 |
| 27 | 新規 | `src/sionna/sys/phy_abstraction.py:607` | 再現 | 条件付き | L2 | いいえ | Nit | — | 新規 |

重要度の集計（証明にもとづく）: Important 9 件、Important（実害未証明・実行環境）0 件、Nit 18 件（新規 3 件を含む）。
