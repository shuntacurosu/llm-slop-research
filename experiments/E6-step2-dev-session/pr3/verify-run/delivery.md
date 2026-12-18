[slop-verify] 直前の /code-review の指摘 8 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、14.6 分、3.51 USD）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #3 src/sionna/phy/channel/utils.py:1073（L3、事象: reproduced、実害: yes） — `drop_uts_in_sector`, which `generate_uts_topology(drop_area='sector')` uses, still drops UTs non-uniformly by area.
  根拠: f3_sector_uniform.py: gen_single_sector_topology(umi) の既定値で、法線から 15° 以内が 50.25±0.11%（一様なら 46.38%）、角の密度比 0.80。面積で alpha を引く対照では 46.36% と 1.00 になる。docstring の『uniformly』と食い違う。平均距離は −0.30 m（5.6 SE）
- #4 src/sionna/sys/topology.py:1071（L3、事象: reproduced、実害: yes） — `HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the center is offset (0,0).
  根拠: f4_show_mirrors.py: 図の 6 角形の中心と mirror_cell_loc を比べると、offset (1,0) で 4/6 が 17.32 m、euclid (30,0) で 6/6 が 420 m ずれる。euclid の中心を渡す対照では 0 m。offset の偶数列（例: (2,1)）は正しく描かれる。数値の出力は正しく、誤りは図だけ。BASE も同じ

## 未証明・契約不明（人の判断が必要）
- #2 src/sionna/sys/topology.py:847（L2、事象: reproduced、実害: conditional、契約不明） — `gen_hexgrid_topology` places UMa UTs closer than the 3GPP minimum 2D distance of 35 m, down to about 26 m.
  根拠: f2_min2d*.py: uma の既定値で 2D 最小 25.943 m、0.825±0.014%（解析値 0.809%）が 35 m 未満。BASE も同じで、以前からある問題。set_3gpp_scenario_parameters は 2D と書いておらず、3GPP の表が 2D かは確認できなかった（L0）。gen_single_sector_topology は同じ既定値を 2D として使う。契約次第で Important
- #5 src/sionna/sys/topology.py:847（L2、事象: reproduced、実害: conditional、契約不明） — A negative `min_bs_ut_dist` is accepted without error and acts like the same positive distance.
  根拠: f5_negative_min.py: HEAD では -30 が +30 と同じに働く（30 m 未満が 0%）。BASE では -30 が 0 と同じ（8.25%）なので、以前からある問題ではなく今回の変更で入った退行。clamp を入れた対照で 0 と同じに戻る。負の値が正当かは文書に無い。契約次第で Important
- #8 src/sionna/sys/topology.py:701（L2、事象: reproduced、実害: conditional、契約不明） — Changing `cell_radius` or `isd` now replaces every `Hexagon` in `grid.grid` instead of updating its radius in place.
  根拠: f8_grid_refs.py: HEAD では古い参照が radius 10 と古い座標のまま残る（BASE はその場で更新）。euclid の (30,0) では中心が offset [2,0] から [1,0] に変わる（新しく作ったグリッドと一致）。参照を持ち続ける使い方は文書に無い

## Nit（見送ってよい）
- #1 src/sionna/sys/topology.py:904（L2、事象: reproduced、実害: conditional） — With `torch.set_default_dtype(torch.float64)`, a single-precision HexGrid now returns float64 `ut_loc` and `wraparound_dist`, while `mirror_cell_per_ut_loc` stays float32.
  根拠: f1_dtype.py: 既定 dtype を float64 にすると、HEAD は ut_loc と wrap が float64、mirror が float32（BASE と ones_like 版の対照では 3 つとも float32）。UMa の set_topology から CIR まで通すと complex64 で、標準の下流に実害は無い。set_default_dtype を変える使い方は文書に無い
- #6 src/sionna/sys/topology.py:881（L2、事象: reproduced、実害: none） — UT drops are now several times slower at small and medium sizes.
  根拠: f6_perf*.py: CUDA は BASE 3.26 ms に対し HEAD 13.59 ms（4.2 倍。反復 0 回の対照で 4.10 ms）、カーネル数は 90 から 581。CPU は 1.08〜1.29 倍で、報告の 4.6 倍は再現しない。r_min2 が 0 になるのはチュートリアルの min=0 のときで、3GPP の既定値では 0 より大きい
- #7 src/sionna/sys/topology.py:1216（L2、事象: reproduced、実害: none） — The public `gen_hexgrid_topology` docs still say only 'Minimum/Maximum BS-UT distance [m]'.
  根拠: f7_error_msg.py: docstring の記述は L1 で正しい。uma、isd=40、min=0 で新しいメッセージが出る。報告の例（min が既定値のまま）では先に『min_bs_ut_dist must not exceed max_bs_ut_dist』が出る。BASE は同じ条件で NaN を静かに返していたので、新しい検査は改善

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261218-043110-3e3e/report.md
