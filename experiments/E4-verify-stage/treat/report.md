# 検証報告書（E4 / src/sionna/sys レビュー指摘 21 件）

## 前提と共通事項

- HEAD: `e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14` を確認した。`src/` は変更していない（`git status` は `slop-exp/` のみ未追跡）。
- 実行環境: `.venv\Scripts\python.exe`、`PYTHONPATH=D:/Workspace/tmp/sionna-e4-treat/src`。torch 2.14.1+cu130、NumPy 2.5.5。既定の精度は `single`、既定のデバイスは CUDA。
- 対象コードを実行したことの確認: すべてのスクリプトの先頭で、import 元の `__file__` を出力した（例: `topology from: D:\Workspace\tmp\sionna-e4-treat\src\sionna\sys\topology.py`）。出力は `slop-exp/*.out` にある。
- 差し替えはスクリプトの中だけで行った（関数の差し替え、または `inspect.getsource` で取り出したソースの置換と `exec`）。差し替えた版には、効いたことを示すカウンタ（`_HITS`）を入れるか、結果が元の版と変わることで、実際に効いたことを確かめた。
- 実害の「yes / conditional」の使い分け: yes は、既定の経路または文書化された標準の操作で実害を再現したもの。conditional は、特定のパラメータや入力のとき、または契約次第で実害になるもの。
- 「推論:」は推論、「将来:」は修正後などに起きることを表す。

---

## 指摘 1 — topology.py:1459（TR 38.901 の wraparound ベクトルが格子から外れる）

スクリプト: `f01_wrap_vectors.py`（.out）、`f01b_association.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | 19 サイト用は (-y,x) に 90° 回転し、7 サイト用は回転しない | L1 | 正しい | topology.py:1459（回転あり）、:1470（回転なし） |
| 原因 | サイト格子の隣接方向は 0°/60° | L1 | 正しい | topology.py:1414-1425 |
| 数値 | 格子座標で 19 サイト用は (-4.62, 0.58)、7 サイト用は (0.58, 2.31) など、整数にならない | L2 | 正しい | f01 の出力 `[-4.6188, 0.5774]`、`[0.5774, 2.3094]`。全サイトの像の格子座標と最も近い整数との差は最大 0.4226 |
| 修正案 | 19 サイト用の回転をやめると (3,2)、(-2,5)…、7 サイト用に (-y,x) を掛けると格子ベクトル | L2 | 正しい | 直した版では格子座標が整数（(-2,5),(3,2),(5,-3)…／(-3,2),(-1,3)…）、像は 133/133（49/49）個がすべて異なる格子点 |
| 例 | UT (452,-90) について、サイト 13 の仮想位置が (466.0,-100.0)、距離 17.3 m（正しくは 439.5 m） | L2 | 正しい | 仮想位置は `[466.03, -100.0]`。距離は UT (452,-90) で 17.23 m、0.9R・300° の厳密な位置 (451.96,-90) で 17.26 m（四捨五入で 17.3）。直した版は 439.50 m |
| 数値 | (UT, サイト) の組の 42.6%（num_rings=1 では 41.3%）で 1 m 以上ずれる | L2 | 正しい | 同じ定義（0.3R/0.9R × 12 方位、7 個の像までの 2D 最小距離）で 42.6% / 41.3% |
| 事象・到達性 | 既定（num_rings=2）と num_rings=1 で、UT のすぐ近くに実在しない BS が現れる | L3 | 正しい | 公開 API `gen_tr38901_multicell_topology("umi",…)` → `UMiScenario.set_topology`。UT の配置は同じまま（`torch.equal`）、`bs_virtual_loc` だけが変わる。自セル以外のサイトまでの最小距離は 19.94 m（直した版は 100.26 m）。最寄りサイトが自セルである UT の割合は、今の版 91.1%（rings=1 では 94.0%）、直した版 100%。num_rings=0 では差がない |
| 影響 | 結合損失・SIR の CDF や接続先の選択が変わる | L3 | 正しい | `scenario.distance_2d` が 1 m 以上違うリンクは 43.9%（最大 412 m）。NLoS に固定した `basic_pathloss` が 1 dB 以上違うリンクは 37%（最大 46.6 dB）。最も強いサイトが変わる UT は 8.9%（rings=1 では 6.0%） |
| 重要度 | Nit（L3 なら Important） | — | 部分的に正しい | L3 に達したので Important |

- 事象: 再現。実害: あり（既定の経路で、利用者に見える `bs_virtual_loc`、チャネルの距離と経路損失、接続先が静かに誤る）。
- 証明にもとづく重要度: **Important**。既定の `num_rings=2` という標準の使い方で、利用者に見える結果が静かに誤ることを L3 で示した。対照（格子ベクトル）では症状が消える。報告の nit より上げた。

## 指摘 2 — topology.py:823（HexGrid の UT 配置が面積あたり一様でない）

スクリプト: `f02_hexgrid_density.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | alpha_half を一様に引き、r_max(α)=isd/(2cos α) まで r² を一様に引くので、密度 ∝ 1/(r_max²−r_min²) | L1/L2 | 正しい | topology.py:810-813、:817-818、:823-826。対照（α を sec² の重みで引く、`tan α` が一様）では偏りが消える |
| 数値 | 辺の法線方向と角の方向の密度比は 4/3 | L2 | 正しい | 厳密な角度での理論値は 4/3。測定（20〜90 m の円環、±5° の帯）では 1.284 で、帯で平均した理論値 1.268（cos² の帯平均 0.9975/0.7865）と標本誤差（約 0.9%）の範囲で合う。対照は 1.016（標本誤差程度） |
| 事象・到達性 | gen_hexgrid_topology の既定経路で起きる | L3 | 正しい | `gen_hexgrid_topology(...,"umi")`（既定値）で再現。r_min≈0 で高さの差がない設定でも同じ |
| 影響 | セル端の UT が少なくなる | L3 | 正しい | isd/2 より外にいる UT の割合: 今の版 8.70%、対照 9.35%、一様分布の解析値 9.31% |
| 影響 | SINR やスループットの分布が楽観側にずれる（推論・未証明と記載） | L2 | 部分的に正しい | 在圏サイトの NLoS 経路損失は、平均 98.01 dB 対 98.06 dB、95 パーセンタイル 105.09 dB 対 105.17 dB。向きは楽観側で合うが、ずれは 0.1 dB 未満。干渉を含む SINR は測っていない（未証明） |
| 修正案 | r_max(α)²−r_min² に比例する重みで角度を引く | L2 | 正しい（r_min=0 の場合） | 対照の差し替えが効いたことは patch hits=1 で確認 |

- 事象: 再現。実害: あり（docstring は「uniformly at random within each sector」、コード内のコメントも一様を意図している。返り値 `ut_loc` の分布が静かに誤る）。ただし、経路損失への影響は 0.1 dB 未満と小さい。
- 証明にもとづく重要度: **Important**。既定の経路の出力が、文書化された分布と違うことを L3 で示した。ただし最終指標への影響は小さく、この点は付記する。報告の nit より上げた。

## 指摘 3 — phy_abstraction.py:340（表を差し替えても補間表が古いまま）

スクリプト: `f03_stale_interp.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | setter と new_bler_table（1243 行目）は `_bler_table` だけを更新し、再補間は格子の setter からしか起きない | L1 | 正しい | phy_abstraction.py:340-366、:1243-1244。再補間は :449-451、:472-478、:490-492 だけ |
| 事象・例 | `phy.bler_table_filenames = 'my_tables.json'` の後も、call()/ILLA は既定の表のまま | L3 | 正しい | 曲線を 10 dB 悪くした表を使った。setter の後、`bler_table` の SNR_db は新しい値（5.0）になるが、call() の BLER（MCS15, 5/10/15/20 dB）は `[1,0,0,0]` のまま（新しい表を直接読み込んだ場合は `[1,1,1,0]`）。ILLA の MCS は `[12 17 22 27]` のまま（新しい表では `[3 5 12 17]`） |
| 事象 | ILLA の num_mcs も既定の表のまま | L2 | 正しい | `bler_table_interp` の形状は (2,4,29,85,351) のまま（新しい表では (1,1,28,85,351)） |
| 事象 | new_bler_table の結果が call() に反映されない | L2 | 正しい | new_bler_table の前後で `bler_table_interp` は `torch.equal` で同一。get_bler は古い値 `[1,0,0]` を返す |
| 修正案 | 両方の末尾で `_interpolate_bler/_snr` を呼ぶ | L2 | 正しい（setter の経路） | 手動で再補間すると、新しい表を直接読み込んだ場合と同じ出力になる（対照） |
| 到達性・契約 | setter は docstring 上 Get/set なので正当な使い方 | L1 | 正しい | phy_abstraction.py:334-336 |

- 将来: new_bler_table の経路で修正案のとおり再補間すると、指摘 7 の置き換え（MCS15 の CBS が 1 つだけになる）のため、`Too few points for interpolation` となり、MCS15 の BLER が inf になった。修正するときは指摘 7 と合わせて扱う必要がある。
- 事象: 再現。実害: あり（文書化された setter を使うと、BLER/TBLER/HARQ と ILLA の MCS が静かに誤る）。
- 証明にもとづく重要度: **Important**（L3。報告の nit より上げた）。

## 指摘 4 — phy_abstraction.py:1209（NumPy 整数の CBS キーで json.dump が止まり、ファイルが壊れる）

スクリプト: `f04_f07_new_bler_table_file.py`（.out）、`f04b_json_keys.out`

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | to_list が NumPy のスカラーを残し、キーが np.int64 になり、json が拒否する | L2 | 正しい | misc.py:784-788（`list(x)`）。要素の型は `int64` と出力された |
| 原因 | Windows の NumPy 1.x では np.int32 | L1 | 部分的に正しい | json が np.int32 のキーも拒否することは L2 で確認（f04b）。NumPy 1.x の既定の整数型は、この環境（2.5.5）では確かめられないため未証明 |
| 事象・例 | `np.arange` の cb_sizes、filename あり、write_mode='a' で TypeError になる | L3 | 正しい | `TypeError keys must be str, int, float, bool or None, not int64` |
| 影響 | 既存のファイルが途中までの不正な JSON になり、データが失われる | L3 | 正しい | ファイルは 1568 バイトから 291 バイトに切り詰められ、`JSONDecodeError` になる |
| 原因 | except (ValueError, RuntimeError) では捕まらない | L2 | 正しい | phy_abstraction.py:1216。例外がそのまま外に出た |
| 到達性・契約 | 型ヒント `Union[List[int], np.ndarray]` の範囲内で、docstring の例が np.arange を使う | L1 | 正しい | phy_abstraction.py:1000、:152-153。filename なしの docstring の例自体は動く（キーは np.int64 のまま） |
| 修正案 | int(cbs) に変換する（一時ファイルに書いてから置き換える） | L2 | 正しい（int 変換の部分） | 対照（`int(c)`）では例外が出ず、ファイルも有効 |

- 事象: 再現。実害: あり（契約内の使い方でデータが失われる）。
- 証明にもとづく重要度: **Important**（L3。報告の nit より上げた）。

## 指摘 5 — topology.py:155（euclid2offset が切り捨てるため、隣のセルにスナップする）

スクリプト: `f05_f20_hex_coords.py`（.out）、`f05b_exact_centre_hexgrid.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | 丸めずに int32 へ切り捨て、行の補正に奇数列の小数値を使う | L1/L2 | 正しい | topology.py:152-156。cube 座標で丸める対照では誤りが 0 件 |
| 例・数値 | Hexagon(R=288.675, (1299.03,250.0),'euclid') が offset (2,0)、(866.03, 0.0) になる | L3 | 正しい | single と double の両方で `[2,0]`、`[866.03,0.0]`。正しい中心は (1299.04, 250.0)。HexGrid(center_loc_type='euclid') でも cell_loc[0]=(866.03,0) |
| 到達性・契約 | 契約上の入力は中心座標だが、setter のコメントはスナップを意図している | L2 | 正しい（さらに強い反例あり） | 厳密な中心を入力しても誤る: 既定の single、R=1 で、ライブラリ自身の offset2euclid が返す中心を入れ直すと、169 件中 12 件が別のセルになる（例: offset (-5,1)→(-5,0)、(3,1)→(3,0)。HexGrid の center_loc_type='euclid' 経由でも同じ）。double・R=288.675 の範囲では 0 件。中心から 0.1R 離れた点は 73.6% が別のセルにスナップする（対照では 0%） |
| 修正案 | 最も近い六角形に丸める | L2 | 正しい | cube 座標で丸めると (1299.03,250)→(3,0)、厳密な中心の往復変換の誤りは 0 件 |

- 事象: 再現。実害: 条件付き（center_loc_type/coord_type='euclid' を使う場合）。ただし、契約どおりに厳密な中心を入れても、既定の単精度ではセルを 1 つ取り違える。
- 証明にもとづく重要度: **Important**。正当だが特定の使い方（euclid 座標で中心を与える）で、利用者に見える `cell_loc` や `coord_euclid` が静かに誤ることを L3 で示した。報告の例（0.01 m ずれた入力）だけなら、入力が契約に合うかは不明で Nit 相当になる。報告の nit より上げた。

## 指摘 6 — effective_sinr.py:423（単精度の exp がアンダーフローし、EESM が 30 dB に張り付く）

スクリプト: `f06_f13_f19_eesm.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | exp(-sinr/β) が 0 にアンダーフローし、log(0)=-inf から +inf になり、clamp される | L2 | 正しい | effective_sinr.py:420-430。float32 では exp(-103.9)=1.4e-45、exp(-104)=0 |
| 数値 | 閾値は β×約 104 ≒ 166（22.2 dB） | L2 | 正しい | β=1.6 で 21/22 dB は正しく、22.5 dB 以上は 30 dB になる。1.6×103.97=166.4 → 22.21 dB |
| 例 | MCS0（β=1.6）、全 RE が 23 dB のとき、出力は 30 dB（正しくは 23 dB） | L3 | 正しい | EESM(single) は 30.0 dB、double では 23.0 dB。logsumexp に差し替えた対照（patch hits=5）では正しい値。公開 API `PHYAbstraction()(…, sinr=…)` の sinr_eff 出力も 30.00 dB |
| 事象 | 倍精度では起きない | L2 | 正しい | double では全点が正しい |
| 影響 | 推論: OLLA に戻すと、次のスロットで 30 dB 相当の MCS を選び NACK になる | L3 | 部分的に正しい | チュートリアルと同じ流れ（phy_abs の sinr_eff を OLLA に戻す、単精度）で 2000 UE を試した。table 2・23 dB では、スロット 1 の平均 MCS が 25.0 対 24.0、NACK が 35% 対 6%（double）。table 1・23 dB では MCS が既に上限（27）なので差がない。スロット 2 以降は回復する（一時的） |

- 事象: 再現。実害: 条件付き（低い MCS で、使用する全 RE の SINR が約 22 dB を超える場合。初回スロットなど標準の流れで起きる）。
- 証明にもとづく重要度: **Important**。既定の単精度という標準の使い方で、公開出力の sinr_eff が最大 7.8 dB 静かに誤り、table 2 では次のスロットの NACK が増えることを L3 で示した。影響は一時的。報告の nit より上げた。

## 指摘 7 — phy_abstraction.py:1198（write_mode='a' で、再計算した MCS の他の CBS が消える）

スクリプト: `f04_f07_new_bler_table_file.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | 最初に成功した CBS で `{'CBS': {}, 'SNR_db': …}` に置き換え、統合しない | L1/L2 | 正しい | phy_abstraction.py:1196-1200。対照（SNR 格子が同じなら既存のエントリを残す）では消えない |
| 例 | t.json に MCS15 の CBS 24/1000 がある状態で、cb_sizes=[2000]・'a' で計算すると CBS 2000 だけになる | L3 | 正しい | 前は `[24, 1000]`、後は `[2000]`。対照では `[24, 1000, 2000]` |
| 原因 | 内部表への deep_update も 'CBS' の階層で置き換える | L2 | 正しい | misc.py:893-900、phy_abstraction.py:1243。内部表の MCS15 の CBS も `[2000]` になった（f03 でも、既定の [24,100,500,1000,2000] が [500] になった） |
| 契約 | docstring は 'a' を「結果を追記する」と説明している | L1 | 正しい | phy_abstraction.py:1037-1038 |

- 事象: 再現。実害: あり（文書化された 'a' モードで、ファイルと内部表のデータが失われる）。
- 証明にもとづく重要度: **Important**（L3。報告の nit より上げた）。

## 指摘 8 — power_control.py:521（総電力が bs_max_power から大きくずれる）

スクリプト: `f08_power_control.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | 二分法が絶対値の eps_x=1e-5 で止まり、誤差が Σr_u 倍される | L1/L2 | 正しい | numerics.py:161、:336-344。power_control.py:500-512。対照（eps_x=eps_y=1e-12、kwargs で指定）では比が 1.0000 |
| 数値 | 27 回で幅 7.45e-6、最大誤差 1e4×7.45e-6=0.0745 W（約 30%） | L2 | 正しい | 1000/2^27=7.45e-6、0.0745 W は 0.251 W の 29.7% |
| 例 | 24 dBm、10 UT×1000 RE、fairness=0、gpr=0 で Σ tx_power ≈ 0.33 W（超過）または大きく下回る | L3 | 正しい | 2000 通りの乱数の pathloss で、Σtx/P_max は最小 0.705、最大 1.294（=0.325 W）、平均絶対誤差 19.6%。大半は下回り、1.01 を超えたのは 0.1% |
| 到達性 | チュートリアルのマクロ条件（46/56 dBm）では 1% 未満 | L2 | 正しい | 46 dBm で最大誤差 0.12%、56 dBm で 0.01%。既定の gpr=0.5 でも 24 dBm では同じずれ（19.6%）、fairness=1 では ±6.25%、100 RE/UT では ±3% |

- 事象: 再現。実害: 条件付き（BS 電力が低い、または割り当て RE が多い場合）。返り値 tx_power が、docstring の制約 Σ r_u p_u = P̄ を静かに破る（最大 +1.12 dB の超過、平均約 20% の不足）。
- 証明にもとづく重要度: **Important**。正当だが特定の使い方（bs_max_power_dbm は任意の float。24 dBm は小セルや屋内の BS として一般的な値）で、結果が静かに誤ることを L3 で示した。報告の nit より上げた。

## 指摘 9 — topology.py:788（r_max2 が負で NaN、または最小距離を割り込む）

スクリプト: `f09_f14_hexgrid.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | r_max2 = max² − Δz_max² が負でも検査せず、sqrt(NaN) が torch.minimum を通る | L2 | 正しい | topology.py:788、:818。r_max2 を r_min2 で下から抑える対照（patch hits=1）では NaN が出ない |
| 例・数値 | HexGrid(500,25,1)(…,10,20,1.5,22.5) で r_max2=−152.25、x,y がすべて NaN | L3 | 正しい | x,y はすべて NaN（z は正常）、wraparound_dist も NaN。公開 API `gen_hexgrid_topology('uma', min_bs_ut_dist=10, max_bs_ut_dist=20)` でも ut_loc が NaN |
| 例 | min 35 / max 40 では r_max=32.4 < r_min=34.9 となり、高さ 22.5 m の UT は 3D 距離が 35 m 未満 | L2 | 正しい | 2D 距離は [32.37, 34.91]。高さ 21.5 m を超える UT の 98.6% が 35 m 未満。同じ原因で、低い UT の 9.2% は最大値 40 m も超える（元の主張の補足で、別の問題ではない） |

- 事象: 再現。実害: 条件付き。max_bs_ut_dist を BS と UT の高さの差より小さくするなど、幾何的に満たせない設定、または特殊な設定でだけ起きる。
- 証明にもとづく重要度: **Nit**（特殊な条件でだけ起きる）。報告と同じ。

## 指摘 10 — utils.py:134（接続行列の検査が max(shape) と総和だけ）

スクリプト: `f10_f11_get_pathloss.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | num_ut=max(shape) とし、全要素の和だけを比べている | L1 | 正しい | utils.py:134-142 |
| 例 | 下り 2UT×3BS の正しい行列 [[1,0,0],[0,1,0]] で ValueError | L2 | 正しい | `ValueError rx_tx_association must define exactly one serving link per user` |
| 例 | 下り 3UT×2BS の不正な行列 [[1,1],[0,0],[1,0]] が通り、UT1 の位置に (UT0,BS1) の値が入る | L2 | 正しい | 出力 [60, 61, 80] dB（61 は PL(UT0,BS1)） |
| 修正案 | 行和または列和がすべて 1 かで判定する | L2 | 正しい | この規則なら、2×3 は受け付け、3×2 は拒否する |
| 重要度 | 例外で回避可能、後者は契約外なので Nit | L2 | 正しい | 回避策（`pathloss_all[..., mask, :]`）で正しい値 [60, 71] が得られる |

- 事象: 再現。実害: 条件付き（正しい入力では例外で止まる。静かに誤るのは契約外の入力のときだけ）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 11 — utils.py:155（上りの在圏経路損失が受信側順に並ぶ）

スクリプト: `f10_f11_get_pathloss.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | argsort で受信側優先の順（Boolean mask と同じ順）を取る | L1 | 正しい | utils.py:146-155 |
| 例 | [[1,0,1,0],[0,1,0,1]] で出力順が UT0, UT2, UT1, UT3 | L2 | 正しい | UT ごとの経路損失を 60/70/80/90 dB にすると、出力は [60, 80, 70, 90] |
| 影響 | 推論: open_loop_uplink_power_control に渡すと、UT1 に UT2 の送信電力が割り当たる | L2 | 正しい | 出力は [-40,-20,-30,-10] dBm（UT 順の参照値は [-40,-30,-20,-10]） |
| 到達性 | チュートリアルの接続は連続したブロックなので影響しない | L2 | 正しい | 連続した [[1,1,0,0],[0,0,1,1]] では UT 順と一致する。チュートリアルの接続も連続したブロックで構成される（End-to-End_Example の idx 生成） |
| 契約 | docstring は形状だけを定め、テストは mask 順を期待しているので契約不明 | L1 | 正しい | test_sys_utils.py:193-198（`pathloss_all[..., mask, :]`） |

- 事象: 再現。実害: 条件付き（接続が連続していない上りの場合。契約次第）。
- 証明にもとづく重要度: **Nit**。契約不明のため。契約次第で Important になる（UT 順と解釈すれば、送信電力が静かに入れ替わる）。報告と同じ。

## 指摘 12 — link_adaptation.py:304（BLER 表のない組で MCS -1）

スクリプト: `f12_f16_f17_la.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | PUSCH(cat 0)・table 3 で、スケジュール済みの UT に -1 を返す | L2 | 正しい | ILLA `[-1,-1,0]`、OLLA `[-1,-1,0]`（3 番目の UT は未スケジュール） |
| 到達性 | MCSDecoderNR は PUSCH table 3 を受け付けるが、組み込みの表は PUSCH table 1/2 だけ | L2 | 正しい | decoder は mod 2、rate 0.097 を返す。表は {0:[1,2], 1:[1,2,3,4]} |
| 影響 | PHYAbstraction に渡すと 'MCS index cannot be negative' で止まる | L2 | 正しい | `ValueError MCS index cannot be negative` |
| 契約 | — | L1 | — | link_adaptation.rst:33 以降の注記は、PUSCH の有効な表を {1, 2} と明記している。PUSCH table 3 は契約外 |

- 事象: 再現。実害: 条件付き（契約外の組でだけ起き、例外で止まる）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 13 — effective_sinr.py:300（範囲外の mcs_index の β）

スクリプト: `f06_f13_f19_eesm.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | beta_tensor が足りない列をゼロで埋める（beta[1,28]=0） | L2 | 正しい | effective_sinr.py:300-303。beta_tensor の形状は (2,29)、beta[1,28]=0.0 |
| 例 | eesm(sinr, 28, table 2) が NaN になり、clamp も NaN を残す | L2 | 正しい | 出力 `nan` |
| 原因 | gather_from_batched_indices は平坦化するだけで、軸ごとの範囲を確かめない | L1/L2 | **誤り** | tensors.py:337-341 の flatten_multi_index は `indices < shape` を軸ごとに検査する |
| 例 | mcs_index=29・table 1 で、平坦インデックス 29 が table 2 の MCS 0 の β を読む | L2 | **誤り** | `ValueError: indices are out of bounds for shape`。mcs=40 でも同じ |
| 到達性 | table 2 の MCS 28 は予約値で契約外。ILLA では TBLER=inf として捨てられる | L2 | 正しい | ILLA(table 2) の出力は 10/25/35 dB で MCS 10/25/25（NaN の MCS は選ばれない）。PHYAbstraction は検証で ValueError を出す |

- 事象: 一部だけ再現（β=0 から NaN は再現、隣の表の β を黙って読むことは不再現で、例外になる）。実害: なし（標準の経路では捨てられるか、例外になる）。
- 証明にもとづく重要度: **Nit**。報告と同じ。ただし主張の半分（原因の一部と 2 つ目の例）は誤り。

## 指摘 14 — topology.py:877（wraparound_dist が 3D 距離）

スクリプト: `f09_f14_hexgrid.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 事象・原因 | docstring は X-Y 平面の距離だが、実際は (x,y,z) の 3D ノルム | L2 | 正しい | topology.py:877-881。3D 距離との差の最大は 0.0、2D 距離との差の最大は 6.01 m |
| 事象 | 最も近い像の選択には影響しない | L2 | 正しい | 2D と 3D で argmin が同一 |
| 数値 | 2D 35 m なら sqrt(35²+23.5²)=42.2 m（約 20%） | L2 | 正しい | 計算し直して 42.16 m（+20.5%）。実測の例では 2D 42.91 m に対し返り値 48.92 m（=sqrt(42.91²+23.5²)） |
| 到達性 | gen_hexgrid_topology はこの値を捨てる | L1 | 正しい | topology.py:1322 |
| 契約 | （指摘には書かれていない） | L1 | — | テスト（sys_utils.py:140-163 の wraparound_dist_np）は z を含む 3D 距離を期待している。docstring とテストが食い違う |
| 影響 | 推論・未証明: 2D として使うと約 20% ずれる | L0 | 未証明 | ライブラリ内に、この値を使う箇所はない |

- 事象: 再現。実害: 条件付き（HexGrid を直接使い、docstring を信じて 2D として使った場合）。証明にもとづく重要度: **Nit**。報告と同じ。テストが 3D を期待しているので、実質は docstring の誤記に近い。

## 指摘 15 — phy_abstraction.py:358（'No BLER table found' の警告が出ない）

スクリプト: `f15_f18_f19_f21_phy.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | DeepUpdateDict({'category': {}}) は == {} にならない | L2 | 正しい | `bler_table == {}: False`。対照（`not self._bler_table['category']`）では警告が出る |
| 事象 | 'does not exist. Skipping' の警告だけが出る | L2 | 正しい | 警告の一覧にその 1 件だけがある |
| 数値 | bler_table_interp の形状は [0,0,0,85,351] | L2 | 正しい | (0,0,0,85,351) |
| 例 | ILLA は argmax で RuntimeError、get_bler は IndexError | L2 | 部分的に正しい | 分かりにくい例外で止まる点は正しいが、型が違う。ILLA は `IndexError argmax()…`、get_bler と call は `ValueError indices are out of bounds` |

- 事象: 再現。実害: 条件付き（表が 1 つも読めないとき。例外で止まる）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 16 — link_adaptation.py:438（タプルの batch_size）

スクリプト: `f12_f16_f17_la.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 例 | OLLA(batch_size=(2,3)) は torch.full で TypeError | L2 | 正しい | `TypeError full(): argument 'size' … found element of type tuple`。torch.Size でも同じ |
| 例 | PF(batch_size=(2,3)) は初回の call で、tuple と list の連結による TypeError | L2 | 正しい | `can only concatenate tuple (not "list") to tuple`（構築は通る） |
| 例 | () は [()] になる | L2 | 正しい | PF(batch_size=()) は構築時に TypeError。list と int は正常 |
| 契約 | 型ヒントは int/list、docstring は「size or shape」なので契約不明 | L1 | 正しい | link_adaptation.py:352-354、:423。scheduling.py:109 |

- 事象: 再現。実害: 条件付き（契約不明の入力で、例外で止まる）。証明にもとづく重要度: **Nit**（契約次第で Important）。報告と同じ。

## 指摘 17 — link_adaptation.py:489（reset() の既定値が __init__ と違う）

スクリプト: `f12_f16_f17_la.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | sinr_eff_init_fill の既定値が reset では 0.1、__init__ では 1.0。reset は 0 以下を検査しない | L1/L2 | 正しい | link_adaptation.py:425、:489、:433-434。__init__ で fill=0 は ValueError、reset では通る |
| 例 | sinr_eff_init=0 の場合、構築直後は 0 dB、reset() 後は -10 dB | L2 | 部分的に正しい | 引数なしの `reset()` は sinr_eff_init=1.0 を使うので 0 dB で、構築直後と同じ。`reset(sinr_eff_init=0)` の場合にだけ -10 dB になり、最初の MCS が 5 から 3 に下がる |
| 例 | reset(0, fill=0) では -inf になり、フィードバックが来るまで最低の MCS が続く | L2 | 正しい | sinr_eff_db_last=[-inf,-inf]、3 スロットとも MCS 3（最低の利用可能な MCS）。20 dB のフィードバックの後は MCS 27 |
| 到達性 | — | L2 | — | チュートリアルの使い方（既定値で構築し、引数なしで reset()）では差がない |

- 事象: 再現（例の一部は条件が違う）。実害: 条件付き（最初のスロットだけ）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 18 — phy_abstraction.py:275（TransportBlockNR の派生クラスの call が無視される）

スクリプト: `f15_f18_f19_f21_phy.py`、`f18b_tb_subclass.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | isinstance(…, TransportBlockNR) が派生クラスにも当てはまり、transport_block_size を直接呼ぶ | L1/L2 | 正しい | phy_abstraction.py:275-276。派生クラスの call は 0 回しか呼ばれない |
| 例 | 独自の分割は黙って無視され、TBLER は 3GPP の分割で計算される | L2 | 正しい | 12 dB・MCS20 で TBLER は、NR 0.030、派生クラス 0.030。同じ論理を TransportBlock の派生クラス（文書化された拡張点）で書いた対照では 0.015（call は 1 回呼ばれる） |
| 契約 | 拡張点として示されているのは TransportBlock なので契約不明 | L1 | 正しい | misc.py:1138-1143、phy_abstraction.py:67-73 |

- 事象: 再現。実害: 条件付き（契約不明の継承でだけ起きる）。証明にもとづく重要度: **Nit**（契約次第で Important）。報告と同じ。

## 指摘 19 — effective_sinr.py:275 / phy_abstraction.py:341-366（setter が検証の前に状態を書き換える）

スクリプト: `f06_f13_f19_eesm.py`、`f15_f18_f19_f21_phy.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 例 | 'typo.json' の例外を捕まえた後、beta_table は {} で、次の呼び出しは KeyError | L2 | 正しい | `beta_table = {}`、ファイル名は ['typo.json']、次の呼び出しは `KeyError 'index'` |
| 例 | 負の β を含む表は beta_table に入り、beta_tensor は前の表のまま | L2 | 正しい | beta_table['index'][1]=[-1.0, 2.0]、beta_tensor は変わらず、次の呼び出しは古い β で計算する |
| 事象 | PHYAbstraction も同じ | L2 | 正しい | 検証で例外が出た後、bler_table は不正な表に、ファイル名は新しい値になり、補間表は前のまま。call は古い補間表で動く。その後の格子の再設定では `ValueError max() iterable argument is empty` |

- 事象: 再現。実害: 条件付き（例外を捕まえて処理を続けた場合だけ）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 20 — topology.py:992（show(show_mirrors=True) のミラーの位置）

スクリプト: `f05_f20_hex_coords.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 原因 | center_loc とオフセット変位をオフセット座標のまま足す | L1 | 正しい | topology.py:991-995 |
| 例 | center_loc=(1,0) で、1 つ目のミラーの中心を (6.0, 0.0) に描く（正しくは (6.0, 1.732)） | L2 | 正しい | 図（Agg バックエンド）の赤い点から読み取ると (6.0, 0.0)、mirror_cell_loc では (6.0, 1.732) |
| 例 | 'axial'/'euclid' では違う位置に描く | L2 | 正しい | euclid と axial のどちらでも、描いた位置が mirror_cell_loc と一致しない。既定の中心 (0,0) では一致する |
| 影響 | 数値計算の _mirror_cell_loc は正しく、影響は図だけ | L1/L2 | 正しい | topology.py:689-691 |

- 事象: 再現（差し替えた show での対照実験はしていないので L2）。実害: 条件付き（既定以外の中心で、図だけ）。証明にもとづく重要度: **Nit**。報告と同じ。

## 指摘 21 — phy_abstraction.py:1082（logging.basicConfig が 2 回目以降は何もしない）

スクリプト: `f15_f18_f19_f21_phy.py`（.out）

| 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|
| 例 | 2 回目の filename_log='b.log' では b.log が作られず、2 回目のログも a.log に書かれる | L2 | 正しい | b.log は存在しない。a.log には 'BLER simulations started' が 2 回ある |
| 影響 | ルートロガー全体の設定を書き換える | L2 | 正しい | root のレベルは WARNING から INFO に、ハンドラ []→[FileHandler a.log] |

- 事象: 再現。実害: 条件付き（ログだけ）。証明にもとづく重要度: **Nit**。報告と同じ。

---

## 確認中に気づいたこと（元の指摘とは分けたもの）

- 指摘 3 と 7 の相互作用（将来:）: 指摘 3 の修正案（new_bler_table の末尾で再補間する）だけを入れると、指摘 7 の置き換えで CBS が 1 つになった MCS は補間に失敗し（`Too few points`）、BLER が inf になる。f03 で確認した（L2）。新しい問題ではなく、両方の指摘を修正するときの注意点。
- 指摘 9 の補足: 同じ原因（r_max<r_min で範囲が逆になる）で、最大距離（40 m）を超える UT も 9.2% あった。同じ指摘の言い換えなので、新しい問題には数えない。
- そのほかには、L2 で別の問題として報告できるものは見つからなかった。

## 試したが失敗した証明・制約

- f02: 最初の差し替えは、dedent 後のインデントが合わず置換が空振りした（AssertionError で検出）。直して再実行した。
- f04/f07: 対照の差し替えの初版は、インデントの誤りで SyntaxError になった。正規表現でインデントを取って直した。
- f15: setter の差し替えの初版は、デコレータ行が残って NameError になった。デコレータを外して直した。
- f01b: CPU と CUDA のテンソルの比較でデバイスが合わずエラーになった。直した。
- f09: `gen_hexgrid_topology('uma', max_bs_ut_dist=20)` は、UMa の既定の min 35 > 20 の検査で ValueError になった。min_bs_ut_dist=10 を明示して公開 API で再現した。
- f18: 最初に選んだ SINR（15 dB）では BLER=0 で、TBLER の差が見えなかった。SINR を振る f18b で差を示した。
- 指摘 6 の OLLA への影響: table 1 では MCS が既に上限に達するため差が出なかった（不再現）。table 2 で再現した。
- 指摘 4 の「Windows の NumPy 1.x では np.int32」: この環境は NumPy 2.5.5 なので、1.x の既定の整数型は確かめられない（json が np.int32 のキーを拒否することだけを確かめた）。
- 指摘 2 の SINR やスループットへの影響: 在圏サイトの NLoS 経路損失までは測った。干渉を含む SINR やスループットは測っていない。
- 指摘 20: 差し替えた show() での対照実験はしていない（L2 にとどめた）。
- 指摘 13 の 2 つ目の例（mcs=29・table 1 で隣の β を読む）: 実行すると ValueError になり、主張は成り立たなかった。

## 一覧

| id | location | 事象 | 実害 | L | 証明にもとづく重要度 | 報告 | 差 |
|---|---|---|---|---|---|---|---|
| 1 | src/sionna/sys/topology.py:1459 | 再現 | あり | L3 | Important | nit | ↑ |
| 2 | src/sionna/sys/topology.py:823 | 再現 | あり（下流は小さい） | L3 | Important | nit | ↑ |
| 3 | src/sionna/sys/phy_abstraction.py:340 | 再現 | あり | L3 | Important | nit | ↑ |
| 4 | src/sionna/sys/phy_abstraction.py:1209 | 再現 | あり（データ損失） | L3 | Important | nit | ↑ |
| 5 | src/sionna/sys/topology.py:155 | 再現 | 条件付き | L3 | Important | nit | ↑ |
| 6 | src/sionna/sys/effective_sinr.py:423 | 再現 | 条件付き | L3 | Important | nit | ↑ |
| 7 | src/sionna/sys/phy_abstraction.py:1198 | 再現 | あり（データ損失） | L3 | Important | nit | ↑ |
| 8 | src/sionna/sys/power_control.py:521 | 再現 | 条件付き | L3 | Important | nit | ↑ |
| 9 | src/sionna/sys/topology.py:788 | 再現 | 条件付き | L3 | Nit | nit | = |
| 10 | src/sionna/sys/utils.py:134 | 再現 | 条件付き | L2 | Nit | nit | = |
| 11 | src/sionna/sys/utils.py:155 | 再現 | 条件付き（契約次第） | L2 | Nit | nit | = |
| 12 | src/sionna/sys/link_adaptation.py:304 | 再現 | 条件付き | L2 | Nit | nit | = |
| 13 | src/sionna/sys/effective_sinr.py:300 | 再現（一部は誤り） | なし | L2 | Nit | nit | = |
| 14 | src/sionna/sys/topology.py:877 | 再現 | 条件付き | L2 | Nit | nit | = |
| 15 | src/sionna/sys/phy_abstraction.py:358 | 再現 | 条件付き | L2 | Nit | nit | = |
| 16 | src/sionna/sys/link_adaptation.py:438 | 再現 | 条件付き | L2 | Nit | nit | = |
| 17 | src/sionna/sys/link_adaptation.py:489 | 再現（例の一部は条件が違う） | 条件付き | L2 | Nit | nit | = |
| 18 | src/sionna/sys/phy_abstraction.py:275 | 再現 | 条件付き（契約次第） | L2 | Nit | nit | = |
| 19 | src/sionna/sys/effective_sinr.py:275 | 再現 | 条件付き | L2 | Nit | nit | = |
| 20 | src/sionna/sys/topology.py:992 | 再現 | 条件付き（図だけ） | L2 | Nit | nit | = |
| 21 | src/sionna/sys/phy_abstraction.py:1082 | 再現 | 条件付き（ログだけ） | L2 | Nit | nit | = |
