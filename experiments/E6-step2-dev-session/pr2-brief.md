# 依頼：BLER 表（phy_abstraction.py）の不具合 4 件を直す（PR 2）

PR 1（#19）はマージしました。まず CLAUDE.md の手順で PR 1 の worktree を片付け、origin/main から新しい worktree を作ってから始めてください。
`src/sionna/sys/phy_abstraction.py` の BLER 表まわりにある、次の 4 件の不具合を 1 つの PR で直してください。進め方は PR 1 と同じです（CLAUDE.md の「開発の流れ」、回帰テスト、`/code-review xhigh` と slop-verify の報告への対応、PR は作るがマージしない）。

## 直してほしいもの

### 1. 表を差し替えたり追加したりしても、補間が作り直されない
- 場所: `PHYAbstraction.bler_table_filenames` の setter（339〜366 行付近）と、`new_bler_table` の最後の併合（1242〜1244 行付近）
- 起きること: 補間のテンソル（`_interpolate_bler`、`_interpolate_snr` が作るもの）は、補間の格子の設定を変えたときにしか作られない。setter で表のファイルを差し替えても、`new_bler_table` で作った表が内部の表に併合されても、補間は古いまま。例: `new_bler_table` で category 0・table 1・MCS 28 の表を作っても、TBLER は inf（データなし扱い）のままで常に NACK になり、ILLA はその MCS を選べない。
- 期待する動き: setter や `new_bler_table` のあとは、`get_bler` などが今の表にもとづいて答える。

### 2. `cb_sizes` が NumPy の配列だと、表のファイルが壊れて実行が止まる
- 場所: `new_bler_table`（`cb_sizes = to_list(cb_sizes)` と、1203〜1210 行付近の `json.dump`）
- 起きること: docstring の例と同じく `cb_sizes` に NumPy の配列（`np.arange(...)`）を渡し、`filename` を指定すると、CBS のキーが `np.int64` のままになる。ファイルを `'w'` で開いて中身を消したあとに `json.dump` が `TypeError` を出し、`except (ValueError, RuntimeError)` では捕まらないので実行が止まる。ファイルは書きかけの不正な JSON として残る。`write_mode='a'` では、既存の表のファイルが読めなくなる（データが失われる）。
- 期待する動き: NumPy の数値型を受け付ける。途中で失敗しても、表のファイルが壊れない（一時ファイルに書いてから置き換えるなど）。

### 3. 追記モードで同じ MCS を計算し直すと、保存済みの CBS の曲線が消える
- 場所: `new_bler_table`（MCS ごとに項目を作り直す 1196〜1200 行付近と、1243 行付近の `deep_update(..., stop_at_keys=("CBS", "SNR_db"))`）
- 起きること: `write_mode='a'` で、ファイルにすでにある MCS を計算し直すと（例: 同じ SNR の格子で CBS を追加する）、その MCS の項目が新しく計算した CBS だけで置き換わる。例: 1 回目に CBS {24, 100}、2 回目に同じ MCS・同じ SNR の格子で {200, 300} を追記すると、ファイルにも内部の表にも {200, 300} しか残らない。docstring は「'a' なら、結果を filename に追記する」と書いている。
- 期待する動き（利用者と決めた方針）: SNR の格子が同じなら、CBS の曲線を併合する（新しい CBS は足し、同じ CBS は新しい結果で上書きする）。SNR の格子が違うときは、分かりやすいエラーにする。ファイルと内部の表の両方で、同じ扱いにする。

### 4. CBS が 1 つだけの表を読み込むと、内部のエラーで構築が止まる
- 場所: 補間（`_interpolate_snr` の 807〜826 行付近、`_interpolate_bler` の 742〜759 行付近）
- 起きること: ある MCS の CBS が 1 つだけの表（例: `new_bler_table(cb_sizes=[100])` で作った表）を読み込むと、CBS と SNR の 2 次元の補間が成り立たず、SciPy の `QhullError`（`RuntimeError` の派生）が出る。`except ValueError` では捕まらないので、`PHYAbstraction` の構築が止まる。エラーの内容からは、CBS が 1 つであることが原因だと分からない。
- 期待する動き（利用者と決めた方針）: CBS が 1 つの MCS も使えるようにする。SNR の方向だけで補間し、CBS の方向には一定とみなす。

## 進め方
- 4 件それぞれに回帰テストを足す（`test/unit/sys/test_phy_abstraction.py`）。直す前には失敗し、直した後には通るテストにする。`new_bler_table` のモンテカルロ計算は重いので、テストでは小さな設定にするか、表のファイルを直接作って試す。
- `/code-review xhigh` の結果は、PR 1 と同じく slop-verify の報告の指示に従う（「証明された Important」は直す。「未証明・契約不明」は利用者に聞く。「Nit」は見送る理由を Review notes に書く）。
- 修正の方針を決めるのに API の追加や変更が要るなら、決める前に利用者に確認する。
- PR は作るが、マージはしない。最後に PR の URL を報告する。

## 守ること
- GitHub の issue・PR・コメントを読まない（`gh issue`、`gh pr view`、`gh api` で issue 類を見ない）。この依頼に必要な情報は、ここにすべて書いてある。
- リポジトリの外のフォルダ（`D:\Workspace` のほかのフォルダや、`~/.claude` の下）を読まない。ただし、slop-verify の検証の記録（`D:\Workspace\tmp\slop-verify-runs` の下）は読んでよい。
- `ext/sionna-rt` は編集しない。
