# 検証報告書: src/sionna/sys レビュー指摘（コミット e1a72816）

## 実行環境と点検の前提

- `git rev-parse HEAD` = `e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14`（確認済み）。追跡ファイルは変更していない（`git status` は `?? slop-exp/` のみ）。
- Python: `D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe`、`PYTHONPATH=<worktree>/src;slop-exp`。torch 2.14.1+cu130、CUDA 利用可。`config.device` の既定は `cuda:0`、`config.precision` の既定は `single`。
- どのスクリプトも、最初に `common.header()` で import 元を出力する。出力された import 元は、すべて `D:\Workspace\tmp\slop-verify-20261217-195034-3eeb\src\sionna\...` だった（各 `*.out` の先頭行）。
- 差し替え（対照実験）は、スクリプト内の monkeypatch か、ソースを文字列置換して `exec` したコピーで行った。差し替えが効いたことは、置換前の文字列が存在することを `assert` で確かめ、出力が変わることで確かめた。
- 乱数: `sionna.phy.config.seed`、`torch.Generator().manual_seed`、`numpy.random.default_rng` で seed を固定した。
- スクリプトと出力: `slop-exp/*.py` と、同名の `*.out`（`f04_f13_f15_f17_tables.full.out` を含む）。生成ファイルは `slop-exp/gen/` にある。

---

## 指摘 1: TR38.901 wraparound の平行移動ベクトルが格子に乗っていない（topology.py:1459、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | num_rings 1・2 で `bs_virtual_loc` のミラー BS の位置が誤る | L3 | 正しい | `f01_wrap.out`: 公開 API `gen_tr38901_multicell_topology`（既定 num_rings=2）で、wrap 距離が厳密なトーラス距離と食い違うリンクが UMi で 43.94%（28552/64980）、UMa で 43.91%。num_rings=1 では 42.8%。選ばれた仮想サイトのうち 41.4% は、周期配置のどのサイト像にも一致しない。最大誤差は 411.6 m（UMi）、1029 m（UMa） |
| 原因 | 19 サイトの表は 90° 回転され、7 サイトの表は回転されていない。サイト格子（0°, 60°, …、`topology.py:1414-1433`）には、どちらも合わない | L2 | 正しい | `topology.py:1459` が `(-y, x)` に回転し、`:1460-1471` は回転しない。格子座標（a1=(1,0)、a2=(1/2,√3/2)·isd）が 7 サイト・19 サイトとも非整数（`f01_wrap.out`） |
| 例 | (1.732, 2.0) は n=2.309 | L2 | 正しい | `[1.7321 2.] -> lattice coords [0.5774 2.3094]` |
| 数値 | 7 サイトで 19 点中 12 点、19 サイトで 37 点中 18 点が未被覆 | L2 | 正しい | 定義: 原点からの hex 距離 ≤ num_rings+1 の格子点のうち、「サイト + 平行移動」で被覆されない数。`uncovered = 12 of 19`、`18 of 37` |
| 影響 | 端の UT の最近像距離が誤り、較正の coupling loss・SIR が誤る | L3（距離）、L2（SIR は代理モデル） | 正しい | チャネルは `bs_virtual_loc` から距離をそのまま計算する（`system_level_scenario.py:1331-1335`、L1）。距離だけの代理 SIR（35.3/39.08 dB/dec、無指向）では、5 パーセンタイルが UMi 2 リングで −4.30 dB（修正版は −1.93 dB）、UMa 2 リングで −4.36 dB（同 −1.44 dB）。56〜58% の UT で \|ΔSIR\|>0.1 dB。実チャネルの coupling loss は計算していない（未証明） |
| 修正案 | 19 サイトは回転をやめ、7 サイトは 90° 回転する。または (3,2)／(2,1) の格子ベクトルを 60° ずつ回転する | L2 | 正しい | 修正版は未被覆 0 で、正準集合と一致し、重複もない（multiplicity 1）。差し替えると食い違いは 0.00% になった（対照実験。UT ドロップが同一であることは `assert` で確認） |

- 事象: 再現 / 実害: あり / 証明にもとづく重要度: **Important**
- 根拠: 既定の経路（num_rings=2）で、文書化された出力 `bs_virtual_loc` が静かに誤り、チャネルの距離にそのまま入る。対照実験で症状が消える。
- 報告との差: なし（important）。

## 指摘 2: 上り（users が TX 次元）で `get_pathloss` の serving pathloss が UT 順にならない（utils.py:150、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | `pathloss_serving_tx[..., u, :]` が UT u のものでない | L2 | 正しい | `f02_f05_pathloss.out`: 結合 [[0,1,1,0],[1,0,0,1]] で、行 → (bs,ut) は [(0,1),(0,2),(1,0),(1,3)]。`allclose`=False |
| 原因 | receiver-major の argsort が BS 順に取り出す | L1/L2 | 正しい | `utils.py:146-155`。対照実験: 転置して呼ぶと（UT が行になる）一致する（True） |
| 例 | 出力順は UT1, UT2, UT0, UT3 | L2 | 正しい | 同上 |
| 影響 | 上り電力制御が他の UT の pathloss を使う | L3 | 正しい | 公開 API `open_loop_uplink_power_control` の出力（UT ごとの dBm）が [−29,−28,−20,−17] になった。正しい対応では [−20,−29,−28,−17] |
| 到達性 | UT が serving BS 順に並んでいないとき | L2 | 正しい | 対照実験: 並んだ結合 [[1,1,0,0],[0,0,1,1]] では一致する。tutorial（Power_Control、End-to-End）は並んだ結合を使うので影響を受けない |
| 修正案 | ユーザーが列のときは転置して gather する | L2 | 正しい | 転置した呼び出しで UT 順になる（対照実験） |

- 契約: docstring は `[..., num_ut, ...]` で「各ユーザーと、その serving BS の pathloss」と書く。順序の明記はないが、num_ut 次元のテンソルを UT 番号で引くのが自然な読み方である（`open_loop_uplink_power_control` の入力も UT ごと）。コードのコメント（`utils.py:144`「receiver-major order」）はこれと食い違う。テストの上り例は並んだ結合なので、どちらの順序とも区別できない。利用者向けの文書を優先した。
- 事象: 再現 / 実害: 条件付き（UT が並んでいない上り結合） / 重要度: **Important**（正当だが特定の使い方で、公開 API の出力が静かに誤る。L3）
- 報告との差: なし。

## 指摘 3: EESM の float32 アンダーフローで、実効 SINR が上限 30 dB に張り付く（effective_sinr.py:423、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 真の値が 30 dB 未満でも 30 dB を返す | L3 | 正しい | `f03_f10_eesm.out`: 公開 `EESM()`（既定）で、一様 25 dB・MCS0・表1 → 30.000 dB（float64 の参照値は 25.000）。CPU・CUDA の両方 |
| 原因 | 全 RE で `exp(-sinr/β)` が 0 → log(0)=−inf → +inf → clamp | L2 | 正しい | `effective_sinr.py:420-430`。対照実験: logsumexp 版の差し替えで 22/25/28 dB → 22.0000/25.0000/28.0000。double 精度では 25.0000 |
| 数値 | SINR/β がおよそ 87〜103 を超えると起きる | L2 | 部分的に正しい | 実測のしきい値は約 104（非正規化数が保たれる。22.2 dB → 1.401e-45、22.3 dB → 0）。87 は FTZ 環境の値で、手元（CPU・CUDA とも）では観測していない |
| 数値 | β=1.6 では約 22 dB から起きる | L2 | 正しい | しきい値 22.21 dB（MCS0、表1） |
| 例 | 25 dB → 30.0、22 dB → 22.0002 | L2 | 正しい | 22.0 → 22.000、25.0 → 30.000 |
| 到達性 | 低 MCS（β 1.6）で起きる | L2 | 部分的に正しい | 既定の BLER 表には MCS0〜2 がない（PUSCH t1 は MCS3 から、PUSCH t2 は 9 から、PDSCH t2 は 2 から）。このため ILLA/OLLA は MCS0 を選ばない。ただし、しきい値が 30 dB 未満の (表, MCS) は表1 の MCS0〜16、表2 の MCS0〜10 にある（例: 表1 MCS3〜9 は 22.3〜22.8 dB）。OLLA の初期値（0 dB）では、最初のスロットで MCS2〜5 が選ばれるので、既定の経路で到達する |
| 影響 | OLLA が膨らんだ SINR をフィードバックとして読む | L3 | 正しい | `f03b_olla_loop.out`、`f03c_olla_mc.out`: slot0 の sinr_eff は 30.00 dB（修正版は 22.5〜24.0 dB）。PDSCH 表2 では OLLA が slot1 に MCS26 を選び（TBLER 0.886）、NACK の後に保守的な MCS に落ちる。4000 UT × 20 スロット（seed 固定、対応のある差）での平均復号ビット: 22.5 dB で −335.8 ± 4.2 bit/UT（−1.71%）、23.0 dB で −0.75%、23.5 dB で −0.35%、24.0 dB で 0。表1 ではどの値でも差 0 |
| 修正案 | logsumexp で計算する | L2 | 正しい | 上の対照実験 |

- 推論: End-to-End tutorial は `hist['sinr_eff']` を記録して平均をプロットし、`olla.sinr_eff_db_last` から PF の達成可能レートを推定する（notebook のセル 14・16・18・33、L1）。このため、表示値と最初のスケジューリングにも影響しうる（未実行）。
- 事象: 再現 / 実害: 条件付き（float32、表1/2 の低〜中 MCS で、使う全 RE の SINR がしきい値以上のとき。表2 ではスループットが最大 −1.7% と、小さいが有意） / 重要度: **Important**
- 報告との差: なし。ただし影響の大きさは小さく、過渡的である。

## 指摘 4: 構築後に読み込んだ BLER 表が補間テンソルに反映されない（phy_abstraction.py:339、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | setter と `new_bler_table` で入れた表を `get_bler`/`call` が使わない | L3 | 正しい | `f04_f13_f15_f17_tables.full.out`: `new_bler_table`（cat0・表2・MCS5、CBS 24/100）の後、`bler_table` にはあるが `get_bler` は inf で、`call` は harq=[0]（NACK）、tbler=inf。setter 経路: +10 dB ずらした表を `bler_table_filenames` に設定しても、`get_bler(MCS15, 10 dB)` は 0.0 のまま（同じファイルを構築時に読むと 1.0） |
| 原因 | setter と merge の後に `_interpolate_bler/_interpolate_snr` を呼ばない | L2 | 正しい | `phy_abstraction.py:339-362`、`:1243`。対照実験: 補間グリッドの setter を再設定すると `get_bler` が 0.0 になり、表が有効になる |
| 例 | 報告の sim_set（cat1, 表3, MCS5）で `get_bler` が +inf のまま | L2 | 誤り（例として） | その組では、シミュレーション自体が「Unsupported coderate (r<1/5)」で失敗し、表が作られない。inf の理由は別。仕組みは cat0/表2/MCS5 で示した |
| 事象（2） | 新しいカテゴリや表番号を足すと、index が範囲外になる | L2 | 未証明（既定のデコーダでは到達しない） | 補間テンソルは (2, 4, 29, …) で、`MCSDecoderNR` が受け付ける全組（cat 0〜1、表 1〜4）を含む。cat2 と表5 はデコーダが拒否する。新しい cat0/表3 を足しても、範囲外ではなく inf になる。独自の `mcs_decoder_fun` でのみ到達しうる |
| 修正案 | setter の最後と merge の後に再補間する | L2 | 部分的に正しい | CBS が 2 つ以上なら有効（対照実験）。CBS が 1 つの表では `_interpolate_snr` が QhullError を出す（`[F4-fixnote]`、新規の問題 19） |

- 事象: 再現 / 実害: 条件付き（構築後に表を追加・差し替えたとき） / 重要度: **Important**（文書化された setter と `new_bler_table` で、BLER と HARQ が静かに誤る。L3）
- 報告との差: 重要度は同じ。ただし、報告の例と「範囲外エラー」の主張は再現しない。

## 指摘 5: BS 数が UT 数より多いと `get_pathloss` が正しい結合を拒否する（utils.py:134、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 下り 2 UT × 3 BS で ValueError | L3 | 正しい | `f02_f05_pathloss.out`: 下り 2×3、上り 3BS×2UT とも「must define exactly one serving link per user」 |
| 原因 | `num_ut = max(shape)` と総和の比較 | L2 | 正しい | `utils.py:134-136`。対照実験: `num_ut = sum` に差し替えると、形 (1,2,1) を返し、マスクの結果と一致する |
| 修正案 | ユーザー次元を明示し、行または列の和が 1 かを確かめる | L0 | 未証明 | 評価していない |

- 到達性: BS（セクタ）数が UT 数より多い構成だけで起きる。既定のトポロジー（セクタあたり UT 1 以上）では起きない。正当な構成だが既定ではない。
- 事象: 再現 / 実害: 条件付き（明示的な例外で止まる） / 重要度: **Nit**（例外で止まり、回避が容易: `pathloss_all[..., assoc.bool(), :]` で同じ値が得られることを確認した）
- 報告との差: important → Nit。

## 指摘 6: 実効 SINR が inf だと最悪の BLER になる（phy_abstraction.py:514、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | `get_bler(..., [inf, 1e3])` が [1.0, 0.0] | L2 | 部分的に正しい（CPU のみ） | `f06_f14_f16_la.out`: CPU では [1.0, 0.0]。既定のデバイス cuda:0 では [0.0, 0.0]（inf → INT_MAX → 最後の index で、正しい）。NaN は両方で index 0 |
| 原因 | clamp より先に int32 へ cast し、inf/NaN の cast が未定義 | L2 | 正しい | `phy_abstraction.py:514`。CPU では inf → −2147483648、CUDA では 2147483647。対照実験: float のまま `nan_to_num` すると CPU でも [0.0, 0.0] |
| 影響 | NACK になり、ILLA/OLLA が最低 MCS を選ぶ | L3（CPU） | 正しい（CPU） | CPU では bypass 経路で tbler=1.0、harq=0、ILLA/OLLA は MCS 3（1e3 なら 28）。CUDA では 28 |
| 到達性 | 雑音のないリンクで sinr_eff=inf | L2 | 部分的に正しい | sinr 経路では EESM が 30 dB に clamp するので、inf は入らない（RE ごとに inf → 30 dB、tbler 0）。到達するのは、利用者が bypass 経路か OLLA のフィードバックに inf を直接渡したときだけ |

- 事象: 再現（CPU）／不再現（既定のデバイス CUDA） / 実害: 条件付き / 重要度: **Nit**（無限大の SINR という特殊な入力で、CPU のときだけ起きる）
- 報告との差: important → Nit。

## 指摘 7: HexGrid の UT ドロップがセクタ内で一様でない（topology.py:823、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 一様でない（docstring は「uniformly」と書く） | L3 | 正しい | `f07_hexgrid_density.out`: 密度÷一様（1.0 が一様）は、辺の中点の楔 25–35° で 1.1038 ± 0.0085、角の 55–60° で 0.8743 ± 0.0095、0–5° で 0.8536 ± 0.0094（N=200004、Poisson 標準誤差）。既定の経路 `gen_hexgrid_topology('umi')` でも 1.113 と 0.855〜0.868 |
| 原因 | 角度を一様に引き、r² を r_max(θ) まで一様に引くので、面積密度 ∝ 1/(r_max²−r_min²) | L1/L2 | 正しい | `topology.py:810-827`。実測の比は 1.263 |
| 数値 | 最大 4/3 | L1 | 正しい | 点ごとの比 1/cos²30° = 1.3333（r_min=0）。楔で平均すると 1.263 |
| 数値 | 25–35° で 5.09、55–60° で 4.13 | L0 | 未証明（定義が不明） | 比 1.232 は、自分の 1.263 ± 0.017 と、40k ドロップの誤差の範囲で整合する。絶対値は定義が分からず再計算できない |
| 影響 | coupling loss と SIR の統計が偏る | L2（代理） | 正しい（小さい） | `f07b_sir_proxy.out`: 中心セルのセクタ1、N=150003、扇形アンテナ（12(φ/65)²、上限 30 dB）と距離 pathloss による代理 SIR。HexGrid と厳密一様を比べると、5 パーセンタイル −4.594 対 −4.887 dB（bootstrap 標準誤差 0.03）、95 パーセンタイル 17.997 対 18.357 dB、KS p=4.9e-10。距離の平均は −0.35%（3σ）。実チャネルでは計算していない |

- 事象: 再現 / 実害: あり（大きさは小さい。代理 SIR の裾で約 0.3 dB） / 重要度: **Important**（既定の経路で、文書が一様と書く出力 `ut_loc` の分布が静かに偏る）
- 報告との差: なし。

## 指摘 8: `euclid2offset` が丸めずに切り捨てる（topology.py:155、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | float32、radius=1 で、(1,1) を往復すると (1,0) になる | L3 | 正しい | `f08_f12_f18_hex.out`: `Hexagon(euclid of (1,1)).coord_offset = [1, 0]`。`HexGrid(center_loc_type='euclid')` の cell_loc はグリッド全体が 1.732 ずれる |
| 原因 | `.to(int32)` で切り捨てる | L2 | 正しい | `topology.py:155-156`。対照実験: 丸める版では [1,1] |
| 例 | 奇数列で row≥1 なら常に起きる | L2 | 誤り（過度の一般化） | `f08b_list.out`: radius 1 では row 1・2 だけ（奇数列で row≥1 の 36 件中 12 件）。radius 0.1 では row 3・5（「radius 0.1 で row 3」は正しい） |
| 追加 | double でも起きる | L2 | — | double、radius 10 で 6/169、radius 115.47（UMi の R）で 52/169（負の列の切り捨てを含む） |
| 到達性 | Hexagon(coord_type='euclid') と HexGrid(center_loc_type='euclid') | L1/L2 | 正しい | 呼び出し箇所は `topology.py:354` だけ。既定の `gen_hexgrid_topology`（offset (0,0)）では使われない |

- 事象: 再現 / 実害: 条件付き（文書化された 'euclid' の中心指定で、グリッドが 1 セル分ずれる） / 重要度: **Important**（正当だが特定の使い方で、結果が静かに誤る。L3）
- 報告との差: なし。ただし、例の一般化は誤り。

## 指摘 9: `batch_size` に tuple や torch.Size を渡すと失敗する（scheduling.py:120、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | (2,) と torch.Size で TypeError、() でも TypeError | L3 | 正しい | `f09_f11_sched.out`: 例外の文言も報告と一致 |
| 事象 | OLLA は (2,3) を [(2,3)] に包む | L2 | 正しい | OLLA batch_size=(2,3) で TypeError（`full(): argument 'size'`） |
| 契約 | docstring は「Batch size or shape」と書く | L1 | — | 型ヒントは PF が `Optional[Union[List[int], int]]`、OLLA が `Optional[Union[int, list]]`。tuple は型ヒントの外で、docstring の「shape」の意味ははっきりしない |

- 事象: 再現 / 実害: 条件付き（例外） / 重要度: **Nit**（型ヒントの外の入力で例外が出る。list で渡せば回避できる）
- 報告との差: important → Nit。

## 指摘 10: EESM が表の長さを超える MCS に NaN を返す（effective_sinr.py:300、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | `eesm(sinr,[[28]],mcs_table_index=2)` が nan | L2 | 正しい | `f03_f10_eesm.out`: nan。beta[t2,28]=0.0 |
| 原因 | 0 で埋めた β を使い、MCS の範囲を確かめない | L1/L2 | 正しい | `effective_sinr.py:300-303`、`:412` |
| 到達性 | 表2 の MCS28 | L2 | 契約外 | `MCSDecoderNR` は表2 MCS28 を「Invalid MCS index」で拒否し、`PHYAbstraction` も既定で ValueError を出す |
| 影響 | NaN が `get_bler` の未定義の cast に入る | L2 | 正しい（既定の流れでは無害） | ILLA は MCS 0〜28 を表2 で試すが、BLER 行（表2 MCS28）はすべて inf なので選ばれない。β の埋め値を有限値にした対照実験と、出力が同一だった（`f10b_illa.out`） |
| 影響 | 長さの異なる独自 β 表では、有効な MCS で NaN | L2 | 正しい | 表1 を 20 要素にした独自表で、MCS22 → sinr_eff nan、tbler 1.0、harq 0（静かに NACK） |

- 事象: 再現 / 実害: 条件付き（契約外の MCS、または完全さが文書化されていない独自 β 表のとき） / 重要度: **Nit**。独自表の完全さは契約不明で、契約次第で Important。
- 報告との差: important → Nit。

## 指摘 11: PF スケジューラの過去平均レートが 0 になり、NaN の指標が全 RE を取る（scheduling.py:231、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 数値 | β=0.98・float32 で約 5,000（5,080）スロット後にちょうど 0 になる | L2 | 誤り | `f09_f11_sched.out`: 6000 スロット後も 3.503e-44（=25×2⁻¹⁴⁹）で止まり、0 にならない。NaN もない（CPU・CUDA、single・double とも）。非正規化数では、`round(0.98k)=k` となる k≤24〜25 が不動点になる |
| 原因 | 0/0=NaN で、`argmax` が NaN を最大として扱う | L2 | 正しい | 対照実験: 過去レートを [0,1,1] に固定すると、UT0 が 8/8 RE を取る |
| 事象 | 圏外の UT が全 RE を独占する | L3 | 再現（条件付き） | `f11b_sched_beta.out`: 契約の範囲内（β∈(0,1)）の β≤0.5 で再現した。β=0.5 では slot 149（CUDA も同じ）、β=0.3 では 86、double・β=0.5 では 1074 で NaN になる。以後、最後の 100 スロットで UT0 が全 800 RE を取り、他の UT のレートは 0。β=0.6 では起きない。β=0.98 では `torch.set_flush_denormal(True)`（既定ではない）のときだけ slot 4323 で起きる |
| 修正案 | eps で clamp するか、NaN を除いて argmax する | L2 | 正しい | NaN に安全な argmax へ差し替えると、独占は起きない（400/400 RE） |

- 事象: 再現（β≤0.5、または FTZ）／不再現（既定の β=0.98） / 実害: 条件付き / 重要度: **Important**（正当だが特定の使い方、β≤0.5 で達成レートがちょうど 0 の UT がいるとき、出力 `is_scheduled` が静かに誤る。L3）
- 報告との差: 重要度は同じ。ただし、報告の再現条件（β=0.98、約 5,080 スロット）と数値は誤り。

## 指摘 12: HexGrid が r_max2 を確かめず、NaN や最小距離違反の UT を出す（topology.py:818、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | min=35・max=40・BS 25 m・UT 1.5〜22.5 m で、35 m 未満の UT が出る | L3 | 正しい | `f08_f12_f18_hex.out`: 3D 距離 [32.49, 42.05]。30.9% が min 未満、9.3% が max 超え。エラーは出ない |
| 数値 | r_max2≈1048、r_min2≈1219 | L1 | 正しい | 1047.75、1218.75 |
| 事象 | max=20 で r_max2 が負になり、UT 位置が NaN | L2 | 部分的に正しい | 報告の条件（min=35）では、min>max の検査で ValueError になり、NaN にはならない。min=10・max=20 では x/y が 100% NaN、wraparound_dist も 100% NaN（`f12b_nan.out`） |
| 原因 | `r_max2 >= r_min2` の検査がない | L1/L2 | 正しい | `topology.py:785-795`。対照実験: min=35・max=60 では違反 0% |
| 到達性 | — | L2 | — | (35,40) は、UT 高さごとには満たせる（`feasible ... True`）が、サンプラが高さと独立に r を引くため満たせない。(10,20) は低い UT では物理的に満たせない。既定の `gen_hexgrid_topology`（umi/uma/rma）では起きない（NaN なし。既定の max=R では dz_max²−dz_min² > R²/4 が必要になる） |

- 事象: 再現 / 実害: 条件付き / 重要度: **Important**（(35,40) のように、契約の範囲内で満たせる設定で、最小距離と最大距離の違反が静かに起きる。L3）。NaN になる (10,20) の型は、物理的に満たせない設定なので単独なら Nit。
- 報告との差: なし（important）。ただし、2 つ目の例は報告の条件のままでは ValueError になる。

## 指摘 13: `cb_sizes` が NumPy 整数だと、JSON の書き込みでファイルが壊れ、実行が止まる（phy_abstraction.py:1209、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | TypeError が出て、ファイルが途中まで書かれた状態で残る | L3 | 正しい | `f04_f13_f15_f17_tables.full.out`: `TypeError keys must be str, int, float, bool or None, not int64`。ファイルは 1259 → 1299 byte の不正な JSON になり、MCS14 の既存結果を含めて読めなくなった（`PHYAbstraction(load_bler_tables_from=...)` が JSONDecodeError） |
| 原因 | `to_list` は np.int64 のまま残す。`open(...,'w')` で切り詰めてから dump する | L2 | 正しい | `phy_abstraction.py:1095`、`:1209-1210` |
| 到達性 | docstring の例（np.arange）のとおり | L2 | 部分的に正しい | docstring の例は filename を渡さないので、エラーにならない（対照実験で OK）。filename を渡すと起きる。型ヒント `Union[List[int], np.ndarray]` は ndarray を許す |
| 影響 | except は ValueError と RuntimeError だけなので、実行全体が止まる | L1/L2 | 正しい | `phy_abstraction.py:1216`。最初の CBS で例外が伝わる |
| 数値 | 283 文字を書いた後 | L0 | 未証明 | 内容によって変わる。手元の例では 1299 byte |
| 修正案 | 組み込み型にしてから使い、一時ファイル経由で置き換える | L2 | 部分的に正しい | Python int にすると正常に書けた（対照実験）。一時ファイルによる置き換えは評価していない |

- 事象: 再現 / 実害: あり（追記モードで既存データが失われる） / 重要度: **Important**
- 報告との差: なし。

## 指摘 14: 非スケジュール UT の負の MCS を PHYAbstraction が拒否する（phy_abstraction.py:575、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | ILLA(fill_mcs_value=-1) の出力 [*, −1] を pa に渡すと ValueError | L3 | 正しい | `f06_f14_f16_la.out`: [27, −1] → 「MCS index cannot be negative」。check=False でも「`indices` must be non-negative」。sinr 経路でも同じ |
| 事象 | OuterLoopLinkAdaptation でも fill_mcs_value=-1 で壊れる | L1 | 誤り | OLLA のコンストラクタには `fill_mcs_value` 引数がない。内部の ILLA は既定の 0（出力 0） |
| 原因 | EESM は MCS を clamp するが、デコーダと `get_bler` は生の値を使う | L1/L2 | 正しい | `effective_sinr.py:405-406`、`phy_abstraction.py:629-634` |

- 事象: 再現 / 実害: 条件付き（既定ではない fill=-1 で、明示的な例外） / 重要度: **Nit**（例外で止まり、回避が容易: 既定の fill=0 を使うか `clamp_min(0)` する。どちらでも harq [1,−1] になることを確認した）
- 報告との差: important → Nit。

## 指摘 15: 追記モードで既存 MCS を再シミュレーションすると、保存済みの CBS 曲線を捨てる（phy_abstraction.py:1198、報告: important）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | ファイルの MCS15 に CBS 2048 だけが残る | L3 | 正しい | `f04_f13_f15_f17_tables.full.out`: 1 回目 ['24','1024'] → 追記の 2 回目（同じ SNR、[2048]）の後は ['2048'] |
| 事象 | メモリ上の merge でも消える | L2 | 正しい | `pa8.bler_table` の MCS15 は [2048] だけ |
| 原因 | `n_sims_mcs == 1` のとき項目ごと置き換え、`stop_at_keys` で CBS を置き換える | L1/L2 | 正しい | `phy_abstraction.py:1196-1199`、`misc.py:898`。対照実験: 別の MCS（16）を追記した場合は、MCS15 は保たれる |
| 修正案 | SNR グリッドが同じなら CBS を併合し、違えば警告する | L0 | 未証明 | 評価していない |

- 事象: 再現 / 実害: 条件付き（追記モードで同じ MCS を再シミュレーションしたとき） / 重要度: **Important**（文書の「results are appended」に反して、データが静かに失われる。L3）
- 報告との差: なし。

## 指摘 16: `OLLA.reset()` の fill 既定値（0.1）と検証が `__init__`（1.0）と違う（link_adaptation.py:489、報告: nit）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | init(sinr_eff_init=0) は 0 dB、reset(0) は −10 dB | L3 | 正しい | `f06_f14_f16_la.out`。最初の MCS は init で 5、reset 後は 3 |
| 事象 | reset(0, fill=0) で −inf dB になり、最低 MCS のまま | L3 | 正しい | −inf になり、MCS は [3,3]。`__init__(fill=0)` は ValueError |

- 事象: 再現 / 実害: 条件付き / 重要度: **Nit** / 報告との差: なし。

## 指摘 17: 「No BLER table found」の警告が出ない（phy_abstraction.py:358、報告: nit）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | ファイルごとの警告だけで、構築は成功する | L3 | 正しい | `[F17] warnings`: ファイルごとの 1 件だけ。`bler_table == {}` は False で、補間の形は (0,0,0,85,351) |
| 影響 | ILLA と `get_bler` が分かりにくいエラーになる | L2 | 部分的に正しい | ILLA は `IndexError argmax()...`（報告の「get_bler が indices out of bounds」とは違う文言）。`get_bler` を直接呼ぶと「`indices` are out of bounds」 |

- 事象: 再現 / 実害: 条件付き（例外） / 重要度: **Nit** / 報告との差: なし。

## 指摘 18: `HexGrid.show(show_mirrors=True)` が、奇数列の offset や axial の中心でミラーを誤った位置に描く（topology.py:992、報告: nit）

| 属性 | 主張 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 事象 | 中心 (1,0) で最初のミラーが (4,0) になり、ずれは (4.5,−0.866)。期待値は (4.5,0.866) | L3 | 正しい | `f08_f12_f18_hex.out`: 描かれた赤い中心（42 点）は `mirror_cell_loc` と一致せず、2 点が基本セルと重なる。中心 (2,0)（偶数列）と (0,0) では一致する。axial (1,1) でも一致しない |
| 事象 | euclid の中心で誤る | L1 | 未検証（実行していない） | `topology.py:987-994` で、euclid の float 座標に offset の変位を足して 'offset' として渡す |

- 事象: 再現 / 実害: 条件付き（図だけ。`mirror_cell_loc` と wraparound の数値は正しい） / 重要度: **Nit**（可視化だけで、シミュレーションの数値には影響しない）
- 報告との差: なし。

---

## 新しい問題 19: CBS が 1 つの BLER 表を読むと PHYAbstraction の構築が QhullError で止まる（phy_abstraction.py:817）

- 確かめている途中で気づいた（指摘 4 の修正案を試したとき）。
- 事象（L3）: `new_bler_table(..., cb_sizes=[24], filename=f)` で書いたファイル（docstring は「code block (CB) size(s)」と書き、1 つでもよい）を、`PHYAbstraction(load_bler_tables_from=[f])` で読むと、`scipy.spatial._qhull.QhullError`（RuntimeError の派生）で構築が止まる。`_interpolate_snr` の `except ValueError`（`phy_abstraction.py:817`）では捕まらない。`n19_single_cbs.out`
- 対照実験: CBS が 2 つ（[24,100]）なら構築に成功し、`get_bler` は 0.075。同梱の表に CBS が 1 つの項目はない（0 件）ので、既定の経路では起きない。
- 実害: 条件付き（例外） / 重要度: **Nit**（例外で止まり、CBS を 2 つ以上にすれば回避できる）。将来: 指摘 4 の修正案（merge の後に再補間する）を入れると、`new_bler_table` を CBS 1 つで呼んだ時点で同じ例外になる。

---

## 一覧

| id | 場所 | 事象 | 実害 | 証明 | 重要度（検証） | 報告 |
|---|---|---|---|---|---|---|
| 1 | topology.py:1459 | 再現 | あり | L3 | Important | important |
| 2 | utils.py:150 | 再現 | 条件付き | L3 | Important | important |
| 3 | effective_sinr.py:423 | 再現 | 条件付き | L3 | Important | important |
| 4 | phy_abstraction.py:339 | 再現 | 条件付き | L3 | Important | important |
| 5 | utils.py:134 | 再現 | 条件付き | L3 | Nit | important |
| 6 | phy_abstraction.py:514 | 再現（CPU のみ） | 条件付き | L3 | Nit | important |
| 7 | topology.py:823 | 再現 | あり | L3 | Important | important |
| 8 | topology.py:155 | 再現 | 条件付き | L3 | Important | important |
| 9 | scheduling.py:120 | 再現 | 条件付き | L3 | Nit | important |
| 10 | effective_sinr.py:300 | 再現 | 条件付き | L2 | Nit | important |
| 11 | scheduling.py:231 | 再現（β≤0.5／FTZ。既定の β では不再現） | 条件付き | L3 | Important | important |
| 12 | topology.py:818 | 再現 | 条件付き | L3 | Important | important |
| 13 | phy_abstraction.py:1209 | 再現 | あり | L3 | Important | important |
| 14 | phy_abstraction.py:575 | 再現 | 条件付き | L3 | Nit | important |
| 15 | phy_abstraction.py:1198 | 再現 | 条件付き | L3 | Important | important |
| 16 | link_adaptation.py:489 | 再現 | 条件付き | L3 | Nit | nit |
| 17 | phy_abstraction.py:358 | 再現 | 条件付き | L3 | Nit | nit |
| 18 | topology.py:992 | 再現 | 条件付き | L3 | Nit | nit |
| 19（新） | phy_abstraction.py:817 | 再現 | 条件付き | L3 | Nit | — |

実行環境の理由で L3 にできなかった指摘はない（GPU と CPU の両方で実行した）。

## 試したが失敗した証明

- 指摘 4: 報告の例（cat1・表3・MCS5）で表を作ろうとしたが、シミュレーションが「Unsupported coderate (r<1/5)」で失敗した。代わりに cat0・表2・MCS5 を使った。新しいカテゴリや表番号で index が範囲外になる例は、既定の `MCSDecoderNR` では作れなかった。
- 指摘 4: 対照実験の最初の試みは、CBS 1 つの表で再補間が QhullError になって失敗した。これを新しい問題 19 とし、対照実験は CBS 2 つでやり直した。setter 経路の最初の版（BLER をすべて 1.0 にした表）も、構築時の補間が QhullError になったため、曲線を +10 dB ずらす表に変えた。
- 指摘 11: 既定の β=0.98 で、6000（single）または 40000（double）スロット、CPU と CUDA で回したが、平均は非正規化数の不動点で止まり、NaN は出なかった（報告のシナリオは不再現）。
- 指摘 3: 表1（cat0/1）で、MCS・HARQ・復号ビットの差は 22.5〜27.5 dB の範囲で見つからなかった。差が出たのは表2（22.5〜23.5 dB）だけ。
- 指摘 6: 既定のデバイス（cuda:0）では、inf は正しく最後の index になり、再現しなかった。
- 指摘 12: 報告の 2 つ目の設定（min=35、max=20）は、min>max の検査で ValueError になり、NaN にならなかった。
- 指摘 7: 報告の密度の絶対値（5.09/4.13）は定義が分からず、再計算できなかった。また、`f07_hexgrid_density.py` の最初の実行では、自分の楔面積の式に誤りがあった（セクタ面積が半分になっていた）。式を直して再実行し、セクタ面積の検算（0.866025 = 六角形の 1/3）が一致することを確かめた。`.out` は修正後のもの。
- 指摘 1・7: 実際のチャネルモデルによる coupling loss は計算していない。距離にもとづく代理 SIR で影響を測った。
- 指摘 13: 「283 文字」は、書き込む内容で変わるため再現していない。
