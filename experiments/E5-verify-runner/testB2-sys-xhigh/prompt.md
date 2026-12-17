# 検証の外枠 v0.3（slop-verify、claude -p 用）

この外枠と、下の「検証基準」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。
確かめている途中で気づいた別の問題は、検証基準の「書き方」に従って扱います。

## この作業場所について

- カレントディレクトリ（D:/Workspace/tmp/slop-verify-20261217-113021-d593）は、検証のために作った一時的な写し（git worktree、detached HEAD）です。
- リポジトリの CLAUDE.md にある開発の手順（worktree の作成、`/code-review`、commit、PR の作成など）は、この作業には適用しません。
  CLAUDE.md は、コードの規約を知るための資料としてだけ読んでください。

## 守ること（独立性）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この作業場所の外のファイルを読まない。ほかの clone や worktree、~/.claude 以下、ほかのフォルダも読まない（下の Python 環境を使うことは除く）。
- GitHub への投稿、commit、push をしない。

## 実行の安全

- 追跡されているファイル（src/ など）は変更しない。パッチや差し替えは、スクリプトの中（monkeypatch など）か D:/Workspace/tmp/slop-verify-20261217-113021-d593/slop-exp/ の下のコピーで行う。
- `ext/sionna-rt`（submodule）は変更しない。
- パッケージを追加で入れない（pip install、uv add、uv sync をしない）。足りないものがあれば、実行できない理由（実行環境）として書く。
- 乱数を使う実験は seed を固定する。モンテカルロで比べるときは、試行回数とばらつき（標準誤差など）を書き、差がばらつきより大きいことを示す。

## 作業環境

- 最初に `git rev-parse HEAD` が e0e5030c9bff2d0a1f6ea73adb020b2336621338 であることを確かめる。
- Python: D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe。PYTHONPATH に D:/Workspace/tmp/slop-verify-20261217-113021-d593/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:/Workspace/tmp/slop-verify-20261217-113021-d593/slop-exp/ に置く。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、
  証明にもとづく重要度（Important / Important（実害未証明・実行環境）/ Nit）とその根拠、報告された重要度との差

## 出力

- D:/Workspace/tmp/slop-verify-20261217-113021-d593/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:/Workspace/tmp/slop-verify-20261217-113021-d593/slop-exp/verdicts.json に、次の形の JSON 配列を書く。
  対象の指摘すべてについて 1 件ずつ書く。確かめている途中で見つけた別の問題は、id を 25 から振り、`"origin": "new"` として加える。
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

レビュー対象: 直前の /code-review が見た範囲（このコミットは、レビュー終了時の作業ツリーを写したもの）
以下はレビューが出力した JSON に、番号（id）を付けたもの。

```json
[
  {
    "id": 1,
    "file": "src/sionna/sys/topology.py",
    "line": 1459,
    "summary": "`gen_tr38901_multicell_topology` produces wrong wraparound virtual BS locations for both `num_rings=1` and `num_rings=2` (2 is the default). `_tr38901_site_positions` puts neighbouring sites at 0°/60°. The 19-site `cluster` table already fits that lattice, but the code rotates it by 90°. The 7-site table is the one that needs the rotation, and it is used unrotated. Fix: apply `stack([-v[:,1], v[:,0]])` in the `layer_num == 2` branch, use the `layer_num == 3` cluster unrotated, and add a test that `site_positions + wrap_vectors` land on the site lattice.",
    "failure_scenario": "isd=1, num_rings=2: wrap vector cluster[0]=(0.5√3,7.5)R is the lattice point -2·a1+5·a2. After rotation it becomes (-7.5,0.5√3)R, which solves to n=0.577, not a lattice point. All 6 vectors are off-lattice in both branches. So `site_images` are not real mirror sites, the argmin picks wrong or nonexistent images, and `bs_virtual_loc` and all wraparound pathloss/interference are wrong for edge UTs.",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/utils.py",
    "line": 146,
    "summary": "In uplink, `get_pathloss` returns `pathloss_serving_tx` in BS order, not UT order. The marked links are ordered by flattened `[num_rx, num_tx]` index, which is BS-major when rx=BS and tx=UT. Fix: when users are on the tx axis, order the selected links by the tx index (flatten the transposed association), or gather per user via argmax over the BS axis.",
    "failure_scenario": "Uplink association [[0,1],[1,0]] (UT0→BS1, UT1→BS0). The flat indices of the marked links are 1 (BS0,UT1) and 2 (BS1,UT0). So output[0] is UT1's pathloss and output[1] is UT0's. Open-loop power control then gives each UT the other's pathloss.",
    "severity": "important"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/topology.py",
    "line": 155,
    "summary": "`convert_hex_coord(..., 'euclid2offset')` truncates with `.to(torch.int32)` instead of rounding. Exact hexagon centers computed in float32 can land on the neighbouring cell. This affects `Hexagon(coord_type='euclid')`, `euclid2axial` and `HexGrid(center_loc_type='euclid')`. Fix: round `col` before taking its parity, compute `row` from the rounded col, and round `row` before casting.",
    "failure_scenario": "radius=0.7, offset (1,3): offset2euclid then euclid2offset in float32 gives row=2.9999998, which truncates to 2. The hexagon snaps to (1,2) instead of (1,3). In a simulation, 84 of 6×169 exact centers failed the round-trip across the radii tried.",
    "severity": "important"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1243,
    "summary": "BLER tables that `new_bler_table` merges in, or that are loaded later through the `bler_table_filenames` setter (lines 339-366), are never re-interpolated. `get_bler` and link adaptation keep using the stale `_bler_table_interp`. Only the SNR/CBS/BLER grid setters call `_interpolate_bler` or `_interpolate_snr`. Fix: after merging in `new_bler_table` and at the end of the `bler_table_filenames` setter, call `_interpolate_bler()` and `_interpolate_snr()` when the grids exist.",
    "failure_scenario": "`PHYAbstraction(load_bler_tables_from='')` followed by `new_bler_table(...)` leaves the interp tensor empty, so a later call crashes on gather. With the default tables, a newly simulated MCS still reads +inf BLER, which gives a deterministic NACK, and ILLA/OLLA never select it.",
    "severity": "important"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/scheduling.py",
    "line": 120,
    "summary": "`PFSchedulerSUMIMO` crashes for `batch_size` passed as a tuple or `torch.Size`. A non-empty tuple is kept as a tuple, so `self._batch_size + [self._num_ut]` in `call` raises TypeError. An empty tuple becomes `[()]`, and a numpy or 0-d tensor scalar fails on `len()`. `OuterLoopLinkAdaptation` (link_adaptation.py 436-439) has the same problem: it wraps a tuple as `[(2,3)]`, and `torch.full` then fails. Fix: normalize with `[int(batch_size)]` for scalars and `list(batch_size)` for sequences.",
    "failure_scenario": "`PFSchedulerSUMIMO(4, 52, 14, batch_size=x.shape[:2])` builds fine, but every call raises `TypeError: can only concatenate tuple (not \"list\") to tuple`. `OuterLoopLinkAdaptation(phy, 4, batch_size=(2,3))` raises in `__init__`.",
    "severity": "important"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/topology.py",
    "line": 788,
    "summary": "`HexGrid.call` never checks that `r_max2 >= r_min2 >= 0`. When the max BS-UT vertical gap is large, UTs are placed closer than `min_bs_ut_dist`, or `sqrt` of a negative value gives NaN locations. The existing check only compares `min_bs_ut_dist <= max_bs_ut_dist`, but `r_max2` subtracts the max z-gap while `r_min2` subtracts the min z-gap. Fix: validate `r_max2 >= r_min2` (and `r_max2 > 0`) with a clear error, or clamp consistently.",
    "failure_scenario": "cell_height=25, UT heights 1.5–22.5 m, min=35, max=40 gives r_min2=1218.75 and r_max2=1047.75. `distance2` is then drawn from (1047.75, 1218.75], so every UT breaks the 35 m minimum. With max_bs_ut_dist < 23.5, `sqrt(r_max2)` is NaN and all UT locations become NaN.",
    "severity": "important"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1205,
    "summary": "`new_bler_table` with a `filename` crashes mid-write when `cb_sizes` is a numpy array, as in the docstring example `np.arange(24, 8448, 1000)`. `to_list` keeps `np.int64` elements, they become dict keys, and `json.dump` raises TypeError. The `except (ValueError, RuntimeError)` does not catch it. The file was already opened with 'w', so it is left truncated, and in `write_mode='a'` the previously stored tables are lost. Fix: cast `cbs = int(cbs)` (and the SNRs to float), and write to a temp file then rename.",
    "failure_scenario": "`new_bler_table(np.linspace(-5,25,5), np.arange(24,8448,1000), sim_set, filename='t.json', write_mode='a')` raises `TypeError: keys must be str, int, ... not int64` and leaves t.json as invalid partial JSON.",
    "severity": "important"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 489,
    "summary": "`OuterLoopLinkAdaptation.reset()` defaults `sinr_eff_init_fill` to 0.1 (-10 dB), but the constructor defaults to 1.0 (0 dB). Unlike `__init__`, `reset` also does not reject non-positive values. Fix: default to 1.0 and apply the same `sinr_eff_init_fill > 0` check in `reset`.",
    "failure_scenario": "`olla.reset(sinr_eff_init=0.)` silently starts users 10 dB lower than a fresh object, which picks lower MCS. `olla.reset(sinr_eff_init_fill=0)` sets `sinr_eff_db_last=-inf`, so `db_to_lin` gives 0 and every user gets the lowest MCS until SINR feedback arrives.",
    "severity": "important"
  },
  {
    "id": 9,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 514,
    "summary": "`get_idx_from_grid` casts to int32 before it clamps. A +inf or NaN SINR becomes INT_MIN on CPU and is clamped to index 0, the -5 dB grid point. A perfect link is then reported with BLER≈1. Fix: clamp (and `nan_to_num`) in floating point before the cast, e.g. `torch.clamp(torch.round(x), 0, len_grid-1).to(torch.int32)`.",
    "failure_scenario": "PHYAbstraction is called with `sinr_eff=torch.tensor([float('inf')])` (noise-free link). lin_to_db gives inf, the cast gives -2147483648, and the clamp gives 0. The lookup uses the -5 dB BLER, so the result is a NACK with high probability, and ILLA picks the lowest MCS.",
    "severity": "important"
  },
  {
    "id": 10,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 275,
    "summary": "Any `TransportBlockNR` subclass is routed to `transport_block_fun.transport_block_size`, which bypasses the subclass's overridden `call`. A custom CB segmentation passed as a TransportBlockNR subclass is silently ignored. Fix: use the bound method only when `type(transport_block_fun) is TransportBlockNR` (or when `call` is not overridden); otherwise use the `(cb_size, num_cb)` fallback.",
    "failure_scenario": "`class MyTB(TransportBlockNR): def call(...): return custom_cb, custom_num_cb`. `PHYAbstraction(transport_block_fun=MyTB())` still computes cb_size/num_cb with the 3GPP routine, so the BLER/TBLER lookups use the wrong code block size.",
    "severity": "important"
  },
  {
    "id": 11,
    "file": "src/sionna/sys/utils.py",
    "line": 134,
    "summary": "`get_pathloss` validates the association with `num_ut = max(shape)` and a total-sum check. It rejects valid layouts that have more BSs than UTs and accepts invalid ones, where one UT has two links and another has none. Fix: take the user axis from the direction, or check that every user row or column sums to exactly 1.",
    "failure_scenario": "Downlink with 3 BSs and 2 UTs, association [[1,0,0],[0,1,0]]: max(shape)=3 but sum=2, so a ValueError is raised for a valid input. Association [[1,1],[0,0]] (sum=2=max) passes, and UT1's output row is silently UT0's second link.",
    "severity": "important"
  },
  {
    "id": 12,
    "file": "src/sionna/sys/topology.py",
    "line": 823,
    "summary": "`HexGrid.call` does not drop UTs uniformly over each sector, although the docstring says it does. The angle `alpha_half` is uniform and then r² is uniform up to `r_max(α)=isd/(2cosα)`, so the area density is ∝1/(r_max(α)²−r_min²). Fix: sample uniformly over the sector polygon, for example by area-weighted triangle sampling as in `_tr38901_drop_sector_ut_batch`, or use rejection sampling.",
    "failure_scenario": "With r_min≈0, UT density along the edge normals (α=0) is about 4/3 of the density toward the hexagon corners (α=±30°). This biases coupling-loss and SINR statistics compared with a truly uniform 3GPP drop.",
    "severity": "important"
  },
  {
    "id": 13,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 817,
    "summary": "Building `PHYAbstraction` crashes when a loaded BLER table has a single CBS for some MCS, instead of warning and skipping. `griddata` raises a Qhull error (a RuntimeError subclass) for the collinear (BLER, CBS) points, and `_interpolate_snr` only catches ValueError. The BLER path for the same table raises ValueError and is skipped. Fix: catch `(ValueError, RuntimeError)` here, or skip MCS entries with fewer than 2 CBS values.",
    "failure_scenario": "Running `new_bler_table(snr, [1024], sim_set, filename='t.json')` and then `PHYAbstraction(load_bler_tables_from='t.json')` raises QhullError ('initial simplex is flat') from the constructor.",
    "severity": "important"
  },
  {
    "id": 14,
    "file": "src/sionna/sys/topology.py",
    "line": 632,
    "summary": "Changing `cell_radius` or `isd` (line 649) on a `HexGrid` built with `center_loc_type='euclid'` moves the whole grid, while `center_loc` still reports the old center. The setters only rescale each existing `Hexagon`, and that recomputes Euclidean centers from offset coordinates that were snapped with the old radius. They do not rebuild the grid from the requested Euclidean center. Fix: in both setters, call `_compute_grid()` (then refresh the mirror cells) instead of only updating the radii.",
    "failure_scenario": "`HexGrid(num_rings=1, cell_radius=10, center_loc=(30.,0.), center_loc_type='euclid')` puts cell 0 at (30,0). After `grid.cell_radius = 20`, cell 0 is at (60,0) while `grid.center_loc` is still (30,0). A fresh grid with the same arguments and radius 20 puts it at (30,17.3), so cell_loc, mirror cells and wraparound distances all differ.",
    "severity": "important"
  },
  {
    "id": 15,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1133,
    "summary": "`new_bler_table` creates an empty `{'MCS': {}}` placeholder for each table index (and `{'index': {}}` per category) before any simulation succeeds. These placeholders are kept, merged into `self._bler_table`, and saved to the JSON file. `_get_batch_size_interp_mat` then calls `max()` on the empty key list. Fix: drop empty placeholders before merging and dumping, or skip empty dicts in `_get_batch_size_interp_mat`.",
    "failure_scenario": "Take sim_set `{0: {'index': {2: {'MCS': [99]}, 1: {'MCS': [10]}}}}`. MCS 99 fails decoding and is skipped, so table 2 stays `{'MCS': {}}`. MCS 10 succeeds and writes the file including that placeholder. `PHYAbstraction(load_bler_tables_from=file)` then raises `ValueError: max() arg is an empty sequence`. Setting any grid property on the original object crashes the same way.",
    "severity": "important"
  },
  {
    "id": 16,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 575,
    "summary": "The docs promise that `get_bler` returns `inf` for any (category, table, MCS) combination without BLER data. That holds only inside the padded extent of `_bler_table_interp`. Combinations beyond the largest loaded category, table or MCS fail the bounds check in `flatten_multi_index` and raise ValueError. Fix: before gathering, mask out-of-extent indices and return inf for them, or pad the tensor to the full category/table/MCS range of the MCS decoder.",
    "failure_scenario": "`PHYAbstraction(load_bler_tables_from=[PUSCH_table1.json])` gives an interp shape of [1,1,28,...]. A PDSCH user (`mcs_category=1`), table 2, or MCS 28 then raises '`indices` are out of bounds for `shape`' instead of returning an inf BLER and a NACK. ILLA called with `mcs_category=1` crashes the same way.",
    "severity": "important"
  },
  {
    "id": 17,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 733,
    "summary": "`_interpolate_bler` passes the CBS keys in dict insertion order and `SNR_db` as stored to `RectBivariateSpline`, which requires strictly increasing coordinates. Tables that `new_bler_table` writes in the user's `cb_sizes`/`snr_dbs` order fail interpolation and are dropped with a warning (BLER=inf). Fix: sort CBS and SNR, permuting the BLER rows and columns to match, before calling `self._bler_interp_fun`.",
    "failure_scenario": "`new_bler_table(snr_dbs=[20,10,0], cb_sizes=[1024,24], sim_set, filename='t.json')` followed by `PHYAbstraction(load_bler_tables_from='t.json')`: every MCS fails with 'x must be strictly increasing'. All BLERs stay inf, so every transmission is NACKed and ILLA falls back to the lowest-MCS path.",
    "severity": "important"
  },
  {
    "id": 18,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 300,
    "summary": "`EESM` zero-pads `beta_tensor` for tables shorter than the longest one, and `mcs_index` is never range-checked. A padded entry gives beta=0, so `-sinr/0` produces a NaN effective SINR, and NaN passes through `torch.clamp`. Fix: validate `mcs_index < len(table)` for each table, or pad with NaN and raise.",
    "failure_scenario": "`eesm(sinr, mcs_index=28, mcs_table_index=2)`: the default table 2 has 28 entries, so beta=0, exp(-inf)=0, log(0)=-inf, and -0*-inf=NaN. The returned `sinr_eff` is NaN. ILLA also produces this internally for every table-2 user at the MCS-28 candidate.",
    "severity": "nit"
  },
  {
    "id": 19,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 358,
    "summary": "The 'No BLER table found' warning can never fire, because `_bler_table` is initialized to `{'category': {}}` and so never equals `{}`. When no table loads, construction succeeds with empty interpolation tensors, and the first call fails with an opaque index error. Fix: test `not self._bler_table['category']`.",
    "failure_scenario": "`PHYAbstraction(load_bler_tables_from='missing.json')` emits only a per-file warning. Then `phy_abs(mcs, sinr_eff=..., num_allocated_re=...)` crashes in gather on a [0,0,0,...] tensor instead of reporting that no BLER table was found.",
    "severity": "nit"
  },
  {
    "id": 20,
    "file": "src/sionna/sys/topology.py",
    "line": 992,
    "summary": "`HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the center is offset (0,0). It adds the offset displacement directly to `center_loc`, then labels the sum as `'offset'` whatever `center_loc_type` is. Offset coordinates are not additive for odd columns. Fix: compute mirror centers in axial coordinates, or as Euclidean `cell_loc[0] + _mirror_displacements_euclid`, and pass `center_loc_type` to match.",
    "failure_scenario": "With offset center (1,0) and num_rings=1, the plot puts a mirror at offset (4,0), but the true mirror center is axial (1,0)+(3,-1)=(4,-1), which is offset (4,1). With a euclid center such as (30.0,0.0), the float sum is cast to int32 offset coordinates, giving an unrelated position.",
    "severity": "nit"
  },
  {
    "id": 21,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 869,
    "summary": "`validate_bler_table` requires each MCS entry to have exactly the keys `{'CBS','SNR_db'}`. The `bler_table` property documents an `'EbN0_db'` entry, so a table that follows the docs is rejected at load time. Fix: allow, and ignore, the optional `EbN0_db` key, or remove it from the docs.",
    "failure_scenario": "A user JSON with `{'CBS':..., 'SNR_db':..., 'EbN0_db':...}` per MCS, as documented, makes `PHYAbstraction(load_bler_tables_from=...)` raise `ValueError: Keys must be ['CBS', 'SNR_db']`.",
    "severity": "nit"
  },
  {
    "id": 22,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1082,
    "summary": "`new_bler_table(filename_log=...)` configures logging with `logging.basicConfig(filename=..., filemode='w', level=INFO)`, which does nothing once the root logger has handlers. When it does apply, it changes logging for the whole process. Fix: attach a dedicated `FileHandler` to a module logger for the duration of the call and remove it afterwards.",
    "failure_scenario": "Calling `new_bler_table(..., filename_log='a.log')` and then `new_bler_table(..., filename_log='b.log')` creates no b.log, and the second run's messages go to a.log. In an app that already configured logging, no log file is written at all.",
    "severity": "nit"
  },
  {
    "id": 23,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 193,
    "summary": "`InnerLoopLinkAdaptation` accepts `sinr` together with `num_allocated_re` (the XOR check passes when `sinr_eff` is None). `is_scheduled_in_slot` then raises 'Exactly one of sinr or num_allocated_re', which names arguments the user did not misuse. Fix: in `call`, reject `num_allocated_re`/`sinr_eff` when `sinr` is given, with a clear message, or pass only `sinr` to `is_scheduled_in_slot`.",
    "failure_scenario": "`illa(sinr=sinr, num_allocated_re=n)` raises `ValueError: Exactly one of 'sinr' or 'num_allocated_re' is required as input` from utils.py, although ILLA's own validation accepted the input.",
    "severity": "nit"
  },
  {
    "id": 24,
    "file": "src/sionna/sys/topology.py",
    "line": 877,
    "summary": "`HexGrid` documents `wraparound_dist` as the distance 'in the X-Y plane', but the code takes the 3D norm of UT positions (with height) minus mirror cell positions (with `cell_height`). Fix: either take the norm over `[..., :2]`, or change the docstring to say 3D distance.",
    "failure_scenario": "cell_height=25, UT at height 1.5 and 10 m horizontally from the BS: the returned `wraparound_dist` is 25.5 m, not the documented 10 m. Callers that treat it as a 2D distance and add the height difference again double-count the height.",
    "severity": "nit"
  }
]
```
