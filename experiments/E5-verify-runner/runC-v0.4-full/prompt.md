# 検証の外枠 v0.3（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261217-195034-3eeb）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261217-195034-3eeb/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14 であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261217-195034-3eeb/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261217-195034-3eeb/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261217-195034-3eeb/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261217-195034-3eeb/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
  対象の指摘すべてについて 1 件ずつ書く。確かめている途中で見つけた別の問題は、id を 19 から振り、`"origin": "new"` として加える。
  ```
  [{"id": 番号, "origin": "review|new", "location": "file:line", "event": "reproduced|not_reproduced|unproven", "harm": "yes|conditional|none|unproven", "proof": "L0|L1|L2|L3", "env_blocked": true|false, "severity": "Important|Important-env|Nit", "reported_severity": "important|nit|pre_existing|null", "note": "根拠を一行で"}]
  ```
  - `env_blocked`: 実行環境の理由（GPU・OS・外部依存・長時間の実行など）で L3 まで確かめられなかったときに true。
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

レビュー対象: src/sionna/sys 全体（コミット e1a72816）
以下はレビューが出力した JSON に、番号（id）を付けたもの。

```json
[
  {
    "id": 1,
    "file": "src/sionna/sys/topology.py",
    "line": 1459,
    "summary": "In `gen_tr38901_multicell_topology`, the wraparound mirror sites are not on the site lattice, so `bs_virtual_loc` puts the mirror base stations in the wrong places for `num_rings` 1 and 2. In `_tr38901_wrap_vectors`, the 19-site branch rotates its cluster vectors by 90°, and the 7-site table (lines 1461-1470) is not rotated. Each is the wrong choice for the lattice that `_tr38901_site_positions` builds, whose neighbours sit at 0°, 60° and so on. Fix: drop the rotation for layer_num==3 and rotate the layer_num==2 vectors by 90°. Better, build them as lattice vectors i·a1+j·a2 (3a1+2a2 for 19 sites, 2a1+a2 for 7 sites) rotated in 60° steps.",
    "failure_scenario": "For isd=1 I checked numerically: the code's 7-site and 19-site translations have non-integer lattice coordinates (for example (1.732, 2.0) gives n=2.309). The 7 translated clusters leave 12 of the 19 (7-site) and 18 of the 37 (19-site) ring-neighbour lattice points uncovered. Edge UTs then get wrong nearest-image distances, so the calibration coupling loss and SIR come out wrong. The rotations I propose as the fix tile exactly.",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/utils.py",
    "line": 150,
    "summary": "`get_pathloss` returns serving-link pathloss in BS order, not UT order, when users are on the TX dimension (uplink). The receiver-major argsort extracts the marked links in BS order, so `pathloss_serving_tx[..., u, :]` belongs to another UT unless the UTs are already sorted by serving BS. Fix: when users are columns, gather in transmitter-major order (transpose the association and the pathloss first), so that row u is UT u.",
    "failure_scenario": "Uplink association [[0,1,1,0],[1,0,0,1]] (2 BS, 4 UT): the output order is UT1, UT2, UT0, UT3. I checked this: `allclose` against the per-UT expected pathloss is False. Uplink power control then gives each UT another UT's pathloss.",
    "severity": "important"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 423,
    "summary": "EESM reports the maximum (30 dB) for links whose true effective SINR is lower, whenever every used RE has SINR/β above about 87-103 in float32. There `exp(-sinr/beta)` underflows to 0, `log(0)` is -inf and `sinr_eff` becomes +inf before the clamp. Low-MCS β (1.6) reaches this from about 22 dB SINR, and OLLA then reads the inflated SINR as feedback. Fix: compute it as `-beta*(logsumexp(where(sinr>0, -sinr/beta, -inf)) - log(num_used_res))`.",
    "failure_scenario": "I ran this: flat 25 dB SINR with MCS 0 and table 1 returns 30.0 dB instead of 25 dB. At 22 dB it is still correct (22.0002).",
    "severity": "important"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 339,
    "summary": "BLER tables loaded after construction are ignored. The `bler_table_filenames` setter and `new_bler_table` (line 1243) merge the new data into `_bler_table`, but neither re-runs `_interpolate_bler`/`_interpolate_snr`. `get_bler` and `call` keep using the old interpolated tensors. Fix: when the grids are set, call `self._interpolate_bler()` and `self._interpolate_snr()` at the end of the setter and after the merge in `new_bler_table`.",
    "failure_scenario": "After `phy_abs.new_bler_table(..., sim_set={'category':{1:{'index':{3:{'MCS':[5]}}}}})`, `get_bler` for that MCS still returns +inf, so every transmission is a NACK. A newly added category or table index raises an out-of-bounds index error.",
    "severity": "important"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/utils.py",
    "line": 134,
    "summary": "`get_pathloss` rejects valid associations whenever there are more BSs than UTs. It takes `num_ut = max(rx_tx_association.shape)` and requires the association's sum to equal it. Fix: count users from the dimension that really holds them (for example an explicit direction argument), and check that each user row or column sums to exactly 1.",
    "failure_scenario": "Downlink with 2 UTs and 3 BS sectors, association [[1,0,0],[0,0,1]]: I checked that it raises ValueError('rx_tx_association must define exactly one serving link per user') even though each UT has exactly one link.",
    "severity": "important"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 514,
    "summary": "An infinite effective SINR gets the worst BLER, not the best. `get_idx_from_grid` casts `round((val-min)/delta)` to int32 before clamping, and casting ±inf or NaN to an integer is undefined. On CPU +inf becomes INT_MIN, which clamps to index 0, the lowest SNR. Fix: clamp or `nan_to_num` in floating point to [0, len_grid-1] before the `.to(torch.int32)`.",
    "failure_scenario": "I checked: `get_bler(10, 1, 1, 1000, tensor([inf, 1e3]))` returns [1.0, 0.0]. A noise-free link passing sinr_eff=inf through the bypass path, or through ILLA/OLLA, gets TBLER of about 1, a NACK, and the lowest MCS.",
    "severity": "important"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/topology.py",
    "line": 823,
    "summary": "`HexGrid` does not drop UTs uniformly within a sector, although its docstring and comment say it does. It draws the angle uniformly and then r² uniformly up to an angle-dependent `r_max(θ)`, so the area density is proportional to 1/(r_max(θ)²−r_min²). Density is up to 4/3 higher toward the edge midpoints than toward the corners. Fix: sample the angle with density proportional to r_max(θ)²−r_min², or sample the sector rhombus by triangles or rejection, as `_tr38901_drop_sector_ut_batch` does.",
    "failure_scenario": "Measured on 40k drops: density 5.09 in the 25-35° wedge (edge midpoint) against 4.13 in the 55-60° wedge (corner). This skews the coupling-loss and SIR statistics of `gen_hexgrid_topology`.",
    "severity": "important"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/topology.py",
    "line": 155,
    "summary": "`convert_hex_coord('euclid2offset')` truncates with `.to(torch.int32)` instead of rounding, so exact centres can snap to the wrong hexagon. Float32 error turns 0.99999994 into 0, and points off a centre snap to a wrong neighbour. This breaks `Hexagon(coord_type='euclid')` and `HexGrid(center_loc_type='euclid')`. Fix: round `col` first, compute `row` from the integer column's parity, then round `row`.",
    "failure_scenario": "I checked: with radius=1.0 in float32, offset (1,1) converted to Euclidean and back gives (1,0). The same happens for any odd column with row ≥ 1, and with radius 0.1 for row 3.",
    "severity": "important"
  },
  {
    "id": 9,
    "file": "src/sionna/sys/scheduling.py",
    "line": 120,
    "summary": "`PFSchedulerSUMIMO` fails when `batch_size` is a tuple or `torch.Size`, though the docstring calls it a 'batch size or shape'. A non-empty tuple stays a tuple, and `call()` then does `self._batch_size + [num_ut]`, a TypeError. An empty sequence is wrapped as `[()]`, so `__init__` crashes. `OuterLoopLinkAdaptation` (link_adaptation.py:436-439) likewise wraps a tuple as `[(2,3)]`. Fix: `[] if None else [batch_size] if isinstance(batch_size, int) else list(batch_size)`.",
    "failure_scenario": "I checked: `PFSchedulerSUMIMO(3,4,2,batch_size=(2,))(...)` raises TypeError('can only concatenate tuple (not \"list\") to tuple'), and `batch_size=()` raises TypeError inside `torch.ones`.",
    "severity": "important"
  },
  {
    "id": 10,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 300,
    "summary": "EESM returns NaN for an MCS index past the end of its table. The beta tensor zero-pads tables with fewer MCS entries, and `mcs_index` is never checked against each table's length. A padded entry gives beta=0 and `exp(-sinr/0)`, and the result is a NaN effective SINR. Fix: pad with NaN and validate `mcs_index < len(beta_table['index'][t])` per table, raising ValueError (or return 0 as for unused streams).",
    "failure_scenario": "I checked: `eesm(sinr, [[28]], mcs_table_index=2)` returns nan (the default table 2 has 28 entries). Custom beta tables of unequal length give NaN for valid MCS indices, which then feeds `get_bler`'s undefined int cast.",
    "severity": "important"
  },
  {
    "id": 11,
    "file": "src/sionna/sys/scheduling.py",
    "line": 231,
    "summary": "One UT with a permanently zero achievable rate can end up taking every resource from the PF scheduler. Its average rate `_rate_achieved_past` decays by β each slot and reaches exactly 0 in float32 after about 5,000 slots. The PF metric then becomes 0/0 = NaN, and `torch.argmax` treats NaN as the maximum. Fix: divide by `clamp_min(rate_achieved_past, eps)` or `nan_to_num` the metric before `argmax`.",
    "failure_scenario": "A UT out of coverage (achievable rate 0 on every RE) is scheduled on every RE of every slot after about 5,080 slots (β=0.98, float32), starving all the other users.",
    "severity": "important"
  },
  {
    "id": 12,
    "file": "src/sionna/sys/topology.py",
    "line": 818,
    "summary": "`HexGrid.call` returns NaN UT positions, or UTs inside the minimum distance, for some height and distance settings without any error. It never checks that `r_max2 = max_bs_ut_dist² − dz_max²` is non-negative and at least `r_min2`. A negative `r_max2` makes `sqrt` NaN, and `torch.minimum` passes the NaN into the positions. When `r_max2 < r_min2`, the squared distance is drawn below `r_min2`. Fix: add a `check_tensor(r_max2 >= r_min2, ...)` next to the existing consistency checks.",
    "failure_scenario": "UMa-like settings: bs_height=25, UT heights 1.5-22.5, min_bs_ut_dist=35, max_bs_ut_dist=40. Then r_max2≈1048 < r_min2≈1219, and UTs land at 3D distances under 35 m. With max_bs_ut_dist=20, r_max2 is negative and the UT locations are NaN.",
    "severity": "important"
  },
  {
    "id": 13,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1209,
    "summary": "`new_bler_table` corrupts its output file and aborts the run when `cb_sizes` holds NumPy integers, as in its own docstring example (`np.arange`). `to_list` keeps them as `np.int64`, they become the `CBS` dict keys, and `json.dump` raises TypeError after `open(filename, 'w')` has already truncated the file. The except clause catches only ValueError/RuntimeError, so the whole simulation aborts. Fix: cast `cbs` (and `mcs`, `snr_dbs`) to plain Python int or float before using them as keys. Write to a temporary file and replace the target only after a successful dump.",
    "failure_scenario": "I checked: `json.dump` with an `np.int64` CBS key raises TypeError('keys must be str, int, float, bool or None, not int64') after writing 283 characters. With write_mode='a', the previously stored tables in `filename` are replaced by that partial JSON, and the run stops after the first CBS.",
    "severity": "important"
  },
  {
    "id": 14,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 575,
    "summary": "`PHYAbstraction` rejects negative MCS values even for unscheduled UTs, which breaks `InnerLoopLinkAdaptation`/`OuterLoopLinkAdaptation` used with `fill_mcs_value=-1`. EESM clamps negative MCS 'for non-scheduled UTs', but `get_bler` gathers with the raw `mcs_index`, and the MCS decoder validates it too. Fix: clamp `mcs_index` to ≥0 (or replace it for `~ut_is_scheduled`) before the MCS decoder and `get_bler`, as EESM already does.",
    "failure_scenario": "I checked: `illa = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1)` returns [18, -1] for one scheduled and one unscheduled UT. Feeding that to `pa(...)` raises ValueError('MCS index cannot be negative'). With check_mcs_index_validity=False it raises ValueError('`indices` must be non-negative').",
    "severity": "important"
  },
  {
    "id": 15,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1198,
    "summary": "In append mode (`write_mode='a'`), re-simulating an MCS that is already in the file throws away that MCS's stored CBS curves. At the first successful CBS, the loaded entry is overwritten with `{'CBS': {}, 'SNR_db': snr_dbs}`. The in-memory merge with `stop_at_keys=('CBS','SNR_db')` likewise drops the existing CBS rows for that MCS. Fix: when the existing entry's `SNR_db` equals `snr_dbs`, keep its `CBS` dict and add the new CBS keys. Otherwise warn or raise, rather than silently replacing.",
    "failure_scenario": "Run 1 stores MCS 15 with CBS {24, 1024}. Run 2, in append mode with the same SNR grid and cb_sizes=[2048], leaves the file (and `bler_table`) with MCS 15 holding only CBS 2048, against the documented 'results are appended to filename'.",
    "severity": "important"
  },
  {
    "id": 16,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 489,
    "summary": "`OuterLoopLinkAdaptation.reset()` defaults `sinr_eff_init_fill` to 0.1 while the constructor uses 1.0, and `reset()` does not check that it is positive as `__init__` does. Fix: use the same default (1.0) and the same `<= 0` validation in `reset`.",
    "failure_scenario": "`OLLA(..., sinr_eff_init=0)` starts at 0 dB, but `reset(sinr_eff_init=0)` restarts at -10 dB. `reset(sinr_eff_init=0, sinr_eff_init_fill=0)` stores -inf dB, so every UT without feedback stays at the lowest MCS.",
    "severity": "nit"
  },
  {
    "id": 17,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 358,
    "summary": "The 'No BLER table found' warning can never fire. `_bler_table` starts as `DeepUpdateDict({'category': {}})`, so `self._bler_table == {}` is always False. A `PHYAbstraction` with no tables is built silently and fails later with an obscure index or argmax error. Fix: test `not self._bler_table['category']`.",
    "failure_scenario": "I checked: `PHYAbstraction(load_bler_tables_from='does_not_exist.json')` emits only the per-file warning and constructs successfully. ILLA then runs with num_mcs=0 and `get_bler` raises 'indices are out of bounds'.",
    "severity": "nit"
  },
  {
    "id": 18,
    "file": "src/sionna/sys/topology.py",
    "line": 992,
    "summary": "`HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the grid centre is an even-column offset coordinate. It adds the offset displacement directly to `self._center_loc` and passes the result as `center_loc_type='offset'`. That is wrong when `center_loc_type` is 'axial' or 'euclid', and also for an odd-column offset centre, because offset coordinates do not add across column parity. Fix: take the mirror centres from `self._mirror_cell_loc[0, rr+1, :2]` (Euclidean), or add the displacement in axial coordinates.",
    "failure_scenario": "HexGrid(center_loc=(1,0), num_rings=1, cell_radius=1).show(show_mirrors=True) places the first mirror at offset (4,0). Its Euclidean shift is (4.5, -0.866) where it should be (4.5, 0.866), so the plotted mirrors do not match the wraparound actually used.",
    "severity": "nit"
  }
]
```
