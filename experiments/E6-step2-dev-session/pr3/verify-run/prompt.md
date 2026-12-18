# 検証の外枠 v0.4（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261218-043110-3e3e）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- サブエージェントを使うときは、バックグラウンド（run_in_background）にしない。並行に使うときは、1 つのメッセージで複数を前景で呼ぶ。
  （バックグラウンドのサブエージェントを使うと、最終の答えを書いた後もこのセッションが終わらないことがある。）
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が 25773cff5542497273c95e0cafafe374533105f5 であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-topology/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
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
    "file": "src/sionna/sys/topology.py",
    "line": 904,
    "summary": "With `torch.set_default_dtype(torch.float64)`, a single-precision HexGrid now returns float64 `ut_loc` and `wraparound_dist`, while `mirror_cell_per_ut_loc` stays float32. `sign = torch.where(cond, -1.0, 1.0)` takes the global default dtype, and `sign * alpha_abs` and the later `torch.cat` promote the whole UT drop to float64. `gen_hexgrid_topology` therefore returns mixed dtypes (float64 ut_loc, float32 bs_loc and bs_virtual_loc). Fix: build the sign in `self.dtype`, e.g. `torch.where(cond, -torch.ones_like(alpha_abs), torch.ones_like(alpha_abs))` or `2.0 * (u < 0.5).to(self.dtype) - 1.0`.",
    "failure_scenario": "torch.set_default_dtype(torch.float64); HexGrid(isd=200, num_rings=1, precision='single')(2, 3, 10.0) → ut_loc float64, mirror float32, wrap float64. HEAD returns float32 for all three (measured).",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/topology.py",
    "line": 847,
    "summary": "`gen_hexgrid_topology` places UMa UTs closer than the 3GPP minimum 2D distance of 35 m, down to about 26 m. HexGrid treats `min_bs_ut_dist` as a 3D distance (`r_min2 = clamp(min_bs_ut_dist**2 - dist_z2, 0)`), but `gen_hexgrid_topology` (line 1404) passes the Table 7.8-1 defaults, which are 2D distances, as `set_3gpp_scenario_parameters` says. The PR rewrites this block and now documents the 3D meaning, so the mismatch stays. Fix: give `gen_hexgrid_topology` a 2D minimum (for example a flag on `HexGrid.call`), or document clearly that its defaults become 3D minima.",
    "failure_scenario": "gen_hexgrid_topology(batch_size=20, num_rings=1, num_ut_per_sector=50, scenario='uma') → smallest 2D UT-BS distance 25.98 m, and 0.8% of UTs are under 35 m 2D. TR 38.901 Table 7.8-1 requires at least 35 m 2D.",
    "severity": "pre_existing"
  },
  {
    "id": 3,
    "file": "src/sionna/phy/channel/utils.py",
    "line": 1073,
    "summary": "`drop_uts_in_sector`, which `generate_uts_topology(drop_area='sector')` uses, still drops UTs non-uniformly by area. It has the same uniform-angle sampler that this PR replaces in HexGrid: alpha uniform in [-pi/6, pi/6], then r^2 uniform up to `(r / cos(alpha))**2`, so the sector corners get too few UTs. Its docstring still claims 'uniformly at random within a sector'. Fix: apply the same area-weighted alpha draw here (closed form `alpha = atan(u * tan(pi/6) ...)` when r_min = 0, or the same inversion with r_min).",
    "failure_scenario": "drop_uts_in_sector(200, 1000, 0.0, 2.0, precision='double') → 49.97% of UTs within 15 degrees of an edge normal. Uniform by area needs tan(15°)/tan(30°) = 46.4% (measured).",
    "severity": "pre_existing"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/topology.py",
    "line": 1071,
    "summary": "`HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the center is offset (0,0). It adds the offset mirror displacements to `_center_loc` and always passes `center_loc_type='offset'`. Offset coordinates do not add for odd columns, and axial or Euclidean centers get read as offset indices. Fix: build each mirror grid from the Euclidean center `self._grid[0].coord_euclid + self._mirror_displacements_euclid[rr+1]` with `center_loc_type='euclid'`.",
    "failure_scenario": "HexGrid(num_rings=1, cell_radius=10, center_loc=(1,0)).show(show_mirrors=True) → 4 of the 6 mirror grids are drawn 17.3 m off their real `mirror_cell_loc`. With center_loc=(30.0,0.0) and center_loc_type='euclid', all mirrors are 420 m off.",
    "severity": "pre_existing"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/topology.py",
    "line": 785,
    "summary": "A negative `min_bs_ut_dist` is accepted without error and acts like the same positive distance. `HexGrid.call` only checks `min_bs_ut_dist <= max_bs_ut_dist`, and both the new check at line 820 and `r_min2` at line 847 use `min_bs_ut_dist**2`. Fix: add `check_tensor(min_bs_ut_dist >= 0, ...)`, or use `clamp(min_bs_ut_dist, min=0)` before squaring.",
    "failure_scenario": "grid(1, 10, -30.0) with cell_height=0 → no error, and every UT is at least 30 m from its BS instead of having no minimum.",
    "severity": "pre_existing"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/topology.py",
    "line": 881,
    "summary": "UT drops are now several times slower at small and medium sizes. The bisection always runs 50 iterations, each with tan, compare and two `where` calls over the whole [B, cells, 3, U] tensor, which is about 400 extra kernel launches per call. Fix: use the closed form `alpha = atan(area_target / apothem2)` when `r_min2 == 0` (the common case), use a few Newton steps otherwise (f' = apothem2/cos^2(alpha) - r_min2), or cap iterations by dtype (about 25 for float32).",
    "failure_scenario": "HexGrid(isd=200, num_rings=2), batch 64, 10 UTs per sector: CUDA goes from 3.5 ms to 23.4 ms per call, CPU from 30 ms to 139 ms (HEAD vs this change, measured).",
    "severity": "nit"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/topology.py",
    "line": 1216,
    "summary": "The public `gen_hexgrid_topology` docs still say only 'Minimum/Maximum BS-UT distance [m]'. HexGrid now documents 3D semantics and raises a new `ValueError` when `max_bs_ut_dist` is below the largest height difference. That error can also fire when the user never set `max_bs_ut_dist` (it defaults to `cell_radius`), and the message then names an argument they did not pass. Fix: update the `gen_hexgrid_topology` docstring (3D, and the ValueError when cell_radius or max_bs_ut_dist is below the BS-UT height gap), and make the message cover the default case.",
    "failure_scenario": "gen_hexgrid_topology(scenario='uma', isd=40, ...) without max_bs_ut_dist → ValueError 'max_bs_ut_dist cannot be smaller than the largest height difference', with nothing in the public docs about it.",
    "severity": "nit"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/topology.py",
    "line": 701,
    "summary": "Changing `cell_radius` or `isd` now replaces every `Hexagon` in `grid.grid` instead of updating its radius in place. Code that kept a reference to `grid.grid[k]` keeps the old radius and coordinates without any warning. For `center_loc_type='euclid'` the grid can also jump to a different center hexagon, and only the private `_update_grid` docstring says so. Fix: mention in the `cell_radius`/`isd` property docs that the grid is rebuilt (and re-snapped for Euclidean centers), or update existing Hexagon objects where the offset coordinates do not change.",
    "failure_scenario": "h = grid.grid[3]; grid.cell_radius = 20 → h.radius is still 10 and h.coord_euclid still shows the old position, while grid.grid[3] is a new object.",
    "severity": "nit"
  }
]
```
