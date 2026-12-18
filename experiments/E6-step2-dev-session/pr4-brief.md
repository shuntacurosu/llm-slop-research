# 依頼：gen_hexgrid_topology の最小距離を 3GPP の 2D の値として扱う（PR 4、issue #28）

PR 3（#31）はマージしました。まず CLAUDE.md の手順で PR 3 の worktree（`fix-topology`）を片付け、origin/main から新しい worktree を作ってから始めてください。
次の 1 件を 1 つの PR で直してください。進め方は PR 3 と同じです（CLAUDE.md の「開発の流れ」、回帰テスト、`/code-review xhigh` と slop-verify の報告への対応、PR は作るがマージしない）。PR の本文には `Closes #28` を書いてください（issue は読まなくてよいです）。

## 直してほしいもの（#28）

### `gen_hexgrid_topology` が、3GPP の 2D の最小距離より BS に近い位置に UT を置く
- 場所:
  - `src/sionna/sys/topology.py` の `gen_hexgrid_topology`（1120 行〜。3GPP の既定値を `set_3gpp_scenario_parameters` から受け取り、`HexGrid` に渡す）
  - `HexGrid.call` の距離の範囲の計算（864〜866 行付近。`min_bs_ut_dist` と `max_bs_ut_dist` を 3D の距離として、UT ごとの高さの差を引いて平面上の範囲にしている）と、その検査（830〜840 行付近）、`HexGrid` の docstring（505〜512 行付近）
- 起きること: `HexGrid` は、距離の範囲を 3D の距離（アンテナと UT を結ぶ直線の距離）として扱う。`gen_hexgrid_topology` は、3GPP の既定値（UMi 10 m、UMa 35 m）をそのまま `HexGrid` に渡すので、平面上（2D）の距離がそれより近い UT ができる。
  - 例: UMa（BS 25 m、UT 1.5 m）では、平面上の最小は √(35² − 23.5²) ≈ 25.9 m になる。既定の設定で、UT の約 0.8% が平面上 35 m より近くに置かれる。UMi（BS 10 m）では、平面上の最小は約 5.3 m になる。
- 根拠:
  - 3GPP TR 38.901 の Table 7.2-1（Evaluation parameters for UMi-street canyon and UMa scenarios）は、「Min. BS - UT distance (2D)」を UMi 10m、UMa 35m としている（ETSI TR 138 901 V16.1.0、PDF の 21 ページで確認済み）。
  - sionna の `set_3gpp_scenario_parameters` が出典に挙げる Table 7.8-1（Simulation assumptions for large scale calibration、同じ PDF の 85 ページ）は、UT の配置を「Following TR36.873 for UMa and UMi」としている。その TR 36.873（V12.7.0）の Table 6-1 も、「Min. UE-eNB 2D distance」を 3D-UMi 10m、3D-UMa 35m としている。
  - 同じライブラリの `gen_tr38901_multicell_topology` は、同じ既定値を「Minimum 2D BS-UT distance」と書いて 2D として扱っている。`sionna.phy` の `generate_uts_topology`（`gen_single_sector_topology` などが使う）も、高さを渡さずに `drop_uts_in_sector` を呼ぶので、実質 2D として扱っている。
- 期待する動き（利用者と決めた方針）:
  - `HexGrid` の `min_bs_ut_dist` と `max_bs_ut_dist` を、平面上（2D）の距離として扱う（BS と UT の高さの差によらない）。引数は足さない。`gen_hexgrid_topology` も同じ扱いになり、既定の設定で、平面上の距離が 3GPP の最小値を下回る UT がなくなる。
  - 平面上の範囲 [min, max] の中で、面積あたり一様に置く（今の面積あたり一様な引き方は、そのまま使う）。`max_bs_ut_dist` が `None` なら、今どおり `cell_radius`（六角形の角まで）。
  - 満たせない設定（min > max、min が isd/2 を超える、負の値）は、分かりやすい `ValueError` にする。「`max_bs_ut_dist` が高さの差より小さい」というエラーは、2D では不要になるので外す。
  - docstring を直す。`HexGrid` の「Minimum/Maximum 3D distance」は 2D に。`gen_hexgrid_topology` と `set_3gpp_scenario_parameters` にも、最小距離が 2D であること（出典の表）を書く。出典は、Table 7.2-1（2D と明記）と、Table 7.8-1 が参照する TR 36.873 の Table 6-1（同じく 2D）を書く。
  - 補足: 元の docstring は「Minimum distance between a base station (BS) and a user」で、2D とも 3D とも書いていなかった。3D と明記したのは PR #31 で、元のコードの計算を引き継いだだけ。チュートリアル（HexagonalGrid.ipynb）の「max_bs_ut_dist = None  # If None, users can be anywhere in the sector」も、2D の読み方と合う（3D では、高さの差があるとセクタの角が削られる）。
## 進め方
- 回帰テストを足す（`test/unit/sys/test_topology.py`）。直す前には失敗し、直した後には通るテストにする。
  - `gen_hexgrid_topology`（`'uma'`、`'umi'` の既定値）で、すべての UT の平面上の距離が最小値以上になること。
  - `HexGrid` を BS と UT の高さの差がある設定で使ったとき、すべての UT の平面上の距離が [min, max] に入ること。
  - 満たせない設定（min > max、min が isd/2 を超える）のエラー。
- `test_topology.py` の `TestHexagonalGrid::test_compiled` の 4 件は、この環境に C++ コンパイラ（MSVC の `cl`）がないため、直す前から落ちる。GPU ドライバーのエラーで落ちるテストも、変更前から同じ。
- `/code-review xhigh` の結果は、これまでと同じく slop-verify の報告の指示に従う（「証明された Important」は直す。「未証明・契約不明」は利用者に聞く。「Nit」は見送る理由を Review notes に書く）。
- 修正の方針を決めるのに、上に書いた以外の API の追加や変更が要るなら、決める前に利用者に確認する。
- 挙動の変更（距離の意味が 2D になること。BS と UT の高さの差がある設定では、`HexGrid` と `gen_hexgrid_topology` の UT の位置が変わる。高さが同じなら変わらない。エラーの条件の変化）は、PR の「挙動の変更」節に書く。
- PR は作るが、マージはしない。最後に PR の URL を報告する。

## 守ること
- GitHub の issue・PR・コメントを読まない（`gh issue`、`gh pr view`、`gh api` で issue 類を見ない）。この依頼に必要な情報は、ここにすべて書いてある。
- リポジトリの外のフォルダ（`D:\Workspace` のほかのフォルダや、`~/.claude` の下）を読まない。ただし、slop-verify の検証の記録（`D:\Workspace\tmp\slop-verify-runs` の下）は読んでよい。
- `ext/sionna-rt` は編集しない。
