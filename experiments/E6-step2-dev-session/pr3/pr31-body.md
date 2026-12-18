## 概要
`src/sionna/sys/topology.py` の不具合 5 件と、レビューで見つかった 2 件を直します。

Closes #4
Closes #9
Closes #22
Closes #21
Closes #10
Closes #23
Closes #29
Closes #30

### 1. wraparound の平行移動ベクトルがサイトの格子に乗っていない（#4）
- `_tr38901_wrap_vectors` を、格子の基底 a1 = (ISD, 0)、a2 = (ISD/2, ISD·√3/2) の整数結合 (n+1)·a1 + n·a2（n はリング数）と、それを 60° ずつ回したもので作るようにした。
- 1 リングでも 2 リングでも、各サイトの 6 つの隣（ラップ像を含む）がすべて 1.0·ISD にある。ホームサイトの位置は変わらない。

### 2. `convert_hex_coord` の `'euclid2offset'` が隣の六角形を返すことがある（#9）
- cube 座標で丸め、最も近い中心をもつ六角形を返すようにした。六角形の中心を渡せば、必ず元の座標に戻る（float32 でも float64 でも）。
- `euclid2axial`、`Hexagon(coord_type='euclid')`、`coord_euclid` の setter、`HexGrid(center_loc_type='euclid')` も、この処理を通る。

### 3・4. UT の配置が面積あたり一様でなく、BS–UT 距離の範囲を守らないことがある（#22、#21、#10）
- UT の高さを先に引き、UT ごとにその高さの差から平面上の距離の範囲を求める（距離は 3D として扱う）。
- その範囲と半セクタの三角形との共通部分で、面積あたり一様に置く。角度の周辺分布を逆関数法で引き、逆関数は回数を決めた二分法で解く。データに依存するループが無いので、`fullgraph=True` のコンパイルでも使える（この環境では `cl` が無いため `aot_eager` で確かめた）。
- `max_bs_ut_dist` が BS と UT の高さの差の最大より小さい（満たせない）設定は、NaN を返さず `ValueError` にする。

### 5. euclid 中心の `HexGrid` で `cell_radius` や `isd` を変えるとグリッドが動く（#23）
- 再現を確かめた。2 を直しただけでは直らず、setter がグリッドを作り直さないことが原因だった。
- `cell_radius`・`isd` の setter で、`center_loc` からグリッドを作り直すようにした。setter のあとのグリッドは、同じ引数で新しく作ったグリッドと一致する。
- `grid.grid` の `Hexagon` は同じオブジェクトのまま、作り直した結果の半径と offset 座標をその場で写す（参照を持っていても追従する）。

### レビューで見つかり、あわせて直したもの
- `drop_uts_in_sector`（`generate_uts_topology(drop_area='sector')`、`gen_single_sector_topology` などが使う）も、セクタ内で面積あたり一様に置いていなかった（#29）。`HexGrid` と同じ引き方を共通の関数 `_sample_hexagon_half_sector`（`sionna/phy/channel/utils.py`）にまとめて使う。
- `HexGrid.show(show_mirrors=True)` が、中心が offset (0, 0) 以外（奇数列、axial、euclid など）のとき、ミラーグリッドを違う場所に描いていた（#30）。ミラーの中心を Euclid 座標の和で求めるようにした。
- 負の `min_bs_ut_dist` は `ValueError` にする（この PR の途中で、同じ大きさの正の値として働くようになっていた）。

## 挙動の変更
- `HexGrid` と `gen_hexgrid_topology` の UT の配置が、面積あたり一様になる。乱数の引き方が変わるので、同じ seed でも UT の位置は変わる。
- `sionna.phy` 側の UT の配置も変わる: `drop_uts_in_sector`、`generate_uts_topology(drop_area='sector')`、`gen_single_sector_topology`、`gen_single_sector_topology_interferers` などは、面積あたり一様に置くようになり、同じ seed でも UT の位置が変わる。
- 満たせない設定（`max_bs_ut_dist` が BS と UT の高さの差の最大より小さい）と、負の `min_bs_ut_dist` は `ValueError` になる（以前は NaN、または黙って別の範囲で置いていた）。
- `gen_tr38901_multicell_topology` の仮想 BS の位置（`bs_virtual_loc`）が変わる。ホームサイトは変わらない。
- `convert_hex_coord` の `'euclid2offset'`・`'euclid2axial'` は、切り捨てではなく、最も近い中心の六角形に丸める。中心からずれた点も最も近い六角形に丸める。
- `cell_radius`・`isd` の setter は、`center_loc` からグリッドを作り直す。euclid の中心では、中心セルの offset が変わることがある。
- `HexGrid.show(show_mirrors=True)` のミラーグリッドの描画位置。

## テスト
- 回帰テストを足した。どれも直す前のコード（または、この PR でその点を直す前の状態）で失敗し、直した後に通ることを確かめた。
  - `test/unit/sys/test_topology.py`
    - `test_wraparound_on_site_lattice`（1）
    - `test_euclid_coordinates_round_to_closest_hexagon`（2）
    - `test_drop_uts_uniform_by_area`（3）
    - `test_drop_uts_3d_distance_range`、`test_drop_uts_unsatisfiable_max_distance_raises`（4）
    - `test_euclid_center_property_updates`、`test_cell_size_update_keeps_hexagon_references`（5、レビュー #8）
    - `test_show_mirrors_matches_mirror_cell_loc`（#30）
    - `test_drop_uts_negative_min_distance_raises`（レビュー #5）
  - `test/unit/channel/test_channel_utils.py`: `TestDropUtsInSector::test_uniform_by_area`（#29）
  - 3 の分布の検査は、seed を固定した統計の検査にした。辺の法線から 15° 以内の割合（面積一様なら tan15°/tan30° ≈ 0.464、以前の引き方では 0.5）と、内接円の内側での角の方向と辺の方向の密度の比（1 に近い）を見る。
- 乱数の引き方の変化で落ちた既存のテストは無かった。
- 結果: `uv run pytest test/unit/sys test/unit/channel/test_channel_utils.py test/unit/channel/test_3gpp_calibration_reference.py test/unit/channel/test_3gpp_calibration_regression.py test/unit/channel/test_tr38901_calibration_driver.py test/unit/channel/test_3gpp_channel_coefficients.py test/unit/channel/test_3gpp_spatial_consistency.py test/unit/ofdm/test_ofdm_channel_estimation.py test/unit/test_validation_consumers.py` は 652 passed、4 failed。
  - 失敗の 4 件は `test_topology.py::TestHexagonalGrid::test_compiled` で、この環境に MSVC（`cl`）が無いため（`InvalidCxxCompiler`）。変更前のコードでも同じく失敗する。
- この環境で GPU ドライバーのエラー（`CUDA driver error: device not ready`、`CUDACachingAllocator ... INTERNAL ASSERT`）で落ちるテストもある。`test_3gpp_channel_tdl.py` と `test_3gpp_rays.py` の 39 件と、`--run-slow` の `test_reduced_calibration_cdfs_match_generated_snapshots[blockage-model-a]` で、どれも変更前のコードでも同じく落ちる。

## Review notes
`/code-review xhigh` の指摘（slop-verify で検証済み）への対応です。
- #3（Important）`drop_uts_in_sector` が面積あたり一様に置かない: 直した（#29）。
- #4（Important）`show(show_mirrors=True)` がミラーグリッドを違う場所に描く: 直した（#30）。
- #2（契約不明、利用者が判断）UMa で平面上の距離が 35 m を下回る UT ができる: 見送り。最小距離の 2D 化は別の PR で対応する（issue #28）。
- #5（契約不明、利用者が判断）負の `min_bs_ut_dist` が同じ大きさの正の値として働く: 直した（`ValueError`）。
- #8（契約不明、利用者が判断）`cell_radius`・`isd` の setter で `grid.grid` の `Hexagon` が別のオブジェクトに置き換わる: 直した（同じオブジェクトのまま、その場で更新する）。
- #1（Nit）`torch.set_default_dtype(torch.float64)` のとき、単精度の `HexGrid` の `ut_loc` と `wraparound_dist` が float64 になる: 見送り。既定の dtype を変える使い方は文書に無く、UMa の `set_topology` から CIR まで通しても complex64 で、下流に実害が無い。
- #6（Nit）小・中規模の UT の配置が遅くなった（CUDA で約 4 倍、CPU で 1.1〜1.3 倍）: 見送り。二分法による。1 回の配置で十数 ms で、トポロジーの生成ごとに 1 回呼ぶだけ。
- #7（Nit）`gen_hexgrid_topology` の docstring が、距離が 3D であることと、新しいエラーに触れていない: 見送り。`HexGrid` の docstring には書いた。`gen_hexgrid_topology` の文言は変更前と同じ。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
