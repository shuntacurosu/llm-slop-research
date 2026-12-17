# C1: 指摘 2, 11（get_pathloss）、5（batch_size）、8（OLLA reset）

共通の点検:
- HEAD は e0e5030c9bff2d0a1f6ea73adb020b2336621338。このコミットは e1a72816 と比べて src/ に差分がない（`git diff e1a72816 e0e5030c -- src/sionna/sys/...` は空）。どの指摘も既存コードについての指摘。
- 実行はすべて CPU（`CUDA_VISIBLE_DEVICES=`）。各スクリプトの最初の行で、import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\...` であることを出力している。
- スクリプトと出力: `slop-exp/C1/c1_pathloss.py(.out)`、`c1_batchsize.py(.out)`、`c1_olla_reset.py(.out)`、`c1_olla_lowest.py(.out)`。tutorial のノートブックからコードセルを抜き出したものは `slop-exp/C1/tutorial_src/*.py` にある（下で引く行番号はこの抜き出しのもの）。

---

## 指摘 2: uplink で `get_pathloss` の `pathloss_serving_tx` が UT 順でなく BS 順になる（src/sionna/sys/utils.py:146）

### 契約
- 引数 `rx_tx_association`: 「(i,j) 要素は、受信機 i が送信機 j に接続していれば 1、そうでなければ 0。各ユーザーにちょうど 1 本の serving link を定めること」（utils.py:78-80）。並び（連続かどうか）についての制約はない。方向を表す引数はない（utils.py:68-72）。
- 出力 `pathloss_serving_tx`: `[..., num_ut, num_ofdm_symbols]`、「各ユーザーと、そのユーザーが接続している基地局の間の pathloss」（utils.py:86-88）。
- 後段の公開関数 `open_loop_uplink_power_control` は `pathloss: [..., num_ut]`「各ユーザーの serving BS に対する pathloss」を受け取る（power_control.py:57-58）。
- 食い違い: コード中のコメント（utils.py:144-145「Boolean indexing と同じ receiver-major の順」）とテスト `test_get_pathloss_rectangular_association`（test/unit/sys/test_sys_utils.py:194-198、期待値は `pathloss_all[..., mask, :]`）は rx-major の順を前提にしている。利用者向けの文書は `num_ut` 軸、つまりユーザーごとの並びを示している。基準に従い、利用者向けの文書（UT 順）を優先する。なお、テストの uplink の例 `[[1,1,0,0],[0,0,1,1]]` は連続な割り当てなので、2 つの順序が一致し、テストでは区別がつかない。

### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 2-1 | uplink では、出力が BS 順（rx-major）で UT 順にならない | 事象 | L3 | 正しい | c1_pathloss.out case A: 出力 `[80, 70]` dB、UT 順の期待値 `[70, 80]` dB。case B（2 BS×4 UT）: 出力 `[81,83,72,74]`、期待値 `[72,81,74,83]` |
| 2-2 | 印の付いたリンクを、平坦化した `[num_rx,num_tx]` の添字の順に取り出している。rx=BS のとき BS-major になる | 原因 | L1 | 正しい | utils.py:146-155。True の位置の平坦な添字を argsort で昇順に並べ、先頭の num_ut 個を取る |
| 2-3 | 例 [[0,1],[1,0]]: 平坦な添字は 1 (BS0,UT1) と 2 (BS1,UT0)。output[0] が UT1 の、output[1] が UT0 の pathloss になる | 例・数値 | L2 | 正しい | case A: UT0→BS1 = 70 dB、UT1→BS0 = 80 dB に対して、出力は `[80, 70]` |
| 2-4 | 上りの開ループ電力制御で、各 UT が他の UT の pathloss を使ってしまう | 影響 | L3 | 正しい | case B: 公開 API `get_pathloss` → `open_loop_uplink_power_control`（alpha=1, P0=-90 dBm, 1 PRB）。各 UT の serving BS での 1 PRB あたりの受信電力は `[-81, -88, -92, -99]` dBm。文書（power_control.py:49-51）が約束する P0=-90 dBm から ±9 dB ずれる。対照（下記）ではすべて -90 dBm |
| 2-5 | 到達性 | 到達性 | L2 | 条件付き | 連続な割り当て（tutorial の作り方、Power_Control.py:117-121、End-to-End_Example.py:141-147）では UT 順と一致する（case C: 差は浮動小数の誤差 4e-6 dB だけ）。downlink（rx=UT）では UT 順になる（case E: 差 0）。連続でない uplink の割り当ては契約の範囲内で起きる。最も強い BS に接続する割り当て（3 BS×12 UT、seed 0、200 ドロップ）では、2341/2400 件（97.5%）の要素が自分以外の UT の pathloss になり、200 ドロップすべてで起きた |
| 2-6 | 修正案: users が tx 軸にあるときは tx の添字で並べる、または BS 軸の argmax で集める | 修正案 | L2 | 部分的に正しい | 方向が分かっていれば直る（対照パッチで確認）。ただし関数には方向の引数がない。正方の置換行列（例 [[0,1],[1,0]]）では、各行・各列の和がどちらも 1 になり、uplink か downlink かを関数の中で決められない。方向の引数を足すなど、API の変更が必要 |
| 2-7 | 重要度 important | 重要度 | — | 正しい | 下記 |

### 対照実験
`get_pathloss_fixed`（方向 `users_on='tx'` を明示し、`pl_all[..., argmax_b assoc[:,u], u, :]` で UT 順に集める）を `sionna.sys.utils.get_pathloss` と `sionna.sys.get_pathloss` に差し替えた。`PATCH_MARKER` で差し替えが効いたことを確かめた（`patch active = True`）。同じ case B で、使われる pathloss は `[72,81,74,83]`（UT 順）になり、受信電力はすべて -90 dBm になった。症状は消えた。

### 指摘全体
- 事象: 再現（L3）
- 実害: 条件付き（uplink の割り当てが連続でないとき。連続な割り当てを使う tutorial と downlink では起きない）
- 証明にもとづく重要度: **Important**。契約の範囲内の入力（各 UT に 1 本の serving link がある、連続でない uplink の割り当て）で、公開 API の出力（`pathloss_serving_tx` と、それを使う `open_loop_uplink_power_control` の送信電力）が例外なしに誤る。「正当だが特定の使い方で、結果が静かに誤る」に当たる。
- 報告された重要度（important）との差: なし。ただし修正案は、方向の情報なしには正方の場合を直せない。また、コメント・テスト（rx-major）と利用者向けの文書（num_ut 軸）の食い違いも併せて直す必要がある。

---

## 指摘 11: `get_pathloss` の検証（`num_ut = max(shape)` と総和の比較）が正しい入力を拒み、誤った入力を通す（src/sionna/sys/utils.py:134）

### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 11-1 | 検証は `num_ut = max(shape)` と、全要素の和との比較だけ | 原因 | L1 | 正しい | utils.py:134-142 |
| 11-2 | BS が UT より多い、正しい割り当てを拒む | 事象 | L3 | 正しい | c1_pathloss.out #11-a / a' / a'': downlink 2 UT×3 BS `[[1,0,0],[0,1,0]]`、uplink 3 BS×2 UT `[[1,0],[0,1],[0,0]]`、downlink 1 UT×4 BS `[[0,1,0,0]]` のどれも、公開 API で `ValueError: rx_tx_association must define exactly one serving link per user` になる |
| 11-3 | 例: downlink 3 BS×2 UT `[[1,0,0],[0,1,0]]` で、max(shape)=3、sum=2 のため ValueError | 例・数値 | L2 | 正しい | #11-a |
| 11-4 | ある UT が 2 本、別の UT が 0 本のリンクを持つ誤った割り当てを通す | 事象 | L2 | 部分的に正しい | どちらの向きで読んでも誤りな非正方の例 `[[1,1],[0,0],[1,0]]`（3×2）は通り、出力 `[80,90,70]` を返す（#11-b'）。報告の例 `[[1,1],[0,0]]` も通る（#11-b）。ただしこの行列は、uplink（rx=BS）として読めば「BS0 が UT0 と UT1 を受け持つ」正しい割り当てになる。方向の引数がないので、関数はこれを誤りと判定できない |
| 11-5 | 例: `[[1,1],[0,0]]` で UT1 の出力が UT0 の 2 本目のリンクになる | 例 | L2 | 部分的に正しい | downlink として読んだときだけ成り立つ（出力 `[80, 90]` = UT0→BS0、UT0→BS1）。uplink として読めば正しい出力 |
| 11-6 | 修正案: 方向から user 軸を決める、または各 user の行（列）の和がちょうど 1 であることを確かめる | 修正案 | L2 | 部分的に正しい | 「すべての行の和が 1、またはすべての列の和が 1」に置き換えた対照パッチでは、11-2 の正しい入力が通り、#11-b' は拒まれた。ただし「方向から決める」には API の変更が要る。どちらの向きでも正しく読める行列（#11-b''、#11-b）は、パッチ後も区別できない |
| 11-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

### 到達性・契約
- 正しい入力を拒むのは、BS の数が UT の数より多いときだけ（num_bs == num_ut なら max(shape) が num_ut と一致する）。tutorial は 1 セクターに num_ut_per_sector 人の UT を置き、num_ut = num_bs × num_ut_per_sector ≥ num_bs になる（End-to-End_Example.py:122-150、Power_Control.py:103-121）。標準の経路ではこの条件は起きない。docstring の範囲内ではある（1 UT と多数の干渉 BS、など）。
- 誤った入力を通すのは、契約外の入力（「各ユーザーにちょうど 1 本」に反する）のときだけ。
- 回避は容易: `rx_tx_association=None` で `pathloss_all_pairs` を取り、利用者が添字で取り出せばよい。

### 指摘全体
- 事象: 再現（拒否は L3、通過は L2）
- 実害: 条件付き（BS が UT より多い正しい入力で例外停止。誤った入力では静かに誤った値を返すが、それは契約外の入力）
- 証明にもとづく重要度: **Nit**。正しい入力での失敗は例外で止まり、回避が容易。標準の経路（num_ut ≥ num_bs）では起きない。誤った入力を通すのは契約外の入力のときだけ。
- 報告された重要度（important）との差: important → Nit に下げる。

---

## 指摘 5: `PFSchedulerSUMIMO` と `OuterLoopLinkAdaptation` が tuple / `torch.Size` の batch_size で落ちる（src/sionna/sys/scheduling.py:120、link_adaptation.py:436-439）

### 契約
- `PFSchedulerSUMIMO`: 型ヒントは `batch_size: Optional[Union[List[int], int]]`（scheduling.py:109）。docstring は「Batch size or shape ... If None, the batch size is set to []」（scheduling.py:52-54）。
- `OuterLoopLinkAdaptation`: 型ヒントは `batch_size: Optional[Union[int, list]]`（link_adaptation.py:423）。docstring は「Batch size or shape」（link_adaptation.py:352-354）。
- tutorial は list を渡す（End-to-End_Example.py:410,418 `[self.batch_size, self.num_bs]`、SYS_Meets_RT.py:175,182 `[num_bs]`）。テストと docstring の例は int を渡す（test_scheduler.py:28,137,170,192、test_la.py:63,95）。tuple / torch.Size を渡す例はどこにもない。
- 判断: tuple / torch.Size は型ヒントの外にある。ただし docstring の「shape」という言葉は torch.Size を含むとも読める。したがって**契約不明**とする。np.int64 と 0-d tensor は、型ヒントの `int` に当たらないので契約外。

### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 5-1 | PF: 空でない tuple は tuple のまま残り、`call` の `self._batch_size + [self._num_ut]` で TypeError になる | 事象・原因 | L2 | 正しい | scheduling.py:117-123, 189。c1_batchsize.out: tuple (2,3) では `call raised TypeError: can only concatenate tuple (not "list") to tuple` |
| 5-2 | 例: `batch_size=x.shape[:2]` は構築できるが、すべての呼び出しで TypeError | 例 | L2 | 正しい | torch.Size では構築に成功し、call で `TypeError: can only concatenate tuple (not list) to torch.Size`（文言は tuple のときとわずかに違う） |
| 5-3 | PF: 空の tuple は `[()]` になる | 事象・原因 | L2 | 正しい | scheduling.py:120-121。`__init__` で `TypeError: ones(): ... found element of type tuple` |
| 5-4 | PF: numpy や 0-d tensor のスカラーは `len()` で失敗する | 事象 | L2 | 正しい | np.int64(2) では `object of type 'numpy.int64' has no len()`、torch.tensor(2) では `len() of a 0-d tensor`。どちらも `__init__` で起きる。OLLA ではこの 2 つは問題なく動く |
| 5-5 | OLLA: tuple を `[(2,3)]` と包み、`torch.full` が失敗する。`__init__` で例外になる | 事象・原因・例 | L2 | 正しい | link_adaptation.py:436-439, 463-464。`__init__ raised TypeError: full(): argument 'size' ... found element of type tuple`。torch.Size でも同じ |
| 5-6 | 修正案: スカラーは `[int(batch_size)]`、列は `list(batch_size)` に正規化する | 修正案 | L2 | 正しい | 対照パッチ（下記）で 7 通りの入力すべてが通り、出力の形も正しい |
| 5-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

### 対照実験
`PFSchedulerSUMIMO.__init__` と `OuterLoopLinkAdaptation.__init__` を包み、元の `__init__` に渡す前に batch_size を正規化した（`PATCH_MARKER` で差し替えが効いたことを確かめた）。tuple・torch.Size・()・np.int64・0-d tensor のどれでも、構築と呼び出しが成功した。出力の形は list / int で渡したときと同じ（例: `(2, 3, 14, 52, 4, 1)`、`(2, 3, 4)`）。

### 指摘全体
- 事象: 再現（L3。公開 API から、利用者に見える例外として再現し、対照実験も済ませた）
- 実害: 条件付き（型ヒントの外の型を渡したときだけ。どれも例外で止まり、静かに誤ることはない）
- 証明にもとづく重要度: **Nit**。tuple / torch.Size は契約不明。正当とみなしても契約外とみなしても、例外で止まり、`list(...)` で包めば容易に回避できる。標準の使い方（int / list）では起きない。契約次第で Important になる余地もない（例外停止で、回避が容易なため）。
- 報告された重要度（important）との差: important → Nit に下げる。

---

## 指摘 8: `OuterLoopLinkAdaptation.reset()` の `sinr_eff_init_fill` 既定値が 0.1 で、コンストラクタ（1.0）と違い、正の値かどうかも確かめない（src/sionna/sys/link_adaptation.py:489）

### 契約
- コンストラクタ: `sinr_eff_init=1.0`、`sinr_eff_init_fill=1.0`（link_adaptation.py:424-425）。docstring は「正でない sinr_eff_init は sinr_eff_init_fill に置き換える。既定値 1.0」（355-360）。`sinr_eff_init_fill <= 0` は ValueError にする（433-434）。
- `reset`: シグネチャは `sinr_eff_init=1.0, sinr_eff_init_fill=0.1`（486-490）。docstring は「sinr_eff_db_last と offset を初期化し直す」「Fill value for N/A SINR entries」とだけ書き、コンストラクタの既定値と揃えるとは書いていない（491-496）。
- 標準の経路: End-to-End_Example.py:481-484 は `self.olla.reset()` を引数なしで呼ぶ。

### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| 8-1 | reset の fill の既定値は 0.1（-10 dB）、コンストラクタは 1.0（0 dB） | 事象 | L2 | 正しい | link_adaptation.py:425, 489。c1_olla_reset.out でシグネチャを出力 |
| 8-2 | reset は正でない fill を拒まない | 事象 | L2 | 正しい | `reset(sinr_eff_init=0, sinr_eff_init_fill=0)` は例外にならず、`sinr_eff_db_last=-inf` になる。コンストラクタの `sinr_eff_init_fill=0` は ValueError になる |
| 8-3 | 例: `olla.reset(sinr_eff_init=0.)` で、新しく作ったオブジェクトより 10 dB 低く始まり、低い MCS を選ぶ | 例・影響 | L3 | 正しい | `sinr_eff_init=0` で新しく作ると 0 dB で MCS 5。`reset(sinr_eff_init=0.)` 後は -10 dB で MCS 3（num_allocated_re=1000、フィードバックなしの最初のスロット）。要素ごとの例 `[0,2,0,4]` でも、0 の要素だけ 5→3 になる |
| 8-4 | 例: `olla.reset(sinr_eff_init_fill=0)` で `sinr_eff_db_last=-inf` になる | 例 | L2 | 誤り（報告どおりの呼び方では起きない） | sinr_eff_init の既定値 1.0 は正なので、fill は使われない。結果は 0 dB、MCS 5。-inf になるのは、正でない sinr_eff_init と一緒に渡したときだけ（`reset(sinr_eff_init=0, sinr_eff_init_fill=0)`） |
| 8-5 | 影響: -inf のとき `db_to_lin` が 0 を返し、SINR のフィードバックが来るまで全員が最低の MCS になる | 影響 | L2 | 正しい（8-4 の条件を直したうえで） | init=0 かつ fill=0 では MCS 3 が続き（sinr_eff=None の次のスロットでも 3）、10 dB のフィードバックで 17 に戻る。MCS 3 は ILLA の lowest_available_mcs（c1_olla_lowest.out: sinr_eff が 0 / 1e-30 / 0.1 のどれでも 3）。なお既定の fill 0.1（-10 dB）でも同じ MCS 3 になり、この条件では -inf のほうが悪くなるわけではない |
| 8-6 | 修正案: 既定値を 1.0 にし、reset でも `> 0` を確かめる | 修正案 | L2 | 正しい | 対照パッチで、`reset(sinr_eff_init=0.)` が 0 dB・MCS 5（新しく作ったときと同じ）になり、fill ≤ 0 は ValueError になった |
| 8-7 | 重要度 important | 重要度 | — | 誤り（Nit） | 下記 |

### 対照実験
`OuterLoopLinkAdaptation.reset` を、既定値 `sinr_eff_init_fill=1.0` で正の値を確かめる版に差し替えた（`PATCH_MARKER` とシグネチャを出力して、効いたことを確かめた）。`reset(sinr_eff_init=0.)` と `reset(sinr_eff_init=[0,2,0,4])` の結果は、新しく作ったオブジェクトと同じ（0 dB / MCS 5、`[5,10,5,12]`）になった。差は消えた。

### 到達性
- 引数なしの `reset()`（tutorial の経路）では fill を使わないので、新しく作ったときと同じ（0 dB、MCS 5。c1_olla_reset.out の「reset() (E2E tutorial path)」）。
- 差が出るのは、利用者が reset に正でない `sinr_eff_init` を明示して渡したときだけ。影響は、最初の SINR フィードバックが来るまでの数スロットの MCS に限られる。

### 指摘全体
- 事象: 再現（L3。公開 API で選ばれる MCS が 5 から 3 になる）
- 実害: 条件付き。reset の結果は reset 自身のシグネチャ（既定値 0.1）どおりなので、reset の契約に照らすと誤りではない。「reset はコンストラクタの既定値に戻すべき」と読むかどうかは、文書に書かれていない（契約不明）。
- 証明にもとづく重要度: **Nit**。標準の経路（引数なしの `reset()`）では起きない。正でない sinr_eff_init を明示したときだけ、最初のフィードバックまで MCS が低くなる。fill ≤ 0 は、コンストラクタが拒む値（契約外）。「reset はコンストラクタと揃えるべき」とみなすなら、静かに MCS が下がるので Important になる余地がある。契約次第で Important。
- 報告された重要度（important）との差: important → Nit に下げる。報告の例のうち `reset(sinr_eff_init_fill=0)` 単独の例は誤り。

---

## 新しい問題
なし（言い換えになるもの、たとえば「reset はコンストラクタに渡した独自の sinr_eff_init を復元しない」は、指摘 8 と同じ論点なので数えない）。

## 試したが失敗した証明
- 指摘 2 の修正案を、方向の引数なしで関数の中だけで実装しようとした。正方の置換行列（[[0,1],[1,0]]）では、行の和も列の和もすべて 1 になり、uplink か downlink かを決められなかった。そのため対照パッチでは方向（`users_on`）を外から与えた。
- 指摘 11 の「誤った入力を通す」を、報告の例 `[[1,1],[0,0]]` で証明しようとした。この行列は uplink として読めば正しい割り当てなので、関数が誤りと判定できる例にならなかった。どちらの向きでも誤りになる非正方の例（`[[1,1],[0,0],[1,0]]`）に置き換えて再現した。`[[1,0],[0,1],[1,0]]`（#11-b''）も downlink の 3 UT×2 BS としては正しいので、修正後の検証でも通る。誤りの証明には使えなかった。
- 指摘 8 の報告の例 `reset(sinr_eff_init_fill=0)` で -inf を再現しようとしたが、再現しなかった（0 dB のまま）。
