## 概要
`src/sionna/sys/phy_abstraction.py` の BLER 表まわりの不具合 4 件を直します。

### 1. 表を差し替えたり追加したりしても、補間が作り直されない
- `bler_table_filenames` の setter と、`new_bler_table` の最後の併合のあとで、BLER と SINR の補間を作り直すようにした（`_update_interpolation`）。
- `new_bler_table` で足した MCS（例: category 0・table 1・MCS 28）が、`get_bler`・PHYAbstraction の呼び出し・ILLA で使えるようになる。

### 2. `cb_sizes` が NumPy の配列だと、表のファイルが壊れて実行が止まる
- SNR の値・CBS・category・table index・MCS を Python の型にそろえてから JSON に書くようにした。整数でない CBS は `ValueError`。
- 表は一時ファイルに書いてから `os.replace` で置き換える。書き込みが途中で失敗しても、元のファイルは壊れない。

### 3. 追記モードで同じ MCS を計算し直すと、保存済みの CBS の曲線が消える
- `write_mode='a'` で、すでにある MCS には新しい CBS の曲線を足す（同じ CBS は新しい結果で上書き）。
- SNR の格子が既存の項目と違うときは、シミュレーションの前に `ValueError` を出す。
- 内部の表のその MCS は、追記先ファイルの項目と同じにする（ファイルを読み直したのと同じ状態）。利用者が選んだ方針。`filename` を指定しない `'a'` では、内部の表の項目に同じ規則を当てる。`'w'` は今と同じ。

### 4. CBS が 1 つだけの表を読み込むと、内部のエラーで構築が止まる
- CBS が 1 つの MCS は、その曲線を CBS の補間格子全体に複製し、SNR の方向だけで補間する（CBS の方向には一定）。
- SINR 表では、同じ BLER 値が続く点を 1 つにまとめてから複製する。単調な曲線では、1 次元の区分線形の逆関数と一致する。

### レビューで見つかり、あわせて直したもの
- 補間の前に CBS を昇順に並べる（既存より小さい CBS を追記しても、その MCS が inf にならない）。
- 補間で `RuntimeError`（scipy の `QhullError`）も捕まえ、警告を出してその MCS の表だけを飛ばす（BLER が一定の曲線などで、構築や `new_bler_table` が止まらない）。

### 挙動の変更
- `write_mode='a'` は、MCS の項目を置き換えず、CBS の曲線を併合する。SNR の格子が違うと `ValueError`。
- 補間に失敗する縮退した曲線は、例外で止まらず、警告を出してその MCS の表を飛ばす。
- 整数でない `cb_sizes` は `ValueError`。

## テスト
- 回帰テストを `test/unit/sys/test_phy_abstraction.py` に足した。直す前のコードで失敗し、直した後に通ることを確かめた。`new_bler_table` のモンテカルロ計算は、決まった BLER 曲線を返す偽の `sim_ber` に差し替えている。
  - `test_new_bler_table_updates_interpolation`（1）
  - `test_new_bler_table_numpy_inputs`、`test_new_bler_table_failed_write_keeps_file`（2）
  - `test_new_bler_table_append_merges_cbs`（3）
  - `test_single_cbs_table`（4）
  - `test_new_bler_table_append_smaller_cbs`、`test_degenerate_bler_curve_is_skipped`（レビュー #1、#3）
- `uv run pytest test/unit/sys` の結果は 265 passed、4 failed。失敗は `test_topology.py::TestHexagonalGrid::test_compiled` の 4 件で、この環境に MSVC（`cl`）が無いため（`InvalidCxxCompiler`）。変更前のコードでも同じく失敗する。

## Review notes
`/code-review xhigh` の指摘（slop-verify で検証済み）への対応です。
- #1（Important）既存より小さい CBS を追記すると、CBS の順序が崩れてその MCS が inf になる: 直した（補間の前に CBS を昇順に並べる）。
- #3（Important）BLER が一定などの縮退した曲線で、`QhullError` が捕まらずに止まる: 直した（`RuntimeError` も捕まえ、警告を出して飛ばす）。
- #5（Important）CBS が 1 つの表で、`snr_table_interp` が CBS ごとに変わる: 直した（同じ BLER 値が続く点をまとめてから複製する）。
- #2（Nit）新しい (category, index) の MCS がすべて飛ばされると、最後に `max()` が空で ValueError: 見送り。特殊な条件でだけ起き、例外で止まる。結果はファイルと内部の表に残る。空の項目ができること自体は変更前から。
- #4（Nit）Windows で、別のプロセスが削除共有なしでファイルを開いていると、`os.replace` が PermissionError になる: 見送り。外部のハンドルという特殊な条件で、例外で止まり、`write_mode='a'` でやり直せる（追記は CBS 単位で併合される）。
- #6（契約不明、利用者が判断）同じファイルへの並行した追記で、片方の結果が消える: 見送り。並行した書き込みは想定外。変更前からある。
- #7（Nit、既存）「No BLER table found」の警告が出ない: 見送り。結果は変わらず、変更前から同じ。
- #8（契約不明、利用者が判断）`new_bler_table` の戻り値が、内部の表と dict やリストを共有する: 見送り。変更前からの動き。
- #9（Nit）読み取り専用のファイルに書くと `.tmp` が残り、エラーが一時ファイルを指す: 見送り。特殊な条件で、変更前も PermissionError で止まる。元のエラーは traceback に残る。
- #10（Nit）テストの `monkeypatch.undo()` が fixture の差し替えも戻す: 見送り。`undo` のあとで `sim_ber` を呼ばないので実害が無い。
- #11（Nit）整数でない MCS・table index・category が黙って切り捨てられる: 見送り。これらは定義上整数で、契約外の入力。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
