## 概要
`gen_hexgrid_topology` が、3GPP の 2D の最小距離より BS に近い位置に UT を置いていた問題を直します。

Closes #28
Closes #32

### `HexGrid` と `gen_hexgrid_topology`（#28）
- `HexGrid` の `min_bs_ut_dist` と `max_bs_ut_dist` を、BS と UT の高さの差によらない、平面上（2D）の距離として扱うようにした。引数は足していない。
- 平面上の範囲 [min, max] の中で、面積あたり一様に置く（PR #31 の引き方をそのまま使う）。`max_bs_ut_dist` が `None` なら、今どおり `cell_radius`（セクタ内のどこでもよい）。
- 満たせない設定（負の値、min > max、min > isd/2）は `ValueError` にする。「`max_bs_ut_dist` が高さの差より小さい」というエラーは、2D では不要なので外した。
- `gen_hexgrid_topology` も同じ扱いになり、既定の設定で、平面上の距離が 3GPP の最小値（UMi 10 m、UMa 35 m）を下回る UT がなくなる。
- 出典を docstring に書いた: TR 38.901 の Table 7.2-1（「Min. BS - UT distance (2D)」）と、Table 7.8-1 が UT の配置で参照する TR 36.873 の Table 6-1（「Min. UE-eNB 2D distance」）。`set_3gpp_scenario_parameters` にも、最小距離が 2D であることを書いた。TR 36.873 を `doc/source/phy/phy.bib` に足した。

### `drop_uts_in_sector`（レビューで見つかったもの、#32）
- `min_bs_ut_dist` が isd/2 を超えると、UT がセルの外に置かれたり、面積一様にならなかったりしていた。`HexGrid` と同じ検査（min ≤ isd/2）を足し、超えたら `ValueError` にする。`gen_single_sector_topology(_interferers)`・`generate_uts_topology` も同じ。
- `min_bs_ut_dist` を、常に平面上（2D）の距離として扱う。`bs_height`・`ut_height` は距離の計算に使わない。0 以外が渡されたら、「距離の計算には使わない。将来の版で削除する」という `DeprecationWarning` を出す。
- 負の `min_bs_ut_dist` は、`HexGrid` と同じく `ValueError` にする（以前は 0 として扱っていた）。
- 高さの判定は、Python の数値はそのまま比べ、テンソルはコンパイル中には見ない。`torch.compile` のグラフが途切れないようにするため（`test_preallocated_topology_reduce_overhead_compile_has_no_graph_breaks` で確かめた）。

## 挙動の変更
- `HexGrid` と `gen_hexgrid_topology` の `min_bs_ut_dist`・`max_bs_ut_dist` は、3D ではなく 2D の距離になる。BS と UT の高さの差がある設定では UT の位置が変わる（例: UMa の既定値で、平面上の最小が約 25.9 m から 35 m になる）。高さが同じなら、同じ seed で UT の位置は変わらない（確かめた）。
- エラーの条件:
  - `HexGrid` では、min > isd/2 の判定が平面上の値になる。高さの差がある設定では、以前は通った値（例: isd 500 m、min 251 m）がエラーになる。
  - `max_bs_ut_dist` が高さの差より小さい設定は、エラーではなくなる。
  - `drop_uts_in_sector`（と、それを使う `gen_single_sector_topology(_interferers)`、`generate_uts_topology`）では、min > isd/2 が `ValueError` になる。
  - 同じく `drop_uts_in_sector`、`gen_single_sector_topology(_interferers)`、`generate_uts_topology` では、負の `min_bs_ut_dist` が `ValueError` になる（以前は 0 として扱っていた）。
- `drop_uts_in_sector` の `min_bs_ut_dist` は、高さを渡しても 2D の距離になる。`bs_height`・`ut_height` は距離の計算に効かなくなり、0 以外なら `DeprecationWarning` を出す。ライブラリの中の経路は高さを渡さないので、既定の使い方では UT の位置は変わらず、警告も出ない。

## テスト
- 回帰テストを足した。どれも直す前のコードで失敗し、直した後に通ることを確かめた。
  - `test/unit/sys/test_topology.py`
    - `test_drop_uts_2d_distance_range`: 高さの差がある設定で、平面上の距離が [min, max] に入る。`max_bs_ut_dist` が高さの差より小さい設定も含む。
    - `test_gen_hexgrid_topology_min_2d_distance`: `'uma'`・`'umi'` の既定値で、平面上の距離が最小値以上になる。
    - `test_drop_uts_invalid_distance_range_raises`: min > max、min > isd/2、負の値のエラー。
  - `test/unit/channel/test_channel_utils.py`
    - `test_min_distance_above_half_isd_raises`（#32）
    - `test_negative_min_distance_raises`: 負の値が、`drop_uts_in_sector`・`gen_single_sector_topology(_interferers)`・`generate_uts_topology` のどれでも `ValueError` になる。
    - `test_min_distance_is_2d_and_heights_are_deprecated`: 高さを渡しても平面上の距離が `min_bs_ut_dist` 以上になり、警告が出る。既定の高さでは警告が出ない。
- 距離の意味に依存していた既存のテストを直した。
  - `test_drop_uts`: 3D の距離で [min, max] を確かめていたので、2D に直した。
  - `test_drop_uts_3d_distance_range`・`test_drop_uts_unsatisfiable_max_distance_raises`・`test_drop_uts_negative_min_distance_raises`: 上の新しいテストに置き換えた。
- 結果: `uv run pytest test/unit/sys test/unit/channel/test_channel_utils.py test/unit/channel/test_3gpp_calibration_reference.py test/unit/channel/test_3gpp_calibration_regression.py test/unit/channel/test_tr38901_calibration_driver.py test/unit/channel/test_3gpp_channel_coefficients.py test/unit/channel/test_3gpp_spatial_consistency.py test/unit/ofdm/test_ofdm_channel_estimation.py test/unit/test_validation_consumers.py` は 660 passed、4 failed。
  - 失敗の 4 件は `test_topology.py::TestHexagonalGrid::test_compiled` で、この環境に MSVC（`cl`）が無いため。変更前のコードでも同じく失敗する。
  - `fullgraph=True` のコンパイル（`aot_eager`）で `HexGrid.call` が CPU・CUDA の両方で通ることも確かめた。

## Review notes
`/code-review xhigh` の指摘（slop-verify で検証済み）への対応です。
- #1・#9（契約不明、利用者が判断）`drop_uts_in_sector` で min > isd/2 のとき、UT がセルの外に置かれる・面積一様にならない: 直した（`ValueError`、#32）。
- #2（契約不明、利用者が判断）`drop_uts_in_sector` に高さを渡すと最小距離が 3D として扱われ、2D と書いた文書と食い違う: 直した（常に 2D として扱い、`bs_height`・`ut_height` に 0 以外が渡されたら `DeprecationWarning`）。
- #3（Nit）min > isd/2 でも、`max_bs_ut_dist` を省くと「min > max」のエラーが先に出る: 見送り。どちらも `ValueError` で、満たせない設定であることは変わらない。変更前と同じ順序。
- #4（Nit）距離の意味が 3D から 2D に変わるが、警告や CHANGELOG が無い: 見送り。依頼どおりの変更で、docstring と、この PR の「挙動の変更」に書いた。
- #5（Nit）`generate_uts_topology`・`gen_single_sector_topology(_interferers)` などの docstring が、まだ「Minimum BS-UT distance」とだけ書く: 見送り。ライブラリの経路では 2D として使われ、文書だけの問題。
- #6（Nit）`min_bs_ut_dist` の既定値の説明に RMa（35 m）が無い: 見送り。依頼の対象（UMi・UMa）と出典の表に合わせた。
- #7（Nit）書き換えたテストが、いくつかの変異（max を無視するなど）を見逃す: 見送り。この PR の目的（2D の最小距離）は新しいテストで確かめている。
- #8（Nit）`TR36873V1270` の項目に url が無い: 見送り。見た目だけの違い（url の無い項目はほかにもある）。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
