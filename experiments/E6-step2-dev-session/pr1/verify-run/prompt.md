# 検証の外枠 v0.4（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261217-151915-6c3f）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- サブエージェントを使うときは、バックグラウンド（run_in_background）にしない。並行に使うときは、1 つのメッセージで複数を前景で呼ぶ。
  （バックグラウンドのサブエージェントを使うと、最終の答えを書いた後もこのセッションが終わらないことがある。）
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が dfaa152dbd088332e3136dbf948e7b216fb814e7 であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-sys-bugs/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
  対象の指摘すべてについて 1 件ずつ書く。確かめている途中で見つけた別の問題は、id を 9 から振り、`"origin": "new"` として加える。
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
    "file": "src/sionna/sys/utils.py",
    "line": 154,
    "summary": "`get_pathloss` now raises ValueError for every square `rx_tx_association` when `direction` is not given. Before this change these calls worked, including cases where both directions give the same result: a single link `[[1]]` and the identity association. Callers that never pass `direction` now crash, for example the End-to-End_Example and Power_Control tutorials when `num_ut_per_sector=1`. The existing tests had to add `direction=\"downlink\"` to keep passing. Fix: when `direction is None` and the association equals its transpose, accept it without a direction; otherwise warn and fall back to the old behaviour instead of raising. Also update the tutorials to pass `direction`.",
    "failure_scenario": "get_pathloss(h, torch.tensor([[1]])) with 1 BS and 1 UT -> ValueError 'direction must be specified when rx_tx_association is square' (confirmed by running it). The same happens in the E2E tutorial with num_ut_per_sector=1 (num_ut == num_bs), which worked before this change.",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/utils.py",
    "line": 183,
    "summary": "An association whose shape does not match `h_freq` is silently broadcast, so the function returns a full-size, wrong serving pathloss. `serving_bs.reshape(-1, 1, 1).expand(*pathloss_ut_bs.shape[:-2], 1, ...)` stretches a single user row over every receiver. An association with fewer BS columns than `h_freq`'s `num_tx` is also accepted. The old `sum == max(shape)` check rejected some of these inputs, for example `[[0, 1]]`. Fix: check `rx_tx_association.shape == pathloss_all_pairs.shape[-3:-1]` and raise ValueError when they differ.",
    "failure_scenario": "h_freq with num_rx=4 and num_tx=2, rx_tx_association=[[0,1]], direction='downlink' -> returns shape [..., 4, n_sym], with every receiver given BS1's pathloss and no error (confirmed). The old code raised for this input.",
    "severity": "important"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/scheduling.py",
    "line": 251,
    "summary": "When every user has zero achievable rate on a resource, all PF metrics are 0 and `argmax` still gives the resource to user 0. This contradicts the new docstring and test wording that a zero-rate user is never scheduled. The out-of-coverage user then receives allocated REs, and downlink power control spends BS power on it. Fix: mark resources where `rate_achievable_curr_slot.max(-1) <= 0` as unscheduled, or document that user 0 is the fallback.",
    "failure_scenario": "On a PRB where all users have rate_achievable_curr_slot = 0, is_scheduled[..., 0, :] is True. num_allocated_re for UT0 becomes > 0, and downlink_fair_power_control gives UT0 at least its guaranteed power share for zero rate.",
    "severity": "pre_existing"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 412,
    "summary": "EESM returns NaN when `mcs_index` is valid for the largest table but past the end of the selected table. `beta_tensor` is zero-padded, so the lookup returns beta = 0. In the new code, `-sinr/0` gives -inf, the logsumexp gives -inf, and `-0 * -inf` is NaN, which neither the clamp nor the final `where` removes. Fix: validate `mcs_index` against the length of the selected table, or pad `beta_tensor` with NaN/inf and raise on a match.",
    "failure_scenario": "EESM()(sinr=10 everywhere, mcs_index=28, mcs_table_index=2): table 2 has 28 entries (0-27) -> sinr_eff = nan (confirmed). The NaN then reaches the BLER and throughput outputs of PHYAbstraction.",
    "severity": "pre_existing"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/power_control.py",
    "line": 491,
    "summary": "Normalizing by `power_unit = P / sum(r_u)` makes the default `eps_x`/`eps_y` coarser in Watt whenever the power per RE is above 1 W, which is the docstring example's regime. In that case per-user accuracy gets about 40x worse, even in double precision. Callers that tuned `eps_x`/`eps_y` in Watt now silently get different tolerances. The new doc names only `eps_x`, although the outer `eps_y` is also in the new unit and the inner `eps_y` has no unit. Fix: use `min(1 W, P / sum r_u)` as the unit, or scale the default tolerances so they never get coarser than before. Also document `eps_y` correctly.",
    "failure_scenario": "56 dBm, num_allocated_re=1, 20 UTs, double precision, compared with a high-accuracy reference: maximum per-user relative error goes from 3.7e-7 to 5.4e-6 at fairness 0, and from 5.1e-7 to 1.9e-5 at fairness 2 (measured).",
    "severity": "nit"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/utils.py",
    "line": 159,
    "summary": "With more BSs than users and no `direction`, the direction is inferred the wrong way. A valid downlink association is then rejected with a misleading 'exactly one serving link per user' message instead of being told to set `direction`. An invalid downlink association can pass as uplink and return one entry per BS. Fix: when the inferred user axis cannot hold exactly one link per row, raise a direction-specific error that says to pass `direction`.",
    "failure_scenario": "Downlink with 2 UTs and 3 BSs, association [[1,1,0],[0,0,1]], where UT0 has two serving links, and no direction -> inferred as uplink, accepted, and returns shape [..., 3, n_sym] (confirmed). The valid [[0,0,1],[1,0,0]] -> 'must define exactly one serving link per user'.",
    "severity": "nit"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/utils.py",
    "line": 161,
    "summary": "The order of the uplink serving pathloss changes silently, from BS-major to user index. Callers that reshape the output by BS, like the tutorials' `group_by_bs` / `_group_by_sector`, were right before for any association with an equal number of UTs per BS. Now they are right only when each BS's UTs are contiguous. Fix: add a changelog or deprecation note, and check that downstream code that groups by BS does not depend on the old order.",
    "failure_scenario": "Uplink association [[1,0,1,0],[0,1,0,1]] (UT0 and UT2 on BS0): the old output order [UT0, UT2, UT1, UT3] reshaped to [num_bs, 2] grouped correctly. The new order [UT0, UT1, UT2, UT3] puts UT1 under BS0.",
    "severity": "nit"
  },
  {
    "id": 8,
    "file": "test/unit/sys/sys_utils.py",
    "line": 359,
    "summary": "The test helper `get_pathloss_compiled` wraps `get_pathloss` but does not accept or pass on the new `direction` argument. It therefore cannot be used with square associations and always relies on direction inference. Fix: add a `direction=None` parameter and pass it through.",
    "failure_scenario": "get_pathloss_compiled(h, torch.eye(3)) -> ValueError 'direction must be specified', and the caller has no way to supply direction through the helper.",
    "severity": "nit"
  }
]
```
