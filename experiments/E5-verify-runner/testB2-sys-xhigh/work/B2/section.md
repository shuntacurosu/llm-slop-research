# グループ B2: id 13, 16, 17, 19, 21（phy_abstraction.py の BLER テーブル読み込み・検証・補間・get_bler）

## 共通事項

- HEAD: e0e5030c9bff2d0a1f6ea73adb020b2336621338（親が確認済み）。
- 実行方法: `CUDA_VISIBLE_DEVICES= PYTHONPATH=<worktree>/src D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe slop-exp/B2/<script>.py`（CPU）。
- 環境: python 3.12.13 / torch 2.14.1+cu130 / scipy 1.18.1。
- import 元: 各スクリプトの冒頭で `sionna.sys.phy_abstraction from: D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\phy_abstraction.py` を出力しています（`common.py:banner()`）。どのスクリプトもこの worktree のコードを実行しています。
- 対照実験の差し替えは `common.py:patch_method` で行いました。対象メソッドのソースを取り出し、1 か所だけ文字列を置き換えて exec し、クラス属性を差し替えます。置換対象が見つからないときは assert で止まり、置換後は `applied=True` を出力します。これで差し替えが空振りしていないことを確かめました。
- 乱数: torch/numpy の seed と `sionna.phy.config.seed` を 0 に固定しました。
- 表の作り方: 13 と 17 は、**`new_bler_table` を最小設定（batch_size=10〜20, max_mc_iter=3〜15）で実際に回して JSON を作りました**（手で作った JSON ではありません）。17 の補足（v17b）と 21 だけは、生成済みの JSON や同梱の表を加工した JSON を使い、そのことを明記しています。
- 生成物: `slop-exp/B2/*.json`、出力ログ: `slop-exp/B2/*.out`。

---

## id 13 — 表を構築するとき、`_interpolate_snr` が QhullError（RuntimeError）を捕まえず、構築が例外で止まる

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

## id 16 — 補間テンソルの範囲の外にある (category, table, MCS) で、`get_bler` が inf を返さずに ValueError を出す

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

## id 17 — `_interpolate_bler` が、昇順でない CBS や SNR をそのまま `RectBivariateSpline` に渡す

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

## id 19 — 'No BLER table found' の警告が決して出ない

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

## id 21 — `validate_bler_table` が、文書にある `EbN0_db` キーを拒否する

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

## 新規（作業中に見つけた別の問題）

### new-B2-1 — `snr_dbs` が昇順でなく、既定の `early_stop=True` のとき、`new_bler_table` はシミュレーションしていない SNR 点を BLER=0 として記録する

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

## 試したが失敗した証明

- `v13_tutorial.py`: tutorial の設定に MCS 0（cat1 tab2）を加えて、BLER がすべて 0 になる条件を作ろうとしました。しかし MCS 0 は `Unsupported coderate (r<1/5)` で simulation 自体が失敗し、表に入りませんでした。読み込みは成功したので、ここでは再現していません。代わりに MCS 2 を使った `v13_tutorial2.py` で再現しました。
  - MCS 0 が `new_bler_table` の中で飛ばされる挙動は、id 15 の担当範囲（空の placeholder）に関係するかもしれません。ここでは調べていません。
- 上記以外に、失敗した証明はありません。
