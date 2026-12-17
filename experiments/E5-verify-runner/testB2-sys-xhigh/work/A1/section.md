# グループ A1（src/sionna/sys/topology.py: 指摘 1, 3, 14, 20）

実行環境: `git rev-parse HEAD` = e0e5030c9bff2d0a1f6ea73adb020b2336621338、Python 3.12 / torch 2.14.1、`CUDA_VISIBLE_DEVICES=`（CPU、既定精度 float32）。
全スクリプトの冒頭で `sionna.sys.topology.__file__` が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\topology.py` であることを出力して確認した。
スクリプトと出力: `slop-exp/A1/*.py` と同名の `*.out`。

---

## 指摘 1 — `gen_tr38901_multicell_topology` の wraparound 平行移動ベクトルが格子に乗らない（topology.py:1459）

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

## 指摘 3 — `euclid2offset` が丸めではなく切り捨てで int 化する（topology.py:155）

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

## 指摘 14 — euclid 中心の HexGrid で `cell_radius` / `isd` を変えるとグリッドが動き、`center_loc` は古い値のまま（topology.py:632, 649）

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

## 指摘 20 — `HexGrid.show(show_mirrors=True)` が鏡像グリッドを誤った位置に描く（topology.py:992）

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

## 新しい問題

なし。指摘 14 の確認中に、`HexGrid(isd=10√3, center_loc=(30,0), 'euclid')` が (15,8.66) に置かれることに気づいた（R=isd/√3 の float32 誤差で col=1.99999976 が 1 に切り捨てられる）。原因は指摘 3 と同じ切り捨てなので、新しい問題としては数えず、指摘 3 の根拠に加えた。

## 試したが失敗した証明

- 指摘 3 の「84/(6×169)」: 報告に半径の集合がなく、同じ件数は再現できなかった（上記の 3 集合で 118、36、0 件）。未証明のまま残す。
- 指摘 1 で「正解」を 1 つに決めること: 幾何だけからは、キラリティ A と B の 2 つの正しい敷き詰めが得られ、片方には絞れなかった。そこで両方を正解候補として比べた。元のコードはどちらとも一致しない。
