# B1: id 4, 7, 15, 22（`src/sionna/sys/phy_abstraction.py` の `new_bler_table` と BLER テーブルの読み込み・補間）

共通の実行条件: HEAD e0e5030c、CPU 実行（`CUDA_VISIBLE_DEVICES=`）、`PYTHONPATH=<worktree>/src`。
各スクリプトは先頭で import 元（`...\slop-verify-20261217-113021-d593\src\sionna\sys\phy_abstraction.py`）を出力している。
乱数は `torch.manual_seed(0)` と `sionna.phy.config.seed = 0` で固定した。
`new_bler_table` は本物のリンクレベルシミュレーション（`CodedAWGNChannelNR` + `sim_ber`）をそのまま回した。`batch_size` と `max_mc_iter` を小さくしており、内部関数の差し替えはしていない。
モンテカルロの BLER 値そのものは、どの主張の根拠にもしていない（inf か有限か、ファイルが壊れるか、例外が出るかで判定）。

---

## id 4 — `new_bler_table` と `bler_table_filenames` の setter が補間テーブルを作り直さない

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

## id 7 — `cb_sizes` が numpy 配列で `filename` があると、`json.dump` が書き込みの途中で落ちる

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

## id 15 — 空の `{'MCS': {}}` のプレースホルダが残り、`_get_batch_size_interp_mat` の `max()` が落ちる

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

## id 22 — `filename_log` の `logging.basicConfig` は、2 回目以降や設定済みの環境では効かず、効くとプロセス全体を変える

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

## 新しい問題

なし。作業中に `_interpolate_snr` の QhullError を見つけた（下の 1）が、id 13（`except ValueError` しか捕まえない）と同じ原因の別の入力なので、新しい問題としては数えない。

## 試したが失敗した証明

1. id 4 の 4c(ii) の最初の版では、書き換えた表の MCS10 の BLER をすべて 1.0 にした。対照として `_interpolate_snr()` を呼ぶと、`griddata` が `QhullError (all points have the same x coordinate)` で落ち、対照実験にならなかった。BLER を `0.5+0.5*b` に変えて、もう一度実行した（現在の出力）。この QhullError は id 13 と同じ原因（`except ValueError` だけ）。
2. exp7b の最初の版では、カテゴリ 1 が残っているかを文字列 `'"1": {\n            "index"'` で調べた。しかし indent=6 の書式と合わず、書き込む前の時点から False になって判定に使えなかった。`"BLER"` 配列の数（4 個 → 2 個）で判定し直した（`categories visible` の行は、table index の "1" とも一致するので根拠にしていない）。
