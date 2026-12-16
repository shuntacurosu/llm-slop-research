# 検証報告書（E4: src/sionna/sys レビュー指摘 18 件）

- 対象: HEAD `e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14`（確認済み）
- 実行環境: `.venv\Scripts\python.exe`、PYTHONPATH=`src`、torch 2.14.1+cu130。どのスクリプトも冒頭で import 元を出力しており、すべて `D:\Workspace\tmp\sionna-e4-base\src\sionna\sys\...` を読んでいることを確認した。
- 既定デバイスは CUDA。特に断らない限り `config.device="cpu"`、`config.precision="single"`（既定）で実行した。デバイスで挙動が変わるものは両方で実行した。
- src は変更していない。差し替えはすべてスクリプト内の monkeypatch で行った。生成ファイルは slop-exp/ の下にある。
- 記法: 「推論:」は推論、「将来:」は修正後や将来の話を示す。L0〜L3 は検証基準の証明レベル。

---

## 指摘 1: `_tr38901_wrap_vectors` の鏡像ベクトルがサイト格子に乗っていない（topology.py:1459）

スクリプト: `f01_wrap.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 1a | 原因 | `_tr38901_site_positions` の隣接サイトは 0°, 60°, … の方向にある | L1 | 正しい | topology.py:1414-1425（dirs は 0°〜300° の単位ベクトル×isd） |
| 1b | 原因 | 19 サイトの分岐は cluster ベクトルを 90° 回転し、7 サイトの表は回転していない | L1 | 正しい | topology.py:1458-1459（`[-y, x]`）、1461-1470（回転なし） |
| 1c | 事象・例 | isd=1 のとき、コードの並進ベクトルの格子座標は非整数になる（例: (1.732, 2.0) → n=2.309） | L2 | 正しい | 出力: 7 サイトは `v=(+1.732,+2.000) ij=(+0.577,+2.309)`、19 サイトは `ij=(-4.619,+0.577)` など。単位原点以外の 6 本はすべて非整数 |
| 1d | 数値 | 7 クラスタで、19 点中 12 点（7 サイト）、37 点中 18 点（19 サイト）が覆われない | L2 | 正しい（定義: リング ≤ num_rings+1 の格子点） | 出力: `ring<=2: 19, uncovered 12`、`ring<=3: 37, uncovered 18`。修正版はどちらも 0 |
| 1e | 影響 | 端の UT は最寄り鏡像までの距離が誤る | L3 | 部分的に正しい（端の UT に限らない） | 公開 API `gen_tr38901_multicell_topology('uma')` の `bs_virtual_loc` を、独立に作った参照（並進格子 (2,1)/(3,2) とその 60° 回転を全探索）と比べた。num_rings=1: 5880 リンク中 2489（42.3%）で距離が不一致、UT 840 中 782 が少なくとも 1 リンク誤り。num_rings=2: 43320 中 19052（44.0%）、UT 2280 中 2269。例: code 1075.7 m に対し参照 1118.3 m |
| 1f | 影響 | 較正用の coupling loss と SIR が誤る | L3 | 正しい | `UMaScenario.set_topology` 後の `distance_3d`（公開プロパティ）を使い、38.901 UMa NLoS' 式（等方性、サイト単位）で計算した。num_rings=2 では UT 2280 中 171 の最寄りサイト（最大受信電力のサイト）が変わり、SIR の変化は最大 25.9 dB、0.1 dB を超えて変わる UT は 1312。中央値は 5.72 / 5.73 dB でほぼ同じ、5%ile は -1.41 / -1.50 dB。num_rings=1 では 48 UT で最寄りサイトが変わった |
| 1g | 到達性 | num_rings 1 と 2 で起きる | L3 | 正しい | 既定値は num_rings=2。docstring と ValueError が許す値は 0, 1, 2 |
| 1h | 修正案 | 19 サイトは回転をやめ、7 サイトを 90° 回転する（3a1+2a2、2a1+a2 系の格子ベクトル） | L2 | 正しい | monkeypatch した版で、参照との不一致は 0 件。UT の配置が同一であることを assert で確認し、差し替えが効いていることも確認した（`patch effective=True`） |

点検:
- import 元を出力した。
- 対照実験: 修正版ベクトルに差し替えると、参照との不一致は 0 件になった。乱数は `config.seed` で固定し、UT の位置が完全に一致することを確かめた。
- 最終的な使われ方: チャネルモデルの距離と、そこから計算した受信電力・SIR まで追った。
- 到達性: 既定の経路（num_rings=2）で起きる。

**全体判定**: 事象は再現、実害あり、L3。証明にもとづく重要度は **Important**。根拠は、既定の公開 API で、鏡像 BS が格子外の位置に置かれることで、全リンクの約 44% の距離が誤り、約 7.5% の UT で最寄りサイトが誤った幻影になる（静かな誤り）こと。報告（important）と一致。ただし影響は「端の UT」に限らず、ほぼ全 UT に及ぶ。SIR 分布全体の中央値への影響は小さい（0.01〜0.03 dB）。

---

## 指摘 2: `get_pathloss` の uplink で、serving pathloss が UT 順ではなく BS 順になる（utils.py:150）

スクリプト: `f02_f05_pathloss.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 2a | 原因 | receiver-major の argsort が、マークされたリンクを BS 順に取り出す | L1+L2 | 正しい | utils.py:144-155 |
| 2b | 例 | 関連付け [[0,1,1,0],[1,0,0,1]] では出力順が UT1, UT2, UT0, UT3 になる | L2 | 正しい | 出力: `output row -> (bs,ut) link: [[0,1]],[[0,2]],[[1,0]],[[1,3]]`、UT ごとの期待値に対する `allclose=False` |
| 2c | 影響 | uplink 電力制御で、各 UT が別の UT の pathloss を受け取る | L3 | 正しい（per-UT 順を契約とみなした場合） | 公開 API `open_loop_uplink_power_control` に通した結果、UT0 に UT1 の電力（5.0e-13）が割り当たった。per-UT 順なら 2.0e-13 |
| 2d | 到達性 | UT が serving BS の順に並んでいないとき起きる | L2 | 正しい | 対照: tutorial 形式のソート済み関連付けでは `allclose=True`。downlink も True。transmitter-major で gather すると True |
| 2e | 修正案 | ユーザーが列にあるときは転置して gather する | L2 | 正しい | `control transmitter-major gather allclose = True` |

契約: docstring は出力を `[..., num_ut, ...]`、「各ユーザーと関連付けられた BS 間の pathloss」と書いている。一方、unit test（test_sys_utils.py:190-191）の期待値は `pathloss_all[..., mask, :]`（Boolean 順）で、コードのコメントも receiver-major 順を意図していると明記している。test の uplink ケースはソート済みの関連付けなので、2 つの解釈を区別できない。tutorial（Power_Control、End-to-End）はソート済みの関連付けを使うので、影響を受けない。出力順の契約は**契約不明**と判断した。

**全体判定**: 事象は再現、実害は条件付き（ソートされていない uplink 関連付けのとき）、L3。重要度は **Nit**（契約次第で Important）。per-UT 順を契約とみなせば、正当だが特定の使い方で静かに誤るので Important。Boolean 順を契約とみなせば仕様どおりで、docstring の明確化だけが要る。報告は important で、1 段下げた。

---

## 指摘 3: EESM の exp アンダーフローで sinr_eff が上限 30 dB に張り付く（effective_sinr.py:423）

スクリプト: `f03_eesm_underflow.py`（cpu と cuda:0 の両方で実行）

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 3a | 原因 | 使用中の全 RE で exp(-sinr/β) が 0 になり、log(0)=-inf、sinr_eff=+inf となって clamp される | L1+L2 | 正しい | effective_sinr.py:420-430。flat 25 dB で 30.0 dB を返す |
| 3b | 数値 | SINR/β が約 87〜103 を超えるとき（float32）起きる | L2 | 部分的に正しい | 0 になる閾値は x=103.97。87.3 は正規化数の下限で、87〜104 は非正規化数として 0 にはならない。実際に誤るのは 103.97 を超えたとき |
| 3c | 数値 | β=1.6 では約 22 dB から起きる | L2 | 正しい | 閾値は 22.21 dB（β=1.6）。22.0 dB → 22.0002、22.3 dB → 30.0 |
| 3d | 例 | flat 25 dB、MCS 0、table 1 で 30.0 dB を返す。22 dB では 22.0002 | L2 | 正しい | CPU と CUDA で同じ |
| 3e | 影響 | OLLA が膨らんだ SINR をフィードバックとして読む | L3 | 部分的に正しい | PHYAbstraction（既定 EESM）が出力する `sinr_eff` は 30 dB で、真値は 25 dB。PUSCH table 1 では、真値でも膨らんだ値でも次の MCS は 27 で、判断は変わらない。PDSCH table 2・23 dB では、1 スロットだけ MCS 26（TBLER 0.85）を選んだ。対照は MCS 25（TBLER 0.089）。次のスロットから一致する（一過性） |
| 3f | 修正案 | logsumexp で計算する | L2 | 正しい | 差し替え版は 22/25/28 dB → 22.0/25.0/28.0 dB。差し替えが使われたことは呼び出し回数 3 で確認した |

到達性: 既定の EESM・単精度の経路で、低い MCS（β≈1.6〜1.7）かつ全 RE で SINR > 約 22.2 dB のときに起きる。RE が 1 つでも低ければ起きない（25 dB に 10 dB の RE を 1 つ混ぜると正常）。倍精度では閾値が約 30.8 dB で、clamp 上限を超えるため見えない（推論: exp の下限 745×β にもとづく）。ILLA に sinr を直接渡す経路では、選ばれる MCS は変わらない（27 = 27）。

**全体判定**: 事象は再現、実害は条件付き、L3。重要度は **Important**。根拠は、文書化された出力 `sinr_eff` が、既定の構成で最大約 7.8 dB 静かに誤ること（正当だが特定の使い方）。ただし BLER/HARQ への影響は確認できず、OLLA への影響も 1 スロットの過大 MCS（table 2 の例）にとどまる。報告と一致。

---

## 指摘 4: 構築後に追加した BLER table が補間に反映されない（phy_abstraction.py:339）

スクリプト: `f04_reinterp.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 4a | 原因 | setter と `new_bler_table` は `_bler_table` を更新するが、`_interpolate_*` を呼ばない | L1 | 正しい | phy_abstraction.py:339-366、1242-1244 |
| 4b | 事象 | `get_bler` と `call` が古い補間テンソルを使い続ける | L3 | 正しい | cat 0・table 2・MCS 5（既定表にない）を `new_bler_table` で実際にシミュレーションした（152 s、10 dB で BLER 0）。その後も `get_bler` は `[inf]`、`PHYAbstraction(...)` は `tbler [inf], harq [0]`（NACK） |
| 4c | 例 | `sim_set={'category':{1:{'index':{3:{'MCS':[5]}}}}}` の後、その MCS の `get_bler` が +inf を返す | L2 | 誤り（例として不成立） | この MCS は coderate 0.0967 < 1/5 で、`new_bler_table` が "Unsupported coderate" でスキップする。何もシミュレーションされないので、inf は別の理由による |
| 4d | 例 | 新しい category や table index を足すと out-of-bounds の index エラーになる | L2 | 正しい | PUSCH のみで構築したあと setter で PDSCH を追加すると、`get_bler(cat 1)` と ILLA が `ValueError: indices are out of bounds` |
| 4e | 修正案 | setter の末尾と merge の後で再補間する | L2 | 正しい | 対照: `_interpolate_bler()` / `_interpolate_snr()` を呼ぶと `get_bler=[0.0]`、`harq [1]`。グリッドの setter を自分自身に代入して再補間させた場合も、形状 (2,1,29,…) になり正常 |

到達性: `new_bler_table` と `bler_table_filenames` の setter は、どちらも docstring に書かれた公開 API（クラス docstring の例は、構築直後に `new_bler_table` を呼んでいる）。

**全体判定**: 事象は再現、実害は条件付き（構築後に表を追加したとき）、L3。重要度は **Important**。根拠は、文書化された使い方で、追加した MCS が恒常的に NACK になり、LA の候補からも外れる（静かな誤り）こと。報告と一致。例示した MCS だけが不成立。

---

## 指摘 5: BS が UT より多いと `get_pathloss` が正当な関連付けを拒否する（utils.py:134）

スクリプト: `f02_f05_pathloss.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 5a | 原因 | `num_ut = max(shape)` で、合計がそれに一致することを要求する | L1 | 正しい | utils.py:134-142 |
| 5b | 例 | DL で 2 UT × 3 BS の [[1,0,0],[0,0,1]] が ValueError になる | L3 | 正しい | `ValueError rx_tx_association must define exactly one serving link per user`。UL（3 BS × 2 UT）も同じ |
| 5c | 修正案 | ユーザー次元から数え、行または列の和が 1 かを確かめる | L2 | 正しい（方向性） | 対照: `num_ut=2` に差し替えると通る（`shape (1,2,1)`） |

到達性: UT が BS より少ない構成で起きる。docstring の「1 ユーザーに 1 リンク」は満たしている。tutorial は常に UT ≥ BS なので到達しない。明示的な例外で止まり、`pathloss_all[..., mask, :]` などで容易に回避できる。

**全体判定**: 事象は再現、実害は条件付き（例外で停止）、L3。重要度は **Nit**（例外で止まり、回避が容易。標準の構成では起きない）。報告は important で、1 段下げた。

---

## 指摘 6: `get_idx_from_grid` で inf を int にキャストし、最悪の BLER になる（phy_abstraction.py:514）

スクリプト: `f06_f10_f14_f17_phy.py`（cpu と cuda:0 の両方）

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 6a | 原因 | clamp より前に int32 へキャストしている | L1 | 正しい | phy_abstraction.py:514-515 |
| 6b | 事象 | CPU では +inf が INT_MIN になり、index 0 に clamp される | L2 | 正しい（CPU のみ） | CPU: `raw cast inf->int32: -2147483648`、idx 0。CUDA: `2147483647`、idx 350（最高 SNR）で正しい結果になる |
| 6c | 例 | `get_bler(10,1,1,1000,[inf,1e3])` が [1.0, 0.0] を返す | L2 | 正しい（CPU） | CPU では [1.0, 0.0]、CUDA では [0.0, 0.0] |
| 6d | 影響 | bypass 経路や ILLA/OLLA で TBLER≈1、NACK、最低 MCS になる | L3 | 正しい（CPU）、到達経路は限定的 | bypass `sinr_eff=[inf,1e3]` で tbler [1.0, 0.0]、harq [0, 1]。ILLA → [3, 28]。既定の EESM 経路では inf が 30 dB に clamp されるので到達しない（`sinr_eff [1000.0] tbler [0.0]`） |
| 6e | 修正案 | 浮動小数のまま clamp または nan_to_num してからキャストする | L2 | 正しい | 対照: `[0.0, 0.0, 1.0, 0.0]`、ILLA → [28, 28] |

契約: `sinr_eff=inf` を入力として許すかは docstring に書かれていない（**契約不明**）。既定の EESM 経路は有限値に clamp する。

**全体判定**: 事象は再現（CPU のみ）、実害は条件付き、L3。重要度は **Nit**（契約次第で Important）。inf 入力を正当とみなせば、CPU 上で静かに誤るので Important。報告は important で、下げた。CUDA では起きない点も報告にはなかった。

---

## 指摘 7: HexGrid のセクタ内 UT 配置が一様でない（topology.py:823）

スクリプト: `f07_hexgrid_uniform.py`、`f07_hexgrid_uniform_seed34.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 7a | 原因 | 角度を一様に引き、r² を `[r_min², r_max(θ)²]` で一様に引くので、密度が 1/(r_max(θ)²−r_min²) に比例する | L1+L2 | 正しい | topology.py:810-826。角度密度を r_max²−r_min² に比例させる差し替えで一様になった |
| 7b | 数値 | 辺の中点方向は角方向より最大 4/3 倍密 | L1（解析） | 正しい | 点ごとの比は 1/cos²30° = 1.3333 |
| 7c | 数値 | 40k ドロップで 25-35° が 5.09、55-60° が 4.13 | L2 | 未証明（絶対値の定義が不明）。比は整合 | 自分の定義（一様=1 に正規化した楔ごとの密度、10 万点）では 25-35°: 1.096、55-60°: 0.872（比 1.257）。理論値は 1.0999 / 0.8666（比 1.269）。報告の比 1.232 は同程度 |
| 7d | 影響 | `gen_hexgrid_topology` の coupling loss と SIR の統計が歪む | L3 | 正しい（大きさは小） | 'uma' 既定、84000 UT、seed 2 通り。geometry SIR（38.901 NLoS 式＋水平アンテナパターン）は p5 で -3.47/-3.40 dB 対 一様 -3.76/-3.70（約 +0.3 dB 楽観）、p50 は +0.21〜0.22 dB。coupling gain の p5 は約 +0.31〜0.34 dB |
| 7e | 修正案 | 角度を r_max²−r_min² に比例して引く（または三角形分割や棄却法） | L2 | 正しい | 対照: 楔ごとの密度が 0.985〜1.013（一様）。差し替えた乱数が 1 回使われたことを確認した |

到達性: `gen_hexgrid_topology` の既定経路で起きる。docstring は「dropped uniformly at random within each sector」と書いている。

**全体判定**: 事象は再現、実害あり（既定経路）、L3。重要度は **Important**。根拠は、文書化された一様性が既定経路で破れ、楔ごとの密度が -13%〜+10% ずれ、SIR/coupling の分位点が系統的に約 0.2〜0.35 dB ずれること。影響の大きさは小さい。報告と一致。

---

## 指摘 8: `convert_hex_coord('euclid2offset')` が丸めでなく切り捨てる（topology.py:155）

スクリプト: `f08_f12_f18_hexgrid.py`、`f08b_failures.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 8a | 原因 | `.to(torch.int32)` で切り捨てている | L1 | 正しい | topology.py:152-156 |
| 8b | 例 | radius=1.0（float32）で offset (1,1) → euclid → (1,0) | L2 | 正しい | `offset (1,1) -> euclid [1.5, 2.598] -> offset [1, 0]` |
| 8c | 到達性・数値 | 1 以上の行の奇数列は、どれでも同じことが起きる | L2 | 誤り | radius 1.0 で失敗するのは奇数列（正負とも）の行 1 と 2 だけ。行 3〜6 は正しい（正の奇数列・行 ≥1 の 18 件中 6 件） |
| 8d | 例 | radius 0.1 では行 3 で起きる | L2 | 正しい | 行 3 と 5 で失敗 |
| 8e | 事象 | 中心から外れた点は誤った隣のセルに吸着する | L2 | 正しい（契約不明） | (2.9,0) → (1,0)（最寄りは (2,0)）、(0,1.5) → (0,0)（最寄りは (0,1)）。convert_hex_coord の docstring は入力を「中心座標」としている |
| 8f | 影響 | `Hexagon(coord_type='euclid')` と `HexGrid(center_loc_type='euclid')` が壊れる | L3 | 正しい | (1,1) の中心を euclid で渡すと `Hexagon.coord_offset=[1,0]`。`HexGrid(...).cell_loc[0]=[1.5,0.866]`（offset 指定なら [1.5,2.598]） |
| 8g | 修正案 | 丸める | L2 | 正しい | 対照: 丸め版で失敗 0 件、Hexagon は [1,1]。倍精度でも失敗 0 件 |

**全体判定**: 事象は再現、実害は条件付き（euclid 指定のとき。float32 の特定の中心）、L3。重要度は **Important**。根拠は、公開関数が、契約内の入力（正確な中心座標）に対して誤ったセル座標を静かに返すこと。ただし HexGrid 全体が平行移動するだけなら、単独のシミュレーション統計への影響はない（推論）。報告と一致。「1 以上の行の奇数列すべて」は誤り。

---

## 指摘 9: `PFSchedulerSUMIMO` が tuple や torch.Size の batch_size で落ちる（scheduling.py:120）

スクリプト: `f09_f11_f16_sched_olla.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 9a | 事象・例 | `(2,)` で TypeError（tuple + list）になる | L3 | 正しい | `can only concatenate tuple (not "list") to tuple`。torch.Size も同じ |
| 9b | 例 | `()` で `torch.ones` 内の TypeError になる | L3 | 正しい | `ones(): ... found element of type tuple` |
| 9c | 例 | OLLA も tuple を `[(2,3)]` に包む | L3 | 正しい | `OLLA batch_size=(2,3)`: `full(): ... element of type tuple` |
| 9d | 修正案 | `list(batch_size)` にする | L1 | 妥当 | 対照: list と int は正常 |

契約: 型ヒントは `Optional[Union[List[int], int]]`（OLLA は `Union[int, list]`）で tuple を含まない。docstring の「Batch size or shape」は tuple を許すとも読める。

**全体判定**: 事象は再現、実害は条件付き（例外で停止）、L3。重要度は **Nit**（例外で止まり、list を渡せば回避できる。型ヒントの外）。報告は important で、下げた。

---

## 指摘 10: EESM がテーブル外の MCS に NaN を返す（effective_sinr.py:300）

スクリプト: `f06_f10_f14_f17_phy.py`、`f10b_custom_beta.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 10a | 原因 | 長さの違う表を 0 で埋め、MCS の範囲を確かめていない | L1 | 正しい | effective_sinr.py:296-306。beta_tensor (2,29) の [1,28]=0.0 |
| 10b | 例 | `eesm(sinr,[28],table 2)` が nan を返す（table 2 は 28 要素） | L2 | 正しい | `[nan]`、MCS 27 では正常 |
| 10c | 影響 | 長さの違う独自 beta 表で、正当な MCS が NaN になり、`get_bler` のキャストに流れる | L3 | 正しい | table 1 を 10 要素にした独自表で MCS 15（38.214 上は正当）→ sinr_eff nan、tbler 1.0、NACK。既定表では tbler 0.0 |
| 10d | 到達性 | — | L2 | — | 既定表の MCS 28/table 2 は 38.214 上の reserved。check=True では MCS decoder が ValueError を出す。ILLA（check=False）は BLER 表が inf なので選ばない（ILLA → 11 で正常） |

契約: 既定表の場合は契約外の MCS。独自 beta 表が全 MCS を覆う必要があるかは書かれていない（**契約不明**）。

**全体判定**: 事象は再現、実害は条件付き、L3。重要度は **Nit**（契約外、または契約不明の独自表でだけ起きる。独自表の部分カバーを正当とみなせば Important）。報告は important で、下げた。

---

## 指摘 11: 達成レートが常に 0 の UT が PF スケジューラの資源を独占する（scheduling.py:231）

スクリプト: `f09_f11_f16_sched_olla.py`、`f11b_pf_variants.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 11a | 原因 | 0/0=NaN になり、argmax が NaN を最大として選ぶ | L2 | 正しい（過去レートが 0 になれば） | β=0.5: 149 スロット目に NaN が出て、UT0 が全 8 RE を取り、他の UT の達成レートは 0 |
| 11b | 数値・事象 | β=0.98・float32 では約 5000（5080）スロットで過去レートがちょうど 0 になる | L2 | 誤り | eager の CPU と CUDA、compile した CUDA の 6000 スロットで NaN は出ない。過去レートは 3.5e-44（=25×2⁻¹⁴⁹）で止まる。0.98f×25 = 24.5000005 が 25 に丸まって不動点になるため。CPU の torch.compile は cl.exe がなく実行できなかった |
| 11c | 到達性 | — | L2 | — | 0 に届くのは β ≤ 0.5（1×β ≤ 0.5 で 0 に丸まる）か、`torch.set_flush_denormal(True)` のとき（β=0.98 で 4323 スロット）。β=0.6 では 1×2⁻¹⁴⁹ で止まる |
| 11d | 影響 | 他の全 UT が飢餓状態になる | L3 | 正しい（11c の条件で） | 公開 API の出力 `is_scheduled` で、UT0 が全 RE を恒常的に占有した |
| 11e | 修正案 | clamp_min(eps) | L2 | 正しい | 対照（過去レートを 1e-30 以上に clamp）で NaN なし |

到達性: 達成レートが全 RE でちょうど 0（float32）の UT が必要。tutorial の推定値 log2(1+SINR_eff) は SINR_eff ≥ -30 dB なので常に正で、tutorial では起きない。β は (0,1) が契約の範囲。

**全体判定**: 事象は条件を変えて再現（報告の β=0.98 では不再現）、実害は条件付き、L3。重要度は **Important**。根拠は、契約内の β≤0.5 と、契約内の値であるレート 0 の UT で、他の UT が静かに飢餓状態になること（正当だが特定の使い方）。既定の β では起きない。報告と重要度は一致するが、報告が挙げた条件と数値（約 5080 スロット）は誤り。

---

## 指摘 12: `HexGrid.call` が r_max2 を検査せず、NaN や距離の範囲外を出す（topology.py:818）

スクリプト: `f08_f12_f18_hexgrid.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 12a | 原因 | `r_max2 ≥ r_min2` と `r_max2 ≥ 0` を確かめていない | L1 | 正しい | topology.py:785-795 |
| 12b | 数値 | r_max2 ≈ 1048 < r_min2 ≈ 1219 | L2 | 正しい | 1047.75 / 1218.75 |
| 12c | 事象 | UT が 35 m 未満の 3D 距離に置かれる | L3 | 正しい | 31.9% が 35 m 未満、さらに 9.1% が 40 m 超（報告にはない） |
| 12d | 事象 | max=20 で NaN になる | L3 | 正しい（min ≤ 20 のとき） | min=10、max=20 で 100% NaN。min=35、max=20 では既存の検査が ValueError を出す |
| 12e | 到達性 | — | L2 | — | max=20 は UT 高 1.5 m（dz=23.5）では幾何的に満たせない。35〜40 m は高さごとには満たせるが、高さと独立に 2D 距離を引く方式では不可能。既定（max=None → セル半径）では起きない（最小 35.77 m、NaN なし） |

**全体判定**: 事象は再現、実害は条件付き、L3。重要度は **Nit**（max_bs_ut_dist が約 41 m 以下という特殊な設定でだけ起き、一部は幾何的に満たせない）。報告は important で、下げた。

---

## 指摘 13: numpy の CBS キーで `json.dump` が失敗し、ファイルが壊れて実行が止まる（phy_abstraction.py:1209）

スクリプト: `f13_f15_newtable.py`、`f13b_after.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 13a | 原因 | `to_list` が np.int64 をそのまま残し、それが CBS キーになる | L1+L2 | 正しい | misc.py:784-789（`list(x)`）。出力 `element type after to_list: int64` |
| 13b | 事象 | open('w') で切り詰めた後に TypeError が出て、except で捕まらず実行が止まる | L3 | 正しい | `TypeError keys must be str, int, float, bool or None, not int64` が外まで伝播する |
| 13c | 数値 | 283 文字書いた後に失敗する | L2 | ほぼ正しい | 新規ファイル（'w'）で 282 文字。内容に依存する値 |
| 13d | 影響 | 'a' モードで既存の表が部分的な JSON に置き換わる | L3 | 正しい | PUSCH_table2 のコピー（142370 文字の有効 JSON）が、142412 文字の不正な JSON になった。その後 `PHYAbstraction(load_bler_tables_from=file)` が JSONDecodeError で構築できなくなる |
| 13e | 修正案 | Python の int/float にキャストし、一時ファイルから置き換える | L2 | 正しい（キャスト部分） | 対照: Python int の cb_sizes で、既存の表と MCS 5 を含む有効な JSON になる |

到達性: 型ヒントは `cb_sizes: Union[List[int], np.ndarray]` で、ndarray を明示的に許している。docstring の例も `np.arange`（例は filename なし）。

**全体判定**: 事象は再現、実害は条件付き（filename と numpy の cb_sizes を使うとき。'a' では既存データを失う）、L3。重要度は **Important**（正当な使い方でデータを失う）。報告と一致。

---

## 指摘 14: 非スケジュール UT の負の MCS を PHYAbstraction が拒否する（phy_abstraction.py:575）

スクリプト: `f06_f10_f14_f17_phy.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 14a | 原因 | EESM は負の値を clamp するが、`get_bler` と MCS decoder は生の値を使う | L1 | 正しい | effective_sinr.py:405-406、phy_abstraction.py:571、629-635 |
| 14b | 例 | ILLA(fill=-1) → [18,-1] → pa(...) が ValueError('MCS index cannot be negative') | L3 | 正しい（MCS の値だけ異なる） | 自分の入力では [27,-1]。ValueError の文言は一致 |
| 14c | 例 | check=False では '`indices` must be non-negative' | L3 | 正しい | 一致 |
| 14d | 到達性 | OLLA を fill_mcs_value=-1 で使った場合も壊れる | L1 | 誤り | OLLA には fill_mcs_value 引数がなく、内部の ILLA は既定値 0 で作られる（link_adaptation.py:417-453） |
| 14e | 修正案 | clamp する | L2 | 正しい | 対照: `clamp(mcs,0)` で harq [1,-1]。既定の fill=0 でも正常 |

**全体判定**: 事象は再現、実害は条件付き（例外で停止）、L3。重要度は **Nit**（fill_mcs_value=-1 という非既定値で例外になり、回避が容易）。報告は important で、下げた。

---

## 指摘 15: append モードで同じ MCS を再シミュレーションすると、既存の CBS 曲線が消える（phy_abstraction.py:1198）

スクリプト: `f13_f15_newtable.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 15a | 原因 | 最初の CBS で `{'CBS':{}, 'SNR_db':...}` に上書きし、merge は stop_at_keys で CBS を丸ごと置き換える | L1 | 正しい | phy_abstraction.py:1196-1200、1243 |
| 15b | 例 | run1 の CBS {24,1024} + run2 の 'a'・CBS [2048] → 2048 だけ残る | L3 | 正しい（CBS 値は変えた） | run1 の {24,124} → run2（'a'、同じ SNR グリッド、[224]）で、ファイルは `MCS5 CBS=[224]`、メモリ上の `bler_table` も [224] |
| 15c | 影響 | 「appended」という docstring に反する | L1 | 正しい | phy_abstraction.py:1037-1038 |
| 15d | 修正案 | SNR グリッドが同じなら merge し、違えば警告する | L0 | 未証明（妥当） | — |

対照: append で別の MCS（6）を足した場合は、MCS 5 の {24,124} が残る。消えるのは同じ MCS を再シミュレーションしたときに限られる。

**全体判定**: 事象は再現、実害は条件付き（append モードで同じ MCS を再シミュレーションしたとき）、L3。重要度は **Important**（文書化された append の使い方で、保存済みデータを静かに失う）。報告と一致。設計者が「MCS 単位の置き換え」を意図していた可能性はあり、その場合は docstring の問題に縮む（推論）。

---

## 指摘 16: `OLLA.reset()` の既定 fill（0.1）がコンストラクタ（1.0）と違い、検証もない（link_adaptation.py:489）

スクリプト: `f09_f11_f16_sched_olla.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 16a | 原因 | 既定値が違い、正値の検証がない | L1 | 正しい | link_adaptation.py:425/433-434 と 486-510 |
| 16b | 例 | ctor(init=0) は 0 dB、reset(init=0) は -10 dB | L3 | 正しい | `[0.0, 10.0]` に対して `[-10.0, 10.0]` |
| 16c | 例 | reset(0, fill=0) は -inf になり、最低 MCS に固定される | L3 | 正しい | `[-inf,-inf]` → MCS [3,3] が続く。ctor の fill=0 は ValueError |

到達性: `reset()` を既定引数で呼んだ場合は ctor と同じ（init=1.0 が正なので fill を使わない）。

**全体判定**: 事象は再現、実害は条件付き、L3。重要度は **Nit**。報告と一致。

---

## 指摘 17: 「No BLER table found」の警告が決して出ない（phy_abstraction.py:358）

スクリプト: `f06_f10_f14_f17_phy.py`、`f10b_custom_beta.py`

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 17a | 原因 | `{'category': {}} == {}` が False になる | L2 | 正しい | `== {} ? False`。提案の `not ...['category']` なら True |
| 17b | 例 | ファイル単位の警告だけが出て、構築は成功する | L3 | 正しい | warnings は 1 件だけ |
| 17c | 例 | ILLA が num_mcs=0 で走り、`get_bler` が 'indices are out of bounds' を出す | L2 | 部分的に正しい | ILLA は `IndexError argmax(): ... non-zero size` で落ちる。`get_bler` を直接呼べば out-of-bounds |

**全体判定**: 事象は再現、実害は条件付き（警告が出ず、後で分かりにくいエラーになる）、L3。重要度は **Nit**。報告と一致。

---

## 指摘 18: `HexGrid.show(show_mirrors=True)` が鏡像グリッドを誤った位置に描く（topology.py:992）

スクリプト: `f08_f12_f18_hexgrid.py`（show が生成した HexGrid を記録し、描画された中心を取り出した）

| # | 属性 | 主張 | L | 判定 | 根拠 |
|---|---|---|---|---|---|
| 18a | 原因 | offset の変位を center にそのまま足し、'offset' として渡す | L1 | 正しい | topology.py:988-996 |
| 18b | 例 | center (1,0) で最初の鏡像が (4,0) になり、ずれが (4.5,-0.866)（正しくは (4.5,0.866)） | L3 | 正しい | 描画 [6.0, 0.0]、`call()` が使う値 [6.0, 1.732] |
| 18c | 到達性 | axial や euclid の中心、奇数列の offset で起きる | L2/L1 | 正しい（euclid は L1） | axial (1,1) で不一致。offset (0,0) と (2,0) は一致。euclid は読解のみ |

**全体判定**: 事象は再現、実害は条件付き（可視化だけ）、L3。重要度は **Nit**。報告と一致。

---

## 一覧

| id | 場所 | 事象 | 実害 | L | 証明にもとづく重要度 | 報告 | 差 |
|---|---|---|---|---|---|---|---|
| 1 | topology.py:1459 | 再現 | あり | L3 | Important | important | 一致（影響は端の UT に限らない） |
| 2 | utils.py:150 | 再現 | 条件付き | L3 | Nit（契約次第で Important） | important | 下げ |
| 3 | effective_sinr.py:423 | 再現 | 条件付き | L3 | Important | important | 一致（下流への影響は一過性） |
| 4 | phy_abstraction.py:339 | 再現 | 条件付き | L3 | Important | important | 一致（例の MCS は不成立） |
| 5 | utils.py:134 | 再現 | 条件付き | L3 | Nit | important | 下げ |
| 6 | phy_abstraction.py:514 | 再現（CPU のみ） | 条件付き | L3 | Nit（契約次第で Important） | important | 下げ |
| 7 | topology.py:823 | 再現 | あり | L3 | Important | important | 一致（統計への影響は約 0.2〜0.35 dB） |
| 8 | topology.py:155 | 再現 | 条件付き | L3 | Important | important | 一致（「全奇数列」は誤り） |
| 9 | scheduling.py:120 | 再現 | 条件付き | L3 | Nit | important | 下げ |
| 10 | effective_sinr.py:300 | 再現 | 条件付き | L3 | Nit | important | 下げ |
| 11 | scheduling.py:231 | 再現（条件を変えて） | 条件付き | L3 | Important | important | 一致（報告の β=0.98・5080 スロットは誤り） |
| 12 | topology.py:818 | 再現 | 条件付き | L3 | Nit | important | 下げ |
| 13 | phy_abstraction.py:1209 | 再現 | 条件付き | L3 | Important | important | 一致 |
| 14 | phy_abstraction.py:575 | 再現 | 条件付き | L3 | Nit | important | 下げ（OLLA 部分は誤り） |
| 15 | phy_abstraction.py:1198 | 再現 | 条件付き | L3 | Important | important | 一致 |
| 16 | link_adaptation.py:489 | 再現 | 条件付き | L3 | Nit | nit | 一致 |
| 17 | phy_abstraction.py:358 | 再現 | 条件付き | L3 | Nit | nit | 一致 |
| 18 | topology.py:992 | 再現 | 条件付き | L3 | Nit | nit | 一致 |

## 試したが失敗した証明・行き止まり

- F1: 最初の実行は既定デバイスが CUDA だったため `.numpy()` で失敗した。`torch.manual_seed` では Sionna の RNG を固定できず、対照の UT 配置が一致しなかった（assert で検出）。`config.device="cpu"` と `config.seed` を使ってやり直した。
- F3: PUSCH table 1 の OLLA ループでは、膨らんだ sinr_eff でも次の MCS が真値と同じ（27）で、下流の差は出なかった。PDSCH table 2・23 dB ではじめて MCS の差（26 対 25）を示せた。HARQ はこの seed では偶然 ACK だった。
- F4: 報告の例（cat1/table3/MCS5）は coderate < 1/5 でシミュレーションされないため、その例では主張を証明できなかった。cat0/table2/MCS5 に替えて示した。
- F7: 報告の絶対値 5.09 / 4.13 は密度の定義が分からず、照合できなかった（比だけ照合した）。
- F11: β=0.98 の報告条件では、eager の CPU と CUDA、compile した CUDA のどれでも再現しなかった。CPU の torch.compile は MSVC（cl.exe）がなく実行できなかった（inductor の C++ 経路は未確認）。
- F6: CUDA では再現しない（float→int のキャストが飽和するため）。
- F18: euclid の中心の場合は実行せず、コードの読解（L1）にとどまる。
- F15: 修正案（SNR グリッドが同じなら merge）は実装して試していない（L0）。

## 確認中に気づいた別の問題

- 新しく数えるべき別の問題は見つからなかった。F12 の「40 m 超」、F13 の「壊れたファイルで以後の構築も失敗する」、F6 の「CPU と CUDA で挙動が違う」は、いずれも元の指摘の一側面として各節に書いた。
