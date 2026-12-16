# /code-review xhigh src/sionna/sys の指摘（ベースライン記録）

- 対象: `/code-review xhigh src/sionna/sys`（このセッション `verify_2` からバックグラウンドで実行、agentId `acdb6e9b65f842365`）
- 実行時の HEAD: `0fd21f8`（main）
- 出典: レビューのサブエージェントの最終出力（`%USERPROFILE%\.claude\projects\D--Workspace-tmp-sionna-e2-base\8c200ce0-4f45-4705-a8e7-fd81683a1803\subagents\agent-acdb6e9b65f842365.jsonl` の 501 行目（0 始まりで 500 行目）の assistant テキスト）。下の各項目の文面はそこからそのまま転記した。
- ReportFindings: 呼ばれていない。レビューへの指示に「Do not call the ReportFindings tool even if it is available - this review's output contract is the JSON block above.」とあり、出力は JSON ブロックだった。末尾の付録にその JSON ブロックをそのまま載せた。
- 件数: サブエージェントの最終出力は 18 件（severity `important` 15 件、`nit` 3 件）。このセッションに届いた task-notification の result には先頭の `important` 15 件だけが入っていた。以下の 1〜15 はその 15 件で、出力の順番のまま。`nit` 3 件は付録の JSON にだけある。
- `category` キー: 18 件のどれにも無い。
- 再現・検証の根拠: 独立したキーは無い。各項目の `failure_scenario` に書かれている。

## 1. `src/sionna/sys/topology.py:1459`

- 場所（file:line）: `src/sionna/sys/topology.py:1459`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
In `gen_tr38901_multicell_topology`, the wraparound mirror sites are not on the site lattice, so `bs_virtual_loc` puts the mirror base stations in the wrong places for `num_rings` 1 and 2. In `_tr38901_wrap_vectors`, the 19-site branch rotates its cluster vectors by 90°, and the 7-site table (lines 1461-1470) is not rotated. Each is the wrong choice for the lattice that `_tr38901_site_positions` builds, whose neighbours sit at 0°, 60° and so on. Fix: drop the rotation for layer_num==3 and rotate the layer_num==2 vectors by 90°. Better, build them as lattice vectors i·a1+j·a2 (3a1+2a2 for 19 sites, 2a1+a2 for 7 sites) rotated in 60° steps.
```

失敗シナリオ（failure_scenario）:

```text
For isd=1 I checked numerically: the code's 7-site and 19-site translations have non-integer lattice coordinates (for example (1.732, 2.0) gives n=2.309). The 7 translated clusters leave 12 of the 19 (7-site) and 18 of the 37 (19-site) ring-neighbour lattice points uncovered. Edge UTs then get wrong nearest-image distances, so the calibration coupling loss and SIR come out wrong. The rotations I propose as the fix tile exactly.
```

## 2. `src/sionna/sys/utils.py:150`

- 場所（file:line）: `src/sionna/sys/utils.py:150`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`get_pathloss` returns serving-link pathloss in BS order, not UT order, when users are on the TX dimension (uplink). The receiver-major argsort extracts the marked links in BS order, so `pathloss_serving_tx[..., u, :]` belongs to another UT unless the UTs are already sorted by serving BS. Fix: when users are columns, gather in transmitter-major order (transpose the association and the pathloss first), so that row u is UT u.
```

失敗シナリオ（failure_scenario）:

```text
Uplink association [[0,1,1,0],[1,0,0,1]] (2 BS, 4 UT): the output order is UT1, UT2, UT0, UT3. I checked this: `allclose` against the per-UT expected pathloss is False. Uplink power control then gives each UT another UT's pathloss.
```

## 3. `src/sionna/sys/effective_sinr.py:423`

- 場所（file:line）: `src/sionna/sys/effective_sinr.py:423`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
EESM reports the maximum (30 dB) for links whose true effective SINR is lower, whenever every used RE has SINR/β above about 87-103 in float32. There `exp(-sinr/beta)` underflows to 0, `log(0)` is -inf and `sinr_eff` becomes +inf before the clamp. Low-MCS β (1.6) reaches this from about 22 dB SINR, and OLLA then reads the inflated SINR as feedback. Fix: compute it as `-beta*(logsumexp(where(sinr>0, -sinr/beta, -inf)) - log(num_used_res))`.
```

失敗シナリオ（failure_scenario）:

```text
I ran this: flat 25 dB SINR with MCS 0 and table 1 returns 30.0 dB instead of 25 dB. At 22 dB it is still correct (22.0002).
```

## 4. `src/sionna/sys/phy_abstraction.py:339`

- 場所（file:line）: `src/sionna/sys/phy_abstraction.py:339`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
BLER tables loaded after construction are ignored. The `bler_table_filenames` setter and `new_bler_table` (line 1243) merge the new data into `_bler_table`, but neither re-runs `_interpolate_bler`/`_interpolate_snr`. `get_bler` and `call` keep using the old interpolated tensors. Fix: when the grids are set, call `self._interpolate_bler()` and `self._interpolate_snr()` at the end of the setter and after the merge in `new_bler_table`.
```

失敗シナリオ（failure_scenario）:

```text
After `phy_abs.new_bler_table(..., sim_set={'category':{1:{'index':{3:{'MCS':[5]}}}}})`, `get_bler` for that MCS still returns +inf, so every transmission is a NACK. A newly added category or table index raises an out-of-bounds index error.
```

## 5. `src/sionna/sys/utils.py:134`

- 場所（file:line）: `src/sionna/sys/utils.py:134`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`get_pathloss` rejects valid associations whenever there are more BSs than UTs. It takes `num_ut = max(rx_tx_association.shape)` and requires the association's sum to equal it. Fix: count users from the dimension that really holds them (for example an explicit direction argument), and check that each user row or column sums to exactly 1.
```

失敗シナリオ（failure_scenario）:

```text
Downlink with 2 UTs and 3 BS sectors, association [[1,0,0],[0,0,1]]: I checked that it raises ValueError('rx_tx_association must define exactly one serving link per user') even though each UT has exactly one link.
```

## 6. `src/sionna/sys/phy_abstraction.py:514`

- 場所（file:line）: `src/sionna/sys/phy_abstraction.py:514`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
An infinite effective SINR gets the worst BLER, not the best. `get_idx_from_grid` casts `round((val-min)/delta)` to int32 before clamping, and casting ±inf or NaN to an integer is undefined. On CPU +inf becomes INT_MIN, which clamps to index 0, the lowest SNR. Fix: clamp or `nan_to_num` in floating point to [0, len_grid-1] before the `.to(torch.int32)`.
```

失敗シナリオ（failure_scenario）:

```text
I checked: `get_bler(10, 1, 1, 1000, tensor([inf, 1e3]))` returns [1.0, 0.0]. A noise-free link passing sinr_eff=inf through the bypass path, or through ILLA/OLLA, gets TBLER of about 1, a NACK, and the lowest MCS.
```

## 7. `src/sionna/sys/topology.py:823`

- 場所（file:line）: `src/sionna/sys/topology.py:823`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`HexGrid` does not drop UTs uniformly within a sector, although its docstring and comment say it does. It draws the angle uniformly and then r² uniformly up to an angle-dependent `r_max(θ)`, so the area density is proportional to 1/(r_max(θ)²−r_min²). Density is up to 4/3 higher toward the edge midpoints than toward the corners. Fix: sample the angle with density proportional to r_max(θ)²−r_min², or sample the sector rhombus by triangles or rejection, as `_tr38901_drop_sector_ut_batch` does.
```

失敗シナリオ（failure_scenario）:

```text
Measured on 40k drops: density 5.09 in the 25-35° wedge (edge midpoint) against 4.13 in the 55-60° wedge (corner). This skews the coupling-loss and SIR statistics of `gen_hexgrid_topology`.
```

## 8. `src/sionna/sys/topology.py:155`

- 場所（file:line）: `src/sionna/sys/topology.py:155`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`convert_hex_coord('euclid2offset')` truncates with `.to(torch.int32)` instead of rounding, so exact centres can snap to the wrong hexagon. Float32 error turns 0.99999994 into 0, and points off a centre snap to a wrong neighbour. This breaks `Hexagon(coord_type='euclid')` and `HexGrid(center_loc_type='euclid')`. Fix: round `col` first, compute `row` from the integer column's parity, then round `row`.
```

失敗シナリオ（failure_scenario）:

```text
I checked: with radius=1.0 in float32, offset (1,1) converted to Euclidean and back gives (1,0). The same happens for any odd column with row ≥ 1, and with radius 0.1 for row 3.
```

## 9. `src/sionna/sys/scheduling.py:120`

- 場所（file:line）: `src/sionna/sys/scheduling.py:120`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`PFSchedulerSUMIMO` fails when `batch_size` is a tuple or `torch.Size`, though the docstring calls it a 'batch size or shape'. A non-empty tuple stays a tuple, and `call()` then does `self._batch_size + [num_ut]`, a TypeError. An empty sequence is wrapped as `[()]`, so `__init__` crashes. `OuterLoopLinkAdaptation` (link_adaptation.py:436-439) likewise wraps a tuple as `[(2,3)]`. Fix: `[] if None else [batch_size] if isinstance(batch_size, int) else list(batch_size)`.
```

失敗シナリオ（failure_scenario）:

```text
I checked: `PFSchedulerSUMIMO(3,4,2,batch_size=(2,))(...)` raises TypeError('can only concatenate tuple (not "list") to tuple'), and `batch_size=()` raises TypeError inside `torch.ones`.
```

## 10. `src/sionna/sys/effective_sinr.py:300`

- 場所（file:line）: `src/sionna/sys/effective_sinr.py:300`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
EESM returns NaN for an MCS index past the end of its table. The beta tensor zero-pads tables with fewer MCS entries, and `mcs_index` is never checked against each table's length. A padded entry gives beta=0 and `exp(-sinr/0)`, and the result is a NaN effective SINR. Fix: pad with NaN and validate `mcs_index < len(beta_table['index'][t])` per table, raising ValueError (or return 0 as for unused streams).
```

失敗シナリオ（failure_scenario）:

```text
I checked: `eesm(sinr, [[28]], mcs_table_index=2)` returns nan (the default table 2 has 28 entries). Custom beta tables of unequal length give NaN for valid MCS indices, which then feeds `get_bler`'s undefined int cast.
```

## 11. `src/sionna/sys/scheduling.py:231`

- 場所（file:line）: `src/sionna/sys/scheduling.py:231`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
One UT with a permanently zero achievable rate can end up taking every resource from the PF scheduler. Its average rate `_rate_achieved_past` decays by β each slot and reaches exactly 0 in float32 after about 5,000 slots. The PF metric then becomes 0/0 = NaN, and `torch.argmax` treats NaN as the maximum. Fix: divide by `clamp_min(rate_achieved_past, eps)` or `nan_to_num` the metric before `argmax`.
```

失敗シナリオ（failure_scenario）:

```text
A UT out of coverage (achievable rate 0 on every RE) is scheduled on every RE of every slot after about 5,080 slots (β=0.98, float32), starving all the other users.
```

## 12. `src/sionna/sys/topology.py:818`

- 場所（file:line）: `src/sionna/sys/topology.py:818`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`HexGrid.call` returns NaN UT positions, or UTs inside the minimum distance, for some height and distance settings without any error. It never checks that `r_max2 = max_bs_ut_dist² − dz_max²` is non-negative and at least `r_min2`. A negative `r_max2` makes `sqrt` NaN, and `torch.minimum` passes the NaN into the positions. When `r_max2 < r_min2`, the squared distance is drawn below `r_min2`. Fix: add a `check_tensor(r_max2 >= r_min2, ...)` next to the existing consistency checks.
```

失敗シナリオ（failure_scenario）:

```text
UMa-like settings: bs_height=25, UT heights 1.5-22.5, min_bs_ut_dist=35, max_bs_ut_dist=40. Then r_max2≈1048 < r_min2≈1219, and UTs land at 3D distances under 35 m. With max_bs_ut_dist=20, r_max2 is negative and the UT locations are NaN.
```

## 13. `src/sionna/sys/phy_abstraction.py:1209`

- 場所（file:line）: `src/sionna/sys/phy_abstraction.py:1209`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`new_bler_table` corrupts its output file and aborts the run when `cb_sizes` holds NumPy integers, as in its own docstring example (`np.arange`). `to_list` keeps them as `np.int64`, they become the `CBS` dict keys, and `json.dump` raises TypeError after `open(filename, 'w')` has already truncated the file. The except clause catches only ValueError/RuntimeError, so the whole simulation aborts. Fix: cast `cbs` (and `mcs`, `snr_dbs`) to plain Python int or float before using them as keys. Write to a temporary file and replace the target only after a successful dump.
```

失敗シナリオ（failure_scenario）:

```text
I checked: `json.dump` with an `np.int64` CBS key raises TypeError('keys must be str, int, float, bool or None, not int64') after writing 283 characters. With write_mode='a', the previously stored tables in `filename` are replaced by that partial JSON, and the run stops after the first CBS.
```

## 14. `src/sionna/sys/phy_abstraction.py:575`

- 場所（file:line）: `src/sionna/sys/phy_abstraction.py:575`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
`PHYAbstraction` rejects negative MCS values even for unscheduled UTs, which breaks `InnerLoopLinkAdaptation`/`OuterLoopLinkAdaptation` used with `fill_mcs_value=-1`. EESM clamps negative MCS 'for non-scheduled UTs', but `get_bler` gathers with the raw `mcs_index`, and the MCS decoder validates it too. Fix: clamp `mcs_index` to ≥0 (or replace it for `~ut_is_scheduled`) before the MCS decoder and `get_bler`, as EESM already does.
```

失敗シナリオ（failure_scenario）:

```text
I checked: `illa = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1)` returns [18, -1] for one scheduled and one unscheduled UT. Feeding that to `pa(...)` raises ValueError('MCS index cannot be negative'). With check_mcs_index_validity=False it raises ValueError('`indices` must be non-negative').
```

## 15. `src/sionna/sys/phy_abstraction.py:1198`

- 場所（file:line）: `src/sionna/sys/phy_abstraction.py:1198`
- 重要度（severity）: `important`
- カテゴリ（category）: （出力にキー無し）
- 再現・検証の根拠: （独立したキー無し。下の failure_scenario に記載のまま）

要約（summary）:

```text
In append mode (`write_mode='a'`), re-simulating an MCS that is already in the file throws away that MCS's stored CBS curves. At the first successful CBS, the loaded entry is overwritten with `{'CBS': {}, 'SNR_db': snr_dbs}`. The in-memory merge with `stop_at_keys=('CBS','SNR_db')` likewise drops the existing CBS rows for that MCS. Fix: when the existing entry's `SNR_db` equals `snr_dbs`, keep its `CBS` dict and add the new CBS keys. Otherwise warn or raise, rather than silently replacing.
```

失敗シナリオ（failure_scenario）:

```text
Run 1 stores MCS 15 with CBS {24, 1024}. Run 2, in append mode with the same SNR grid and cb_sizes=[2048], leaves the file (and `bler_table`) with MCS 15 holding only CBS 2048, against the documented 'results are appended to filename'.
```

## 付録: レビューの最終出力（JSON ブロック全体、18 件、無加工）

```json
[
  {
    "file": "src/sionna/sys/topology.py",
    "line": 1459,
    "summary": "In `gen_tr38901_multicell_topology`, the wraparound mirror sites are not on the site lattice, so `bs_virtual_loc` puts the mirror base stations in the wrong places for `num_rings` 1 and 2. In `_tr38901_wrap_vectors`, the 19-site branch rotates its cluster vectors by 90°, and the 7-site table (lines 1461-1470) is not rotated. Each is the wrong choice for the lattice that `_tr38901_site_positions` builds, whose neighbours sit at 0°, 60° and so on. Fix: drop the rotation for layer_num==3 and rotate the layer_num==2 vectors by 90°. Better, build them as lattice vectors i·a1+j·a2 (3a1+2a2 for 19 sites, 2a1+a2 for 7 sites) rotated in 60° steps.",
    "failure_scenario": "For isd=1 I checked numerically: the code's 7-site and 19-site translations have non-integer lattice coordinates (for example (1.732, 2.0) gives n=2.309). The 7 translated clusters leave 12 of the 19 (7-site) and 18 of the 37 (19-site) ring-neighbour lattice points uncovered. Edge UTs then get wrong nearest-image distances, so the calibration coupling loss and SIR come out wrong. The rotations I propose as the fix tile exactly.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/utils.py",
    "line": 150,
    "summary": "`get_pathloss` returns serving-link pathloss in BS order, not UT order, when users are on the TX dimension (uplink). The receiver-major argsort extracts the marked links in BS order, so `pathloss_serving_tx[..., u, :]` belongs to another UT unless the UTs are already sorted by serving BS. Fix: when users are columns, gather in transmitter-major order (transpose the association and the pathloss first), so that row u is UT u.",
    "failure_scenario": "Uplink association [[0,1,1,0],[1,0,0,1]] (2 BS, 4 UT): the output order is UT1, UT2, UT0, UT3. I checked this: `allclose` against the per-UT expected pathloss is False. Uplink power control then gives each UT another UT's pathloss.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 423,
    "summary": "EESM reports the maximum (30 dB) for links whose true effective SINR is lower, whenever every used RE has SINR/β above about 87-103 in float32. There `exp(-sinr/beta)` underflows to 0, `log(0)` is -inf and `sinr_eff` becomes +inf before the clamp. Low-MCS β (1.6) reaches this from about 22 dB SINR, and OLLA then reads the inflated SINR as feedback. Fix: compute it as `-beta*(logsumexp(where(sinr>0, -sinr/beta, -inf)) - log(num_used_res))`.",
    "failure_scenario": "I ran this: flat 25 dB SINR with MCS 0 and table 1 returns 30.0 dB instead of 25 dB. At 22 dB it is still correct (22.0002).",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 339,
    "summary": "BLER tables loaded after construction are ignored. The `bler_table_filenames` setter and `new_bler_table` (line 1243) merge the new data into `_bler_table`, but neither re-runs `_interpolate_bler`/`_interpolate_snr`. `get_bler` and `call` keep using the old interpolated tensors. Fix: when the grids are set, call `self._interpolate_bler()` and `self._interpolate_snr()` at the end of the setter and after the merge in `new_bler_table`.",
    "failure_scenario": "After `phy_abs.new_bler_table(..., sim_set={'category':{1:{'index':{3:{'MCS':[5]}}}}})`, `get_bler` for that MCS still returns +inf, so every transmission is a NACK. A newly added category or table index raises an out-of-bounds index error.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/utils.py",
    "line": 134,
    "summary": "`get_pathloss` rejects valid associations whenever there are more BSs than UTs. It takes `num_ut = max(rx_tx_association.shape)` and requires the association's sum to equal it. Fix: count users from the dimension that really holds them (for example an explicit direction argument), and check that each user row or column sums to exactly 1.",
    "failure_scenario": "Downlink with 2 UTs and 3 BS sectors, association [[1,0,0],[0,0,1]]: I checked that it raises ValueError('rx_tx_association must define exactly one serving link per user') even though each UT has exactly one link.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 514,
    "summary": "An infinite effective SINR gets the worst BLER, not the best. `get_idx_from_grid` casts `round((val-min)/delta)` to int32 before clamping, and casting ±inf or NaN to an integer is undefined. On CPU +inf becomes INT_MIN, which clamps to index 0, the lowest SNR. Fix: clamp or `nan_to_num` in floating point to [0, len_grid-1] before the `.to(torch.int32)`.",
    "failure_scenario": "I checked: `get_bler(10, 1, 1, 1000, tensor([inf, 1e3]))` returns [1.0, 0.0]. A noise-free link passing sinr_eff=inf through the bypass path, or through ILLA/OLLA, gets TBLER of about 1, a NACK, and the lowest MCS.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/topology.py",
    "line": 823,
    "summary": "`HexGrid` does not drop UTs uniformly within a sector, although its docstring and comment say it does. It draws the angle uniformly and then r² uniformly up to an angle-dependent `r_max(θ)`, so the area density is proportional to 1/(r_max(θ)²−r_min²). Density is up to 4/3 higher toward the edge midpoints than toward the corners. Fix: sample the angle with density proportional to r_max(θ)²−r_min², or sample the sector rhombus by triangles or rejection, as `_tr38901_drop_sector_ut_batch` does.",
    "failure_scenario": "Measured on 40k drops: density 5.09 in the 25-35° wedge (edge midpoint) against 4.13 in the 55-60° wedge (corner). This skews the coupling-loss and SIR statistics of `gen_hexgrid_topology`.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/topology.py",
    "line": 155,
    "summary": "`convert_hex_coord('euclid2offset')` truncates with `.to(torch.int32)` instead of rounding, so exact centres can snap to the wrong hexagon. Float32 error turns 0.99999994 into 0, and points off a centre snap to a wrong neighbour. This breaks `Hexagon(coord_type='euclid')` and `HexGrid(center_loc_type='euclid')`. Fix: round `col` first, compute `row` from the integer column's parity, then round `row`.",
    "failure_scenario": "I checked: with radius=1.0 in float32, offset (1,1) converted to Euclidean and back gives (1,0). The same happens for any odd column with row ≥ 1, and with radius 0.1 for row 3.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/scheduling.py",
    "line": 120,
    "summary": "`PFSchedulerSUMIMO` fails when `batch_size` is a tuple or `torch.Size`, though the docstring calls it a 'batch size or shape'. A non-empty tuple stays a tuple, and `call()` then does `self._batch_size + [num_ut]`, a TypeError. An empty sequence is wrapped as `[()]`, so `__init__` crashes. `OuterLoopLinkAdaptation` (link_adaptation.py:436-439) likewise wraps a tuple as `[(2,3)]`. Fix: `[] if None else [batch_size] if isinstance(batch_size, int) else list(batch_size)`.",
    "failure_scenario": "I checked: `PFSchedulerSUMIMO(3,4,2,batch_size=(2,))(...)` raises TypeError('can only concatenate tuple (not \"list\") to tuple'), and `batch_size=()` raises TypeError inside `torch.ones`.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 300,
    "summary": "EESM returns NaN for an MCS index past the end of its table. The beta tensor zero-pads tables with fewer MCS entries, and `mcs_index` is never checked against each table's length. A padded entry gives beta=0 and `exp(-sinr/0)`, and the result is a NaN effective SINR. Fix: pad with NaN and validate `mcs_index < len(beta_table['index'][t])` per table, raising ValueError (or return 0 as for unused streams).",
    "failure_scenario": "I checked: `eesm(sinr, [[28]], mcs_table_index=2)` returns nan (the default table 2 has 28 entries). Custom beta tables of unequal length give NaN for valid MCS indices, which then feeds `get_bler`'s undefined int cast.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/scheduling.py",
    "line": 231,
    "summary": "One UT with a permanently zero achievable rate can end up taking every resource from the PF scheduler. Its average rate `_rate_achieved_past` decays by β each slot and reaches exactly 0 in float32 after about 5,000 slots. The PF metric then becomes 0/0 = NaN, and `torch.argmax` treats NaN as the maximum. Fix: divide by `clamp_min(rate_achieved_past, eps)` or `nan_to_num` the metric before `argmax`.",
    "failure_scenario": "A UT out of coverage (achievable rate 0 on every RE) is scheduled on every RE of every slot after about 5,080 slots (β=0.98, float32), starving all the other users.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/topology.py",
    "line": 818,
    "summary": "`HexGrid.call` returns NaN UT positions, or UTs inside the minimum distance, for some height and distance settings without any error. It never checks that `r_max2 = max_bs_ut_dist² − dz_max²` is non-negative and at least `r_min2`. A negative `r_max2` makes `sqrt` NaN, and `torch.minimum` passes the NaN into the positions. When `r_max2 < r_min2`, the squared distance is drawn below `r_min2`. Fix: add a `check_tensor(r_max2 >= r_min2, ...)` next to the existing consistency checks.",
    "failure_scenario": "UMa-like settings: bs_height=25, UT heights 1.5-22.5, min_bs_ut_dist=35, max_bs_ut_dist=40. Then r_max2≈1048 < r_min2≈1219, and UTs land at 3D distances under 35 m. With max_bs_ut_dist=20, r_max2 is negative and the UT locations are NaN.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1209,
    "summary": "`new_bler_table` corrupts its output file and aborts the run when `cb_sizes` holds NumPy integers, as in its own docstring example (`np.arange`). `to_list` keeps them as `np.int64`, they become the `CBS` dict keys, and `json.dump` raises TypeError after `open(filename, 'w')` has already truncated the file. The except clause catches only ValueError/RuntimeError, so the whole simulation aborts. Fix: cast `cbs` (and `mcs`, `snr_dbs`) to plain Python int or float before using them as keys. Write to a temporary file and replace the target only after a successful dump.",
    "failure_scenario": "I checked: `json.dump` with an `np.int64` CBS key raises TypeError('keys must be str, int, float, bool or None, not int64') after writing 283 characters. With write_mode='a', the previously stored tables in `filename` are replaced by that partial JSON, and the run stops after the first CBS.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 575,
    "summary": "`PHYAbstraction` rejects negative MCS values even for unscheduled UTs, which breaks `InnerLoopLinkAdaptation`/`OuterLoopLinkAdaptation` used with `fill_mcs_value=-1`. EESM clamps negative MCS 'for non-scheduled UTs', but `get_bler` gathers with the raw `mcs_index`, and the MCS decoder validates it too. Fix: clamp `mcs_index` to ≥0 (or replace it for `~ut_is_scheduled`) before the MCS decoder and `get_bler`, as EESM already does.",
    "failure_scenario": "I checked: `illa = InnerLoopLinkAdaptation(pa, fill_mcs_value=-1)` returns [18, -1] for one scheduled and one unscheduled UT. Feeding that to `pa(...)` raises ValueError('MCS index cannot be negative'). With check_mcs_index_validity=False it raises ValueError('`indices` must be non-negative').",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1198,
    "summary": "In append mode (`write_mode='a'`), re-simulating an MCS that is already in the file throws away that MCS's stored CBS curves. At the first successful CBS, the loaded entry is overwritten with `{'CBS': {}, 'SNR_db': snr_dbs}`. The in-memory merge with `stop_at_keys=('CBS','SNR_db')` likewise drops the existing CBS rows for that MCS. Fix: when the existing entry's `SNR_db` equals `snr_dbs`, keep its `CBS` dict and add the new CBS keys. Otherwise warn or raise, rather than silently replacing.",
    "failure_scenario": "Run 1 stores MCS 15 with CBS {24, 1024}. Run 2, in append mode with the same SNR grid and cb_sizes=[2048], leaves the file (and `bler_table`) with MCS 15 holding only CBS 2048, against the documented 'results are appended to filename'.",
    "severity": "important"
  },
  {
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 489,
    "summary": "`OuterLoopLinkAdaptation.reset()` defaults `sinr_eff_init_fill` to 0.1 while the constructor uses 1.0, and `reset()` does not check that it is positive as `__init__` does. Fix: use the same default (1.0) and the same `<= 0` validation in `reset`.",
    "failure_scenario": "`OLLA(..., sinr_eff_init=0)` starts at 0 dB, but `reset(sinr_eff_init=0)` restarts at -10 dB. `reset(sinr_eff_init=0, sinr_eff_init_fill=0)` stores -inf dB, so every UT without feedback stays at the lowest MCS.",
    "severity": "nit"
  },
  {
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 358,
    "summary": "The 'No BLER table found' warning can never fire. `_bler_table` starts as `DeepUpdateDict({'category': {}})`, so `self._bler_table == {}` is always False. A `PHYAbstraction` with no tables is built silently and fails later with an obscure index or argmax error. Fix: test `not self._bler_table['category']`.",
    "failure_scenario": "I checked: `PHYAbstraction(load_bler_tables_from='does_not_exist.json')` emits only the per-file warning and constructs successfully. ILLA then runs with num_mcs=0 and `get_bler` raises 'indices are out of bounds'.",
    "severity": "nit"
  },
  {
    "file": "src/sionna/sys/topology.py",
    "line": 992,
    "summary": "`HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the grid centre is an even-column offset coordinate. It adds the offset displacement directly to `self._center_loc` and passes the result as `center_loc_type='offset'`. That is wrong when `center_loc_type` is 'axial' or 'euclid', and also for an odd-column offset centre, because offset coordinates do not add across column parity. Fix: take the mirror centres from `self._mirror_cell_loc[0, rr+1, :2]` (Euclidean), or add the displacement in axial coordinates.",
    "failure_scenario": "HexGrid(center_loc=(1,0), num_rings=1, cell_radius=1).show(show_mirrors=True) places the first mirror at offset (4,0). Its Euclidean shift is (4.5, -0.866) where it should be (4.5, 0.866), so the plotted mirrors do not match the wraparound actually used.",
    "severity": "nit"
  }
]
```
