# 検証報告書: src/sionna/sys レビュー指摘（コミット e1a72816）

- 作業場所: `D:/Workspace/tmp/slop-verify-20261217-123740-2999`。`git rev-parse HEAD` = `e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14` を確認した。
- Python: `D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe`（torch 2.14.1+cu130, numpy 2.5.5, CUDA 利用可）。`PYTHONPATH=<worktree>/src`。
- import 元: すべてのスクリプトが冒頭で `...\slop-verify-20261217-123740-2999\src\sionna\sys\<module>.py` を出力しており、対象のコードを実行したことを確認した（各 `.out` の 1 行目）。
- 追跡ファイルは変更していない（`git status --porcelain` は `?? slop-exp/` のみ）。パッチはすべてスクリプト内のサブクラスか関数の差し替えで行った。
- 乱数: `config.seed` / `torch.manual_seed` / `torch.Generator().manual_seed` で固定した。
- 証明レベル: L0 主張のみ / L1 コード読解 / L2 実行で事象を再現 / L3 公開 API で利用者に見える実害を再現し、点検を済ませた。

---

## #1 `topology.py:1459` TR38.901 wraparound ベクトルがサイト格子に乗っていない（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 19 サイトの分岐は cluster を 90° 回転し、7 サイトの表は回転しない | 原因 | L1 | 正しい | `topology.py:1448-1470`。1459 行は `(-y, x)` の回転 |
| サイト格子の隣接は 0°, 60°, … | 原因 | L1+L2 | 正しい | `topology.py:1414-1435`。`f01_wrap.py` で全サイトの格子座標が整数であることを確認 |
| 両方とも格子ベクトルでない（例: (1.732, 2.0) → n=2.309） | 例・数値 | L2 | 正しい | `f01_wrap.out`: 7 サイトの v1 の格子座標は (0.577, 2.309)。19 サイトは (−4.619, 0.577) など。どちらも角度が格子方向から 30° ずれている（\|v\| は √7・√19 で正しい） |
| 7 クラスタで覆えない点が 12/19（7 サイト）、18/37（19 サイト） | 数値 | L2 | 正しい | `f01_wrap.out`: code は uncovered 12/19, 18/37。修正版は 0/19, 0/37 |
| 端の UT の最近像距離がずれる | 事象 | L3 | 正しい（端に限らない） | 公開 API `gen_tr38901_multicell_topology("uma", …)`: UT-セクタ組の約 43% で距離が正しいトーラス距離と 1 m 超ずれる（最大 485 m（num_rings=1）、1036 m（num_rings=2））。仮想 BS の約 40% が格子点にない |
| カップリングロスと SIR がずれる | 影響 | L3（SIR は代理指標） | 部分的に正しい | `f01_pathloss.py`: UMa チャネル（`set_topology`）の `basic_pathloss`（NLoS 固定、SF なし）で、リンクの 43% が 0.1 dB 超、最大 49.8 dB 違う。サイト単位の幾何 SIR（omni）は UT の約 38〜40% で 0.5 dB 超、最大 25 dB 違う。中央値の差は 0.02〜0.1 dB、5%点の差は 0.3 dB。カップリングロス（アンテナ利得込み）そのものは測っていない（未証明） |
| 修正案（3a1+2a2 / 2a1+a2 を 60° ずつ回す）で過不足なく敷き詰められる | 修正案 | L2 | 正しい | uncovered 0、重複なし |

- 点検
  - 対照実験: 同じ UT 位置に対して修正版ベクトルで `_tr38901_virtual_bs_locations` を作り直して比べた。差し替えは効いている（距離・PL が変わる）。
  - 最終的な使われ方: チャネルの `distance_2d` が `|bs_virtual_loc − ut|` と一致することを確認した（`f01_wrap.out` 末尾）。つまりこの誤りはチャネルの pathloss にそのまま入る。
  - 到達性: 既定値（`num_rings=2`）の公開 API で起きる。
  - 統計: UT は num_rings=2 で 1140 個（4 バッチ × 57 セクタ × 5）、num_rings=1 で 420 個。共通の乱数（同じ UT）で比べた。
- 事象: 再現 / 実害: あり / 証明: L3 / 重要度: **Important**（既定の使い方で、チャネルの距離と pathloss が静かに誤る）。報告の重要度と同じ。

## #2 `utils.py:150` 上りで `pathloss_serving_tx` が UT 順でなく BS 順になる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| receiver-major の argsort で、印の付いたリンクを BS 順に取り出す | 原因 | L1 | 正しい | `utils.py:144-155` |
| 割り当て [[0,1,1,0],[1,0,0,1]] で出力が UT1, UT2, UT0, UT3 の順になり、allclose が False | 例 | L2 | 正しい | `f02_f05_get_pathloss.out`: 「row u corresponds to UT: [1, 2, 0, 3]」「allclose: False」 |
| 上り電力制御が他の UT の pathloss を使う | 影響 | L3 | 正しい | 公開 API `open_loop_uplink_power_control` に渡すと、UT ごとの電力が入れ替わる（例: UT0 は −13.0 dBm、正しくは −17.0 dBm） |
| 修正案: users が列のときは transmitter-major で集める | 修正案 | L2 | 正しい（注意あり） | 対照（tx-major）で allclose が True。ただし正方行列（BS 数 = UT 数）では形から方向を判断できない。反対角の 2×2 は常に下り順を返す（`f02_f05_get_pathloss.out`） |

- 到達性: docstring（`utils.py:78-88`）は「各 user と所属 BS の pathloss」、形は `[..., num_ut, ...]` とし、UT の並びを制約していない。チュートリアル（Power_Control）は UT を BS ごとに連続に並べているので起きない。並べ替えていない上りの割り当てという、正当だが特定の使い方で起きる。
- 文書との食い違い: コードのコメント（`utils.py:144`）とテスト（`test_sys_utils.py:193` の `pathloss_all[..., mask, :]`）は receiver-major 順を期待している。一方、利用者向けの docstring は UT ごとの値と読める。利用者向けの文書を優先した。
- 事象: 再現 / 実害: 条件付き / 証明: L3 / 重要度: **Important**（正当だが特定の使い方で、結果が静かに誤る）。報告の重要度と同じ。

## #3 `effective_sinr.py:423` EESM のアンダーフローで実効 SINR が 30 dB に張り付く（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| exp(−sinr/β) が 0 にアンダーフローし、log(0)=−inf → +inf → clamp で 30 dB | 原因 | L1+L2 | 正しい | `effective_sinr.py:420-430`。`f03_f10_eesm_cpu.out` |
| しきい値は SINR/β ≈ 87〜103 | 数値 | L2 | 部分的に正しい | 実測は CPU・GPU とも SINR/β = 103.97（漸進アンダーフロー）。87 は FTZ のときの値で、この環境では観測していない |
| β=1.6 では約 22 dB から起きる | 数値 | L2 | 正しい | 平坦な SINR のしきい値は 22.21 dB |
| 平坦な 25 dB、MCS 0、table 1 で 30.0 dB を返す。22 dB では 22.0002 | 例 | L2 | 正しい | 出力が一致した（CPU・GPU）。非平坦な [23,35] dB では 30 dB を返し、正しくは 23.45 dB |
| OLLA が膨らんだ SINR をフィードバックとして読む | 影響 | L3 | 正しい（条件付き） | `f03_loop.py`（チュートリアル型の OLLA → PHYAbstraction → feedback、2000 UT × 200 slot、共通乱数）。A（25 dB 一定）: slot 0 の sinr_eff だけが違い（30 対 25 dB）、MCS とスループットは同じ。B（slot ごとに 25/2 dB を i.i.d.）: MCS が 20% の (slot, UT) で違い、平均スループットは 807.1 対 721.3 bit/slot（差 85.8 ± 0.32 SE）、記録上の平均 sinr_eff は 1.26 dB 高い |
| 修正案（logsumexp） | 修正案 | L2 | 正しい | 対照のサブクラスで 22/25/28 dB がそのまま返る。PHYAbstraction に差し込むと sinr_eff が 25.000 dB に戻る |

- 点検: 公開 API の `EESM` と `PHYAbstraction` の出力 `sinr_eff` は利用者に見える値。対照では症状が消え、差し替えが効いたこと（`type(ep).call is not EESM.call` と出力の変化）も確かめた。到達性: table 1 の MCS 0〜16、table 2 の MCS 0〜10 は、30 dB 以下の平坦 SINR でも起きうる。チュートリアル型のループでも、低い MCS で始まる初回スロットで sinr_eff が誤る。
- 事象: 再現 / 実害: 条件付き（sinr_eff 出力は誤る。判断が変わるのは OLLA の offset が大きいときなど）/ 証明: L3 / 重要度: **Important**（正当な入力で、公開 API の出力が静かに誤る）。報告の重要度と同じ。

## #4 `phy_abstraction.py:339` あとから読んだ BLER 表が補間テーブルに反映されない（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| setter と `new_bler_table`（1243 行）は `_bler_table` を更新するが、補間を作り直さない | 原因 | L1 | 正しい | `phy_abstraction.py:339-366, 1242-1244`。補間を作るのは grid の setter（437-492）だけ |
| setter 経由で表を差し替えても get_bler が古い値のまま | 事象 | L2 | 正しい | `f04_06_14_17_phyabs_cpu.out`: bler_table は 1.0 なのに get_bler は 0.0。`_interpolate_bler()` を呼ぶと 1.0 |
| 例: cat 1 / table 3 / MCS 5 を new_bler_table で作ったあとも +inf → 常に NACK | 例 | L2 | 誤り（例として） | この MCS は符号化率 0.097 < 1/5 で、既定のチャネルでは「Unsupported coderate」となり、表自体が作られない（verbose 実行で確認） |
| 同じ機構で、新しく作った MCS が +inf のまま常に NACK | 事象・影響 | L3 | 正しい | 代わりに cat 0 / table 1 / MCS 28（既定表に無く、シミュレーション可能）で確かめた。new_bler_table のあと、表に BLER [1.0, 0.825, 0.025, 0, 0] があるのに get_bler は inf、HARQ=0、TBLER=inf、ILLA は 28 を選べず 26。再補間後は HARQ=1、TBLER=0、ILLA=28 |
| 新しい category・table index は index 範囲外のエラーになる | 事象 | L2 | 正しい | PUSCH table1 だけで構築したあと、setter で PDSCH table2 を足すと get_bler が `ValueError: indices are out of bounds` |

- 到達性・契約: チュートリアル（PHY_Abstraction.ipynb セル 10, 13）は、new_bler_table を既定表への追加・置き換えや「別のデコーダの実験」に使う手段として紹介している。「the new BLER table is overwritten to `phy_abs.bler_table`」とも書いている。正当な使い方と判断した。
- 事象: 再現 / 実害: あり / 証明: L3 / 重要度: **Important**（正当な使い方で、結果が静かに誤る。常に NACK になり、ILLA の選択肢から外れる）。報告の重要度と同じ。報告の具体例は成り立たない。

## #5 `utils.py:134` BS 数 > UT 数で正当な割り当てを拒否する（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `num_ut = max(shape)` と sum の一致を要求する | 原因 | L1 | 正しい | `utils.py:134-142` |
| 2 UT × 3 BS の下り [[1,0,0],[0,0,1]] で ValueError | 例 | L3 | 正しい | `f02_f05_get_pathloss.out`。上りの 3 BS × 2 UT も同じ |
| 修正案（方向を明示し、行または列の和を 1 に） | 修正案 | L2 | 正しい | 対照（行ごとに 1 つ選ぶ）で値が正しい |

- 到達性: docstring は割り当てを制約していないので、正当な入力。チュートリアルは常に UT 数 ≥ BS 数で、この設定は出てこない。
- 回避: `get_pathloss(h)` で `pathloss_all_pairs` を取り、自分で index するのは容易。
- 事象: 再現 / 実害: 条件付き（例外で止まる）/ 証明: L3 / 重要度: **Nit**（例外で止まり、回避が容易）。報告（important）より下げた。
- 関連して見つけた別の問題は #20 に分けた（不正な割り当てを受け付ける）。

## #6 `phy_abstraction.py:514` +inf の実効 SINR が最悪の BLER になる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| clamp より前に int32 へ cast するので、inf や NaN の変換が未定義になる | 原因 | L1 | 正しい | `phy_abstraction.py:514-515` |
| CPU では +inf が INT_MIN になり、index 0 に clamp される | 事象 | L2 | 正しい（CPU のみ） | CPU は inf・NaN → −2147483648。**GPU（cuda:0）では inf → 2147483647 で、正しい端に clamp される** |
| `get_bler(10,1,1,1000,[inf,1e3])` → [1.0, 0.0] | 例 | L2 | 正しい（CPU） | CPU は [1.0, 0.0]、GPU は [0.0, 0.0] |
| バイパス経路・ILLA/OLLA で NACK・最低 MCS | 影響 | L3（CPU） | 正しい（OLLA は L1） | CPU でバイパスすると HARQ=[0,1]、TBLER=[1,0]。ILLA は [3,28]。対照（float のまま clamp）で [28,28]。OLLA は `link_adaptation.py:638-657` で inf を通す（L1） |

- 到達性・契約: EESM は 30 dB で clamp するので、SINR の経路では inf にならない（per-RE の SINR が inf でも 1000 を返すことを確認）。inf になるのは、利用者が sinr_eff を直接渡す場合だけ。docstring は inf を許すとも禁じるとも書いていないので、契約不明。契約内とみなせば Important、契約外なら Nit。
- 事象: 再現（CPU）/ 実害: 条件付き（CPU かつ sinr_eff=inf）/ 証明: L3 / 重要度: **Nit**（契約不明の入力でだけ起きる。契約次第で Important）。報告より下げた。

## #7 `topology.py:823` HexGrid の UT がセクタ内で一様に落ちない（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 角度を一様に引き、r² を r_max(θ)² までの一様で引くので、面積密度 ∝ 1/(r_max²−r_min²) | 原因 | L1 | 正しい | `topology.py:808-827`。一様にするには p(θ) ∝ r_max(θ)²−r_min² が要る |
| 密度は辺の中点方向で最大 4/3 倍 | 数値 | L1 | 正しい | r_min=0 のとき r_max(角)²/r_max(辺中点)² = 1/cos²30° = 4/3（各点での比） |
| 40k 点で 25–35° は 5.09、55–60° は 4.13 | 数値 | L2 | 部分的に正しい（定義不明） | 定義: 扇形に入った割合 ÷ 一様なら期待される面積割合。280,000 点で 25–35° は 1.100（SE 0.007）、55–60° は 0.868（SE 0.008）、比は 1.27。報告の比 1.23 は 40k 点のばらつき（約 3%）の範囲で合う。絶対値の定義は再現できない |
| coupling loss・SIR の統計がずれる | 影響 | L3（SIR は代理指標） | 正しい（小さい） | 対照（θ を r_max² に比例して棄却サンプリング）では、どの扇形も 1.00±0.01。UT と自セルの平均距離は code 0.6049 ± 0.0004、対照 0.6088 ± 0.0004（R=1）。95%点は 0.891 と 0.897。omni の幾何 SIR（PL 指数 3.76、wraparound）の平均は 8.709 対 8.605 dB（差 0.10 ± 0.03 dB）、中央値の差は 0.1 dB |

- 契約: docstring（`topology.py:493-494`）は「dropped uniformly at random within each sector」、コードのコメント（820-822 行）も一様を意図している。既定の経路（`HexGrid.__call__` と `gen_hexgrid_topology`）で起きる。
- 事象: 再現 / 実害: あり（UT の分布が文書と違う。下流の SIR 統計のずれは約 0.1 dB と小さい）/ 証明: L3 / 重要度: **Important**（既定の使い方で、出力の分布が静かに誤る）。報告の重要度と同じ。ただし実害の大きさは小さい。

## #8 `topology.py:155` `euclid2offset` が丸めずに切り捨てる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `.to(torch.int32)` は切り捨てなので、0.99999994 が 0 になる | 原因 | L1+L2 | 正しい | `topology.py:152-156`。負の値は 0 側に切り捨てられるので、負の列でもずれる |
| radius=1, float32 で offset (1,1) → euclid → (1,0) | 例 | L2 | 正しい | `f07_08_12_18_hexgrid.out` |
| 「row ≥ 1 の奇数列すべて」で起きる | 数値 | L2 | 誤り（言い過ぎ） | float32・R=1・[−6,6]² では、失敗するのは奇数列で row が 1 か 2 の 12 マスだけ（36 マス中 12）。`f08_f12_extra.out` |
| radius 0.1 では row 3 で起きる | 例 | L2 | 正しい | R=0.1 の失敗に (±odd, 3), (±odd, 5) が含まれる |
| Hexagon(coord_type='euclid') と HexGrid(center_loc_type='euclid') が壊れる | 影響 | L3 | 正しい | Hexagon は coord_offset=[1,0]、coord_euclid を (1.5, 0.866) にスナップする（正しくは (1.5, 2.598)）。HexGrid の cell_loc[0] も同じ。float64・R=288.675 でも 26/169 マスで失敗する（負の列）。小数 3 桁で手入力した中心座標では 80/162 で別のセルになる |
| 修正案（列を丸め、整数列の偶奇から行を求めて丸める） | 修正案 | L2 | 正しい | 対照で失敗 0/169 |

- 契約: euclid での指定は docstring に書かれている（Hexagon、HexGrid、convert_hex_coord「center coordinates」）。中心から外れた点は契約外だが、中心の座標を浮動小数点で正確に表せない以上、丸めた入力は契約内の使い方と判断した。
- 実害の範囲: グリッド全体が隣のセルにずれ、`cell_loc` が要求した位置と違う値になる（利用者に見える）。UT の統計は平行移動しても変わらないので、絶対位置が意味を持つ使い方（シーンと組み合わせるなど）で効く（推論）。
- 事象: 再現 / 実害: 条件付き / 証明: L3 / 重要度: **Important**（正当だが特定の使い方で、結果が静かに誤る）。報告の重要度と同じ。

## #9 `scheduling.py:120` tuple の batch_size で落ちる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 空でない tuple は tuple のまま残り、`call()` で TypeError | 事象 | L3 | 正しい | `(2,)` → `TypeError: can only concatenate tuple (not "list") to tuple`。torch.Size も同じ |
| `()` は `[()]` になり、`__init__` の torch.ones で TypeError | 事象 | L3 | 正しい | `f09_f11_scheduler_cpu.out` |
| OLLA も (2,3) を [(2,3)] にする | 事象 | L3 | 正しい | `torch.full` で TypeError |

- 契約: 型ヒントは `Optional[Union[List[int], int]]`（tuple を含まない）。docstring は「Batch size or shape」で曖昧なので、契約不明。list を渡せば回避できる。
- 事象: 再現 / 実害: 条件付き（例外）/ 証明: L3 / 重要度: **Nit**（例外で止まり回避が容易。契約不明。契約次第で Important）。報告より下げた。

## #10 `effective_sinr.py:300` 表の長さを超える MCS で EESM が NaN を返す（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| beta tensor を 0 で詰めるので、β=0 から NaN になる | 原因 | L1+L2 | 正しい | `effective_sinr.py:300-306`。`beta_tensor[1, 28] = 0.0` |
| `eesm(sinr, [[28]], mcs_table_index=2)` → nan | 例 | L2 | 正しい | `f03_f10_eesm_cpu.out` |
| get_bler の未定義の cast に流れ込む | 影響 | L2 | 部分的に正しい | check=False の PHYAbstraction は sinr_eff=nan を返すが、table 2 の MCS 28 は BLER 表に無いので TBLER は inf で、NaN は結果に効かない |

- 到達性: 38.214 の table 2 は MCS 0〜27 なので、MCS 28 は契約外。既定（check_mcs_index_validity=True）では MCS デコーダが `ValueError` を出す。ILLA の候補には MCS 28 が入るが、TBLER が inf なので選ばれない（ILLA は 10/20/29 dB で 11/22/26 を返した）。β 表が短い独自表の場合は、契約不明。
- 事象: 再現 / 実害: 条件付き（契約外の入力・検証を切った場合だけ）/ 証明: L2 / 重要度: **Nit**。報告より下げた。

## #11 `scheduling.py:231` レート 0 の UT が PF の資源をすべて取る（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 平均レートが β^t で減り、float32 で約 5,080 slot 後に**ちょうど 0** になる | 事象・数値 | L2 | 誤り（既定の環境） | 漸進アンダーフローでは、0.98·k ulp が k ulp に丸められる（k ≤ 25）ため、3.5032e-44（25 ulp）で止まり 0 にならない。CPU eager、GPU eager、GPU の torch.compile のどれでも 8000 slot まで 0 にならず、UT0 は一度もスケジュールされない（`f09_f11_scheduler_*.out`, `f11_compiled.out`）。float64 も 1.2e-322 で止まる |
| 0/0=NaN になり、argmax が NaN を最大として扱う | 原因 | L2 | 正しい（0 になった場合） | `argmax([nan,5,1]) = 0` |
| 圏外の UT がすべての RE を取る | 影響 | L2 | 条件付きで正しい | `torch.set_flush_denormal(True)`（既定ではない）にすると slot 4323 で 0 になり、以後 UT0 がすべての RE を取る。4323 は FTZ の正規化数の下限（ln(1.18e-38)/ln(0.98) ≈ 4321）と合う。報告の 5,080 はどちらの定義とも合わない |

- 実行できなかったこと: CPU の torch.compile は `InvalidCxxCompiler: cl is not found` で動かなかった（実行環境）。
- 事象: 不再現（既定）。FTZ では再現 / 実害: 条件付き（既定ではない FP モード）/ 証明: L2 / 重要度: **Nit**（既定の環境では実行して実害が見つからなかった）。報告より下げた。

## #12 `topology.py:818` `r_max2` を検査しない（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| r_max2 ≥ r_min2 と r_max2 ≥ 0 を検査しない | 原因 | L1 | 正しい | `topology.py:785-795, 817-826` |
| bs 25 m, UT 1.5–22.5 m, min 35, max 40 で r_max2 ≈ 1048 < r_min2 ≈ 1219、UT が 35 m 未満に落ちる | 例・数値 | L3 | 正しい | 1047.75 と 1218.75。3D 距離が 35 m 未満の UT は 31.1%、40 m 超は 8.9%（`f07_08_12_18_hexgrid.out`） |
| max=20 では r_max2 が負になり、位置が NaN | 例 | L2 | 部分的に正しい | 例の min=35 のままだと、既存の検査（`topology.py:756-759`）が `ValueError: min_bs_ut_dist must not exceed max_bs_ut_dist` を出すので NaN にはならない。min=10, max=20 にすると NaN が 100%（`f08_f12_extra.out`） |

- 到達性: どちらの例も特殊な設定でだけ起きる。max=20 は、低い UT との高さの差 23.5 m より小さく、物理的に満たせない。max=40 は高さごとに見れば満たせるが、高さに依らない 2D 環でサンプルする実装では満たせない、狭い 3D 環。既定（max = セル半径）では起きない（35 m 未満は 0%）。
- 事象: 再現 / 実害: 条件付き / 証明: L3 / 重要度: **Nit**（特殊な設定や、物理的に満たせない設定でだけ起きる）。報告より下げた。

## #13 `phy_abstraction.py:1209` NumPy 整数の CBS で JSON が壊れ、実行も止まる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `to_list` は np.int64 を保ち、CBS の dict キーになる | 原因 | L1+L2 | 正しい | `misc.py:784-788`。要素の型は int64 |
| `open(...,'w')` で切り詰めたあとに json.dump が TypeError | 事象 | L3 | 正しい | `TypeError: keys must be str, int, float, bool or None, not int64` |
| except は ValueError/RuntimeError しか捕まえず、実行が止まる | 原因 | L1+L2 | 正しい | `phy_abstraction.py:1216`。最初の CBS の書き込みで例外が呼び出し元まで伝わる |
| 283 文字を書いたところで止まる | 数値 | L0 | 未証明 | 中身によって変わる。この実行では 1155 文字の書きかけになった |
| 'a' モードでは既存の表が書きかけの JSON に置き換わる | 影響 | L3 | 正しい | 既存のファイル（1112 文字、MCS 10）が不正な JSON になり、`load_table` が JSONDecodeError |
| 修正案（Python 型に直し、一時ファイルを置き換える） | 修正案 | L2 | 正しい（型変換の部分） | 対照で int に直すと MCS 10 と 12 が両方残る |

- 契約: 型ヒントは `cb_sizes: Union[List[int], np.ndarray]`、docstring の例は `np.arange`。docstring の例は filename を渡さないので通る（確認済み）。filename と組み合わせるのは正当な使い方。
- 事象: 再現 / 実害: あり（データ損失）/ 証明: L3 / 重要度: **Important**。報告の重要度と同じ。

## #14 `phy_abstraction.py:575` 負の MCS（fill_mcs_value=-1）を拒否する（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| EESM は負の MCS を clamp するが、get_bler と MCS デコーダは生の値を使う | 原因 | L1 | 正しい | `effective_sinr.py:405-406`、`phy_abstraction.py:629-654` |
| ILLA(fill=-1) → [18,-1]。pa(...) で ValueError('MCS index cannot be negative')、check=False では '`indices` must be non-negative' | 例 | L3 | 正しい（MCS の値は入力しだい） | この実行は [24,-1]。2 つのメッセージは一致した。SINR 経路でも同じ |
| 修正案（clamp） | 修正案 | L2 | 正しい | 対照で正常に動く。既定の fill=0 では起きない |

- 契約: `fill_mcs_value` に値の範囲は書かれていない（契約不明）。OLLA は既定の fill=0 で ILLA を作るので、チュートリアルの経路では起きない。例外で止まり、回避は容易。
- 事象: 再現 / 実害: 条件付き（例外）/ 証明: L3 / 重要度: **Nit**。報告より下げた。

## #15 `phy_abstraction.py:1198` 追記モードで、同じ MCS の既存 CBS 曲線が消える（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 最初に成功した CBS で `{'CBS': {}, 'SNR_db': …}` に置き換える | 原因 | L1 | 正しい | `phy_abstraction.py:1196-1200` |
| メモリ上の merge（stop_at_keys）も CBS を丸ごと置き換える | 原因 | L1+L2 | 正しい | `phy_abstraction.py:1243`、`misc.py:904-913` |
| 同じ SNR grid で CBS を追記すると、既存の CBS が消える | 事象・影響 | L3 | 正しい | 1 回目 {24,100} → 2 回目（'a', {200,300}）でファイルもメモリも {200,300} だけになる。読み直しても {200,300}。対照（別の MCS を追記）では MCS 15 の {24,100} が残る |
| 例 {24,1024} → [2048] | 例 | L2 | 正しい（同じ機構） | 1 点だけの CBS で追記すると、さらにファイルを読み込めなくなる（#19 と組み合わさる）。最初の実行で QhullError を観測した |

- 契約: docstring「If 'a', then the produced results are appended to filename」。同じ MCS をもう一度シミュレーションする場合の意味は書かれていない。ただ、SNR grid が同じで CBS だけ違うのは「追記」と読むのが自然なので、正当な使い方と判断した。
- 事象: 再現 / 実害: あり（ファイル上のデータ損失）/ 証明: L3 / 重要度: **Important**。報告の重要度と同じ。

## #16 `link_adaptation.py:489` reset() の既定値と検査が `__init__` と違う（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| reset の fill の既定値が 0.1（init は 1.0）で、正値の検査がない | 原因 | L1 | 正しい | `link_adaptation.py:424-434, 486-510` |
| init(0) は 0 dB、reset(0) は −10 dB | 例 | L3 | 正しい | 最初の MCS は 5 と 3 |
| reset(0, fill=0) は −inf dB で最低 MCS | 例・影響 | L3 | 部分的に正しい | −inf dB で MCS 3。ただしフィードバックが来れば回復する（MCS 27）ので、「ずっと最低」は言い過ぎ |

- チュートリアルの `reset()`（既定値）は 0 dB で init と同じになり、影響がない。
- 事象: 再現 / 実害: 条件付き / 証明: L3 / 重要度: **Nit**。報告の重要度と同じ。

## #17 `phy_abstraction.py:358` 「No BLER table found」の警告が出ない（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `_bler_table == {}` は常に False | 原因 | L2 | 正しい | `_bler_table == {}` は False（内容は `{'category': {}}`） |
| ファイルごとの警告しか出ず、構築が成功する | 事象 | L3 | 正しい | `f04_06_14_17_phyabs_cpu.out` |
| ILLA は num_mcs=0 で動き、get_bler が out of bounds | 影響 | L2 | 部分的に正しい | get_bler と pa(...) は `indices are out of bounds`。ILLA は `IndexError: argmax(): Expected reduction dim 0 to have non-zero size`（get_bler ではなく argmax で落ちる） |
| 修正案 | 修正案 | L2 | 正しい | 対照のサブクラスで警告が出る |

- 事象: 再現 / 実害: 条件付き（あとでわかりにくい例外が出る）/ 証明: L3 / 重要度: **Nit**。報告の重要度と同じ。

## #18 `topology.py:992` show(show_mirrors=True) の鏡像の位置がずれる（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| offset 座標を直接足して `'offset'` として渡すので、奇数列・axial・euclid の中心でずれる | 原因 | L1 | 正しい | `topology.py:986-998` |
| center (1,0) で最初の鏡像は offset (4,0)、シフトが (4.5,−0.866)、正しくは (4.5, 0.866) | 例 | L3 | 正しい | 返された図から赤の中心点を取り出して比べた（`f07_08_12_18_hexgrid.out`）。(0,0) と (2,0) は 0/42 で一致。(1,0) の offset・axial・euclid 中心は 8/42 の中心が本当の鏡像位置にない |

- 事象: 再現 / 実害: 条件付き（図だけ）/ 証明: L3 / 重要度: **Nit**。報告の重要度と同じ。

---

## 新しく見つけた問題

### #19（new）`phy_abstraction.py:809-826` CBS が 1 点だけの BLER 表を読むと PHYAbstraction の構築が QhullError で落ちる

- 事象（L3）: `new_bler_table(..., cb_sizes=[100], filename=f)`（docstring は「CB size(s)」で、1 点を許す）で作った表を `PHYAbstraction(load_bler_tables_from=f)` で読むと、`scipy.spatial._qhull.QhullError` で構築が落ちる。既定の表と一緒に読んでも同じ（`f16_f19.out`）。
- 原因（L1+L2）: `_interpolate_snr` の griddata は、CBS が 1 点だと点が同一平面に並び、Qhull が失敗する。`except ValueError` だけなので、RuntimeError の派生の QhullError を捕まえない（`isinstance(ex, RuntimeError)` が True、ValueError ではない）。
- 対照: CBS を 2 点にすると読める。
- #15 と組み合わさると、追記で CBS が 1 点になったファイルは読み込めなくなる。
- 実害: 条件付き（例外で止まる。CBS を 2 点以上にすれば回避できる）/ 重要度: **Nit**。

### #20（new）`utils.py:134-136` get_pathloss が不正な割り当て（合計が max(shape) に一致するもの）を受け付ける

- 事象（L2）: 3 UT × 2 BS の下りで [[1,1],[1,0],[0,0]]（UT0 が 2 リンク、UT2 が 0 リンク）を渡しても例外にならず、形 (1,3,2) を返す（`f02_f05_get_pathloss.out`）。receiver-major で取り出すので、行 1 は UT0 の 2 本目のリンク、行 2 は UT1 になる（L1、`utils.py:146-155`）。
- 契約: docstring は「exactly one serving link per user」を要求しているので、入力は契約外。
- 実害: 条件付き（契約外の入力で、結果が静かに誤る）/ 重要度: **Nit**。#5 と同じ検査行が原因だが、症状（誤って受け付ける）が違うので分けた。

---

## 一覧

| id | 由来 | 位置 | 事象 | 実害 | 証明 | 実行環境 | 重要度（証明にもとづく） | 報告の重要度 |
|---|---|---|---|---|---|---|---|---|
| 1 | review | topology.py:1459 | 再現 | あり | L3 | – | Important | important |
| 2 | review | utils.py:150 | 再現 | 条件付き | L3 | – | Important | important |
| 3 | review | effective_sinr.py:423 | 再現 | 条件付き | L3 | – | Important | important |
| 4 | review | phy_abstraction.py:339 | 再現 | あり | L3 | – | Important | important |
| 5 | review | utils.py:134 | 再現 | 条件付き | L3 | – | Nit | important |
| 6 | review | phy_abstraction.py:514 | 再現（CPU） | 条件付き | L3 | – | Nit | important |
| 7 | review | topology.py:823 | 再現 | あり（小） | L3 | – | Important | important |
| 8 | review | topology.py:155 | 再現 | 条件付き | L3 | – | Important | important |
| 9 | review | scheduling.py:120 | 再現 | 条件付き | L3 | – | Nit | important |
| 10 | review | effective_sinr.py:300 | 再現 | 条件付き | L2 | – | Nit | important |
| 11 | review | scheduling.py:231 | 不再現（既定）/ FTZ で再現 | 条件付き | L2 | – | Nit | important |
| 12 | review | topology.py:818 | 再現 | 条件付き | L3 | – | Nit | important |
| 13 | review | phy_abstraction.py:1209 | 再現 | あり | L3 | – | Important | important |
| 14 | review | phy_abstraction.py:575 | 再現 | 条件付き | L3 | – | Nit | important |
| 15 | review | phy_abstraction.py:1198 | 再現 | あり | L3 | – | Important | important |
| 16 | review | link_adaptation.py:489 | 再現 | 条件付き | L3 | – | Nit | nit |
| 17 | review | phy_abstraction.py:358 | 再現 | 条件付き | L3 | – | Nit | nit |
| 18 | review | topology.py:992 | 再現 | 条件付き | L3 | – | Nit | nit |
| 19 | new | phy_abstraction.py:817 | 再現 | 条件付き | L3 | – | Nit | – |
| 20 | new | utils.py:134 | 再現 | 条件付き | L2 | – | Nit | – |

## 試したが失敗した証明・実行できなかったこと

1. #4 を報告の例（cat 1 / table 3 / MCS 5）で再現しようとしたが、符号化率 0.097 < 1/5 のため既定のチャネルが「Unsupported coderate」で飛ばし、表が作られなかった。cat 0 / table 1 / MCS 28 に差し替えた。
2. #4 の対照実験の初回は、CBS が 1 点の表だったため `_interpolate_bler` が「Too few points」で飛ばし、再補間しても inf のままだった（対照が空振りした）。CBS を 3 点にしてやり直し、差し替えが効いたこと（inf → 0.0）を確かめた。この過程で #19 を見つけた。
3. #15 の初回、2 回目の追記を CBS 1 点で行ったところ、読み直しが QhullError で落ちた（#19）。CBS 2 点でやり直した。
4. #11 の CPU 上の torch.compile 経路は、`InvalidCxxCompiler: cl is not found`（MSVC が無い）で実行できなかった（実行環境）。GPU の compile 経路は実行でき、0 にならなかった。
5. `f03_f10_eesm.py` を `config.device="cuda"` で実行すると、`Invalid device: cuda` で失敗した。`cuda:0` でやり直した。
6. #1 のカップリングロス（アンテナ利得込み）そのものは測っていない。チャネルの `basic_pathloss` と、それから作った omni の幾何 SIR で代用した。
7. #7 の報告の絶対値（5.09 と 4.13）は、密度の定義がわからず再現できなかった。比で比べた。
