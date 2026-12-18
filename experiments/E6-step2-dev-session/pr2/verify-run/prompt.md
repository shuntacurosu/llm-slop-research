# 検証の外枠 v0.4（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261218-004200-1e52）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261218-004200-1e52/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- サブエージェントを使うときは、バックグラウンド（run_in_background）にしない。並行に使うときは、1 つのメッセージで複数を前景で呼ぶ。
  （バックグラウンドのサブエージェントを使うと、最終の答えを書いた後もこのセッションが終わらないことがある。）
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が 09f8323df87b796658b0add836997968597462fd であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-bler-table/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261218-004200-1e52/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261218-004200-1e52/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261218-004200-1e52/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261218-004200-1e52/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
  対象の指摘すべてについて 1 件ずつ書く。確かめている途中で見つけた別の問題は、id を 12 から振り、`"origin": "new"` として加える。
  ```
  [{"id": 番号, "origin": "review|new", "location": "file:line", "event": "reproduced|not_reproduced|unproven", "harm": "yes|conditional|none|unproven", "proof": "L0|L1|L2|L3", "env_blocked": true|false, "contract_unknown": true|false, "severity": "Important|Important-env|Nit", "reported_severity": "important|nit|pre_existing|null", "note": "根拠を一行で"}]
  ```
  - `env_blocked`: 実行環境の理由（GPU・OS・外部依存・長時間の実行など）で L3 まで確かめられなかったときに true。
  - `contract_unknown`: 正当な使い方かどうかを契約（docstring など）から判断できず、重要度が契約次第で変わるときに true（検証基準の「契約不明」）。
  - `severity` の `Important-env` は、検証基準の「Important（実害未証明・実行環境）」。
  - `reported_severity`: レビューが付けた重要度。新しい問題は null。
- 最後の返答には、verdicts.json と同じ内容だけを書く。

---

# 検証基準 v0.4

指摘は「事象が起きること」と「実害があること」を証明できた範囲で報告する。
証明できなかった部分は消さずに、未証明と明記する。

## 指摘を主張に分けて確かめる

1 つの指摘を最小単位の主張に分け、主張ごとに確かめる。属性は次のとおり。

- 事象: 何が起きるか
- 原因: なぜ起きるか
- 例: 具体的な入力や値
- 数値: 距離・件数・割合など
- 影響: 利用者にとっての実害
- 到達性: どの経路・条件で起きるか
- 重要度・分類
- 修正案

原因が正しくても、例や数値が誤っていることがある。指摘全体を 1 つの正誤で判定しない。

## 証明レベル

- L0: 主張だけ（確かめていない）
- L1: コードを読んで確認した（`file:line` を引用する。名前からの推測は L1 にならない）
- L2: 事象を実行して再現した（スクリプトと出力がある）
- L3: 公開 API または既定の経路を通して、利用者に見える出力で実害を再現し、下の点検を済ませた

動作についての主張は、実行できるなら実行して確かめる（L2 以上）。
実行できない場合は L1 にとどめ、実行できない理由を書く。
理由は「実行環境」（GPU・OS・外部依存・長時間の実行など、手元で動かせない）か、それ以外かを分けて書く。
「実行できなかった」と「実行して実害が見つからなかった」は別のものとして扱う。

## 証明の点検（L2 以上では必須）

- **対象のコードを実行したか**: import 元のパスなどを出力して示す。
- **対照実験**: 原因を取り除いた版（パッチ・差し替え）で、症状が消えることを確かめる。
  差し替えが実際に効いたことも確かめる。差し替えが空振りした比較は、何も証明しない。
- **影響は最終的な使われ方まで追う**: 途中の値の異常で止めない。
  その値が利用者に見える出力を変えるかを確かめる。
- **到達性**: 既定値・公開 API・標準的な使い方で起きるか、特殊な入力でだけ起きるかを確かめる。
  その入力が契約（docstring・型ヒント）の範囲内かも確かめる。
  他の部品の制約（呼び出し側の前提や検証）で、到達できなくなっていないかも見る。
  報告された例や条件で起きないときは、そこで止めない。原因の仕組みから、契約の範囲の中で起きる条件
  （値の範囲の端や境界など）を探し、探した範囲を書く。見つからなければ「探した範囲では実害なし」と書く。
- **数値**: 自分で計算し直し、何をどう測ったか（定義）を書く。
  別の量や別の条件の値を取り違えていないか確かめる。
  定義が何通りもありうる数値は、考えられる定義ごとに計算する。1 つの定義で合わないことを根拠に「誤り」としない。

## 書き方

- 事実と推論を分ける。推論には「推論:」、修正後や将来に起きることには「将来:」を付ける。
- 証明できなかった主張は「未証明」と書く。未証明は誤りの証拠ではないので、削除しない。
  ただし、未証明の主張を根拠に重要度を上げない（下の「Important（実害未証明・実行環境）」の条件をすべて満たす場合を除く）。
- 確かめている途中で別の問題に気づいたら、元の指摘とは分ける。
  その問題にも同じ証明の要件を当て、L2 未満なら「未検証」と書く。
  すでに書いた内容の言い換えを、新しい問題として数えない。

## 正当な使い方（契約）

到達性や重要度を判断するときの「正当な使い方」は、次のどれかに書かれている使い方とする。

- API ドキュメント、docstring、型ヒント
- tutorial、サンプル、テスト

拡張点についても同じ。文書化された拡張点（継承用と書かれた基底クラス、フックなど）を使うのは正当な使い方。
文書化されていない継承や上書きは、契約不明とする。

どこにも書かれていない使い方は「契約不明」とする。
契約不明の場合は、正当とみなしたときと契約外とみなしたときの両方の重要度を書き、下の基準では Nit 以下に置く。
理由として「契約次第で Important」と書く。

利用者向けの文書（API ドキュメント、docstring、型ヒント、tutorial）と、テストやコード中のコメントが食い違うときは、
利用者向けの文書を優先する。食い違いそのものも指摘に書く。

## What Important means here

重要度は、主張された影響ではなく、**証明された実害**で決める。

- **Important**: 次のどれかを L3 で示せたもの。
  - 既定・標準の使い方で、利用者に見える結果が静かに誤る、またはデータが失われる
  - 正当だが特定の使い方で、結果が静かに誤る（「正当」は上の契約の定義に従う）
  - 標準的な使い方で例外停止する
- **Important（実害未証明・実行環境）**: 実行環境の理由で L3 にできないが、上のどれかに当たる失敗が、
  コードから決定的に読み取れる（L1）か、実行して事象を再現できた（L2）もの。
  入力から失敗までの経路を `file:line` で示し、実行時の値や名前からの推測に頼らないこと。
  指摘には「実害未証明（実行環境）」と明記する。
- **Nit at most**: 次のどれか。
  - 契約外の入力や、幾何的・物理的に満たせない設定など、特殊な条件でだけ起きる
  - 例外で止まり、回避が容易
  - 途中の値は異常だが、利用者に見える出力は変わらない
  - 実害が未証明（上の「実行環境」の条件をすべて満たすものを除く）。実行して実害が見つからなかったもの（契約の範囲の中で起きる条件を探したうえで）も、ここに入る
  - 契約不明の使い方でだけ起きる
- Pre-existing の扱いは既定どおり。

---

# 対象の指摘

レビュー対象: 直前の /code-review が見た範囲（このコミットは、レビュー終了時の作業ツリーを写したもの）
以下はレビューが出力した JSON に、番号（id）を付けたもの。

```json
[
  {
    "id": 1,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 778,
    "summary": "After an append adds a CBS smaller than the ones already stored, that MCS quietly stops working: get_bler returns inf, so ILLA never picks it. The new append-merge (lines 1325-1329) puts new CBS keys after the existing ones, so they are out of order. _get_bler_curves then passes them unsorted to RectBivariateSpline, which raises 'x must be strictly increasing'. _interpolate_bler turns that error into a warning and leaves the MCS at inf, and the unsorted order is also saved to the file. Unsorted user input for cb_sizes or snr_dbs fails the same way. Fix: sort cbs_vec in _get_bler_curves and reorder bler_mat to match (for example with np.argsort), or insert new CBS keys in sorted order.",
    "failure_scenario": "new_bler_table(snr, [100, 2000], {MCS 27}), then new_bler_table(snr, [24], same sim_set, write_mode='a'). The CBS keys become [100, 2000, 24], a RuntimeWarning says 'x must be strictly increasing', and get_bler(27, 1, 0, 500, 10**0.5) goes from 0.01 to inf. Reproduced.",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1369,
    "summary": "new_bler_table now fails at the very end with `ValueError: max() iterable argument is empty` when every MCS of a new (category, table index) is skipped. The loop creates {'index': {}} and {'MCS': {}} (lines 1254-1260) before it knows any simulation will succeed. deep_update copies those empty dicts into self._bler_table, and the new _update_interpolation call reaches _get_batch_size_interp_mat, which calls max([]) (lines 421/426). Skipped MCS include ones the MCS decoder rejects and simulations that raise ValueError/RuntimeError, such as CUDA OOM. The internal table is already changed when this happens, and the filename is not added to the list. Fix: create the category and index dicts only when a result is stored (use _set_mcs_entry), and make _get_batch_size_interp_mat skip empty sub-dicts.",
    "failure_scenario": "PHYAbstraction().new_bler_table([0., 10.], [24], {'category': {0: {'index': {7: {'MCS': [3]}}}}}) or with category 5 → ValueError: max() iterable argument is empty after the loop finishes. Reproduced for both.",
    "severity": "important"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 894,
    "summary": "new_bler_table, and now also the bler_table_filenames setter, can fail with scipy's QhullError once all simulations have finished. This happens when a new curve is degenerate, for example every BLER equal (all 1.0 when the SNR range is too low for that MCS) or a single SNR point. Both methods now call _update_interpolation. Its griddata call in _interpolate_snr raises QhullError, which is a RuntimeError, and only ValueError is caught there (also at line 831). The old code never interpolated in new_bler_table, so these runs used to succeed. Now the results are lost if filename is None, and the BLER and SINR tables can end up from different updates. Fix: catch (ValueError, RuntimeError) in both interpolators, as the warning path intends.",
    "failure_scenario": "A sim_ber that returns all-ones BLER for MCS 27 with snr_dbs=[-5, 0] raises QhullError 'all points have the same x coordinate'. snr_dbs=[5.0] with two CBS raises QhullError 'not enough points'. Both reproduced, and self.bler_table was already updated.",
    "severity": "important"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 369,
    "summary": "On Windows, a long new_bler_table run now stops with PermissionError [WinError 5] if any other process has the table file open when a CBS result is written. The cause is that os.replace needs delete-share access to the target. That process can be a reader, an editor or an antivirus scan. The error is not caught by the loop's except (ValueError, RuntimeError), so the whole run aborts. The old open(filename, 'w') worked in the same situation. os.replace also replaces a symlinked filename with a regular file instead of writing through the link. Fix: on PermissionError, retry briefly or fall back to writing the file in place, or catch OSError around the write and log it so the simulation continues.",
    "failure_scenario": "Write the table once, keep open(fn, 'r') open, then call _write_table again: PermissionError [WinError 5] on '...tmp' -> 't.json'. A plain open(fn, 'w') works while the reader is open. Reproduced on this machine.",
    "severity": "important"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 784,
    "summary": "For a single-CBS table, snr_table_interp is not constant across CBS, which contradicts the new docstring. Results differ by several dB whenever the BLER curve has repeated values, such as 1.0 at low SNR or 0.0 after early stop. Copying the curve onto about 86 CBS rows creates many identical (BLER, CBS) points with different SNRs. griddata/Qhull keeps one of them at random, and the choice changes from row to row. Fix: for a single CBS, compute the SNR-vs-BLER curve once in 1D on a de-duplicated monotone curve and tile it, or remove repeated BLER points before calling griddata.",
    "failure_scenario": "A file with a single CBS 100, SNR [-5, 0, 5, 10, 15, 20] and BLER [1, 1, 0.5, 0.01, 0, 0] gives SINR values from -3 to 1 dB at BLER 0.9 depending on CBS. A curve [1, 0, 0] gives 9.9 dB in row 0 and 19.8 dB in row 1 at BLER 0.01. Reproduced.",
    "severity": "important"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1202,
    "summary": "Two jobs appending to the same file overwrite each other's results. This is a common setup, for example one process per MCS. Append mode reads the file once at the start and then rewrites the whole table after each CBS (line 1333), so the last writer wins. The new atomic replace does not prevent this. Fix: reload the file and merge just before each write, under a file lock, or document that concurrent appends are not supported.",
    "failure_scenario": "Job A appends MCS 3 and job B appends MCS 4 to table.json at the same time. Each write replaces the file with that job's snapshot plus its own MCS, so the other job's MCS is lost.",
    "severity": "pre_existing"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 403,
    "summary": "The 'No BLER table found' warning never appears. self._bler_table is always DeepUpdateDict({'category': {}}), which never equals {}. This is in the setter this change edits. Fix: test `not self._bler_table['category']`.",
    "failure_scenario": "PHYAbstraction(load_bler_tables_from='missing.json') prints only the per-file 'does not exist' warning. The summary warning that points users to new_bler_table never shows.",
    "severity": "pre_existing"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1366,
    "summary": "The table returned by new_bler_table shares its CBS dicts and SNR_db lists with self.bler_table. If the caller edits the returned table, the internal table changes too, and the interpolated tensors are not updated to match. deep_update assigns values by reference at the stop keys and for new MCS entries. One snr_dbs list is also shared by every new MCS entry. Fix: deep-copy new_table before merging it, or return a copy.",
    "failure_scenario": "t = phy.new_bler_table(...); t['category'][0]['index'][1]['MCS'][3]['CBS'].clear() also empties phy.bler_table's entry, while get_bler still uses the old interpolation.",
    "severity": "pre_existing"
  },
  {
    "id": 9,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 368,
    "summary": "If the target file is read-only on Windows, _write_table leaves a stray '<file>.<uuid>.tmp' behind, and the error names the temp file instead of the real problem. shutil.copymode makes the temp file read-only, so os.replace fails. The cleanup os.remove in the finally block then also fails on the read-only temp file, and its error replaces the original one. Fix: clear the read-only bit (os.chmod) before os.remove in the finally block, or apply copymode only after a successful replace.",
    "failure_scenario": "chmod the table to S_IREAD, then call _write_table: PermissionError on 't.json.<uuid>.tmp', and listdir shows the leftover .tmp file. Reproduced.",
    "severity": "nit"
  },
  {
    "id": 10,
    "file": "test/unit/sys/test_phy_abstraction.py",
    "line": 542,
    "summary": "monkeypatch.undo() in test_new_bler_table_failed_write_keeps_file also removes the fast_sim_ber fixture's patch, because both use the same monkeypatch instance. Any new_bler_table call added later in this test would run the real Monte-Carlo simulation. Line 532 also patches the global stdlib json.dump, not a name inside the module, which affects all code in the process while it is active. Fix: patch inside a `with monkeypatch.context() as m:` block instead of calling undo().",
    "failure_scenario": "Adding another phy_abs.new_bler_table(...) after line 542 would quietly run the slow real sim_ber instead of the fake one.",
    "severity": "nit"
  },
  {
    "id": 11,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1190,
    "summary": "A non-integer MCS, table index or category in sim_set is silently rounded down, and the result overwrites the entry of that integer key. cb_sizes now rejects non-integer values (line 1183), but sim_keys and the simulation loop just call int(category), int(table_index) and int(mcs) (lines 1190, 1253, 1258, 1263). Fix: apply the same `int(x) != x` check to the keys and MCS values in sim_set.",
    "failure_scenario": "new_bler_table(snr, [24], {'category': {0: {'index': {1: {'MCS': [14.5]}}}}}) simulates MCS 14 without any message, and in write_mode='w' replaces the existing MCS 14 entry of self.bler_table.",
    "severity": "nit"
  }
]
```
