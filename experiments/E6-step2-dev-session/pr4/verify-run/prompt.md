# 検証の外枠 v0.4（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261218-145750-1af9）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261218-145750-1af9/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- サブエージェントを使うときは、バックグラウンド（run_in_background）にしない。並行に使うときは、1 つのメッセージで複数を前景で呼ぶ。
  （バックグラウンドのサブエージェントを使うと、最終の答えを書いた後もこのセッションが終わらないことがある。）
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が 733073785d2c54bae0e2d70ada014540d587eb03 であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-hexgrid-2d-dist/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261218-145750-1af9/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261218-145750-1af9/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261218-145750-1af9/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261218-145750-1af9/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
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
    "file": "src/sionna/phy/channel/utils.py",
    "line": 1147,
    "summary": "drop_uts_in_sector can place UTs outside the hexagonal cell and raises no error. Nothing checks that min_bs_ut_dist <= isd/2 before r_min2 goes to _sample_hexagon_half_sector, whose docstring requires r_min2 <= apothem**2. HexGrid.call has this check, but this path through generate_uts_topology and gen_single_sector_topology(_interferers) does not. Fix: add check_tensor(r_min2 <= r**2, ...) before sampling, as HexGrid does.",
    "failure_scenario": "drop_uts_in_sector(2, 2000, 60.0, 100.0): the cell radius is 57.7 m, but I ran it and the largest UT distance was 59.9993 m. UTs land outside the cell and no exception is raised.",
    "severity": "pre_existing"
  },
  {
    "id": 2,
    "file": "src/sionna/phy/channel/utils.py",
    "line": 1139,
    "summary": "This PR now documents the set_3gpp_scenario_parameters min_bs_ut_dist output as a 2D distance. drop_uts_in_sector still treats the same parameter as a 3D distance when bs_height or ut_height is given: it forces d_min >= |dz| and subtracts dz**2. Feeding the documented 2D default into the public drop_uts_in_sector with heights silently shrinks the 2D minimum. Fix: make drop_uts_in_sector use the 2D meaning too (drop the height terms), or state clearly in its docstring that it is a 3D distance.",
    "failure_scenario": "UMa: min_bs_ut_dist=35 from set_3gpp_scenario_parameters, then drop_uts_in_sector(..., bs_height=25, ut_height=1.5). The real 2D minimum becomes sqrt(35^2-23.5^2) ≈ 25.9 m instead of the 35 m (2D) the new docs promise.",
    "severity": "pre_existing"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/topology.py",
    "line": 805,
    "summary": "The rewritten docstring promises a 'half the inter-site distance' ValueError when min_bs_ut_dist is too large. When max_bs_ut_dist is None and min_bs_ut_dist exceeds cell_radius, the min<=max check runs first and blames max_bs_ut_dist, which the caller never set. Fix: run the isd/2 check before the min<=max check, or say in the message that max_bs_ut_dist defaulted to cell_radius.",
    "failure_scenario": "HexGrid(isd=50, cell_height=25)(1, 5, 30.0): I ran this and got 'ValueError: min_bs_ut_dist must not exceed max_bs_ut_dist', not the documented half-ISD error.",
    "severity": "pre_existing"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/topology.py",
    "line": 812,
    "summary": "This changes the meaning of the public HexGrid.call and gen_hexgrid_topology min_bs_ut_dist/max_bs_ut_dist from 3D (v2.1.0 and upstream Sionna) to 2D, with no warning or changelog. Some calls that used to work now raise ValueError, and existing max_bs_ut_dist values silently give wider drops. Fix: note the change in the PR description and release notes, or add a one-release warning when heights differ.",
    "failure_scenario": "HexGrid(isd=50, cell_height=25)(1, 5, 27.0, min_ut_height=1.5, max_ut_height=1.5) passed the old check (27^2-23.5^2=177 <= 625) but now raises 'cannot be larger than half the inter-site distance'. A UMa caller with max_bs_ut_dist=80 used to get a 2D radius of about 76.5 m and now gets 80 m.",
    "severity": "nit"
  },
  {
    "id": 5,
    "file": "src/sionna/phy/channel/utils.py",
    "line": 1755,
    "summary": "The parameter docs are now inconsistent. set_3gpp_scenario_parameters and gen_hexgrid_topology say min_bs_ut_dist is 2D, but gen_single_sector_topology (1755), gen_single_sector_topology_interferers (1970), generate_uts_topology (1486) and drop_uts_in_sector (1106) still say only 'Minimum BS-UT distance [m]'. These functions take the same value. Fix: update these docstrings to say 2D (or 3D for drop_uts_in_sector with heights).",
    "failure_scenario": "A user reading gen_single_sector_topology cannot tell whether min_bs_ut_dist is 2D or 3D. The sibling helper's docs now explicitly say 2D, while drop_uts_in_sector treats it as 3D.",
    "severity": "nit"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/topology.py",
    "line": 1156,
    "summary": "The new min_bs_ut_dist docstring lists defaults only for UMi (10 m) and UMa (35 m), citing Table 7.2-1 and TR 36.873. gen_hexgrid_topology also accepts scenario='rma', whose 35 m default comes from Table 7.2-3. The rewritten sentence in set_3gpp_scenario_parameters (utils.py:1208) has the same gap. Fix: add the RMa default and its table (7.2-3).",
    "failure_scenario": "With scenario='rma' and min_bs_ut_dist=None, the documented default does not cover the scenario, so the user cannot tell from the docs which value or 2D/3D meaning applies.",
    "severity": "nit"
  },
  {
    "id": 7,
    "file": "test/unit/sys/test_topology.py",
    "line": 364,
    "summary": "The rewrite drops test coverage. Nothing tests gen_hexgrid_topology's max_bs_ut_dist path any more (tensor conversion at topology.py:1287-1288 and .item() at 1350). The old check that UT heights actually span [min_ut_height, max_ut_height] is gone, and 'rma' and the calibration scenarios are not parametrized. Fix: add max_bs_ut_dist to the gen_hexgrid_topology test, keep a spread assertion, and add 'rma' (35.0).",
    "failure_scenario": "A regression in gen_hexgrid_topology's max_bs_ut_dist handling, or UT heights collapsing to min_ut_height, would still pass the whole suite.",
    "severity": "nit"
  },
  {
    "id": 8,
    "file": "doc/source/phy/phy.bib",
    "line": 427,
    "summary": "The new TR36873V1270 entry has no url field, unlike the neighboring 3GPP TR entries (TR38901V160100 and TR38901V1920), so the rendered reference has no link. Fix: add a url to the TR 36.873 V12.7.0 document (3GPP or ETSI).",
    "failure_scenario": "On the phy references page, the TR 36.873 citation shows without a link while the other 3GPP TRs have one.",
    "severity": "nit"
  }
]
```
