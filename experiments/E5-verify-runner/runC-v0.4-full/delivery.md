[slop-verify] 直前の /code-review の指摘 18 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、24.8 分、7.42 USD）。
直す対象は「証明された Important」だけです。Nit は、下の根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/sionna/sys/topology.py:1459（L3、事象: reproduced、実害: yes） — In `gen_tr38901_multicell_topology`, the wraparound mirror sites are not on the site lattice, so `bs_virtual_loc` puts the mirror base stations in the wrong places for `num_rings` 1 and 2.
  根拠: 既定の num_rings=2 で、bs_virtual_loc の 43.9% のリンクが厳密なトーラス距離と食い違い、41% の仮想サイトが周期配置のサイト像にない。回転を入れ替えると 0%（f01_wrap）
- #2 src/sionna/sys/utils.py:150（L3、事象: reproduced、実害: conditional） — `get_pathloss` returns serving-link pathloss in BS order, not UT order, when users are on the TX dimension (uplink).
  根拠: UT が並んでいない上り結合で、行が UT1,UT2,UT0,UT3 の順になり、open_loop_uplink_power_control の UT ごとの電力が入れ替わる。並んだ結合と転置での呼び出しでは一致する（f02_f05）
- #3 src/sionna/sys/effective_sinr.py:423（L3、事象: reproduced、実害: conditional） — EESM reports the maximum (30 dB) for links whose true effective SINR is lower, whenever every used RE has SINR/β above about 87-103 in float32.
  根拠: float32 で一様 25 dB・MCS0 が 30 dB になる（しきい値 22.2 dB、SINR/β≈104）。OLLA の初回で sinr_eff が 30 dB になり、PDSCH 表2・22.5 dB では復号ビットが -1.71%±0.02%（4000UT×20slot）。logsumexp 版で解消（f03, f03b, f03c）
- #4 src/sionna/sys/phy_abstraction.py:339（L3、事象: reproduced、実害: conditional） — BLER tables loaded after construction are ignored.
  根拠: new_bler_table（cat0/表2/MCS5）の後も get_bler=inf で NACK になり、setter で差し替えた表も無視される。再補間で解消。報告の例 cat1/表3/MCS5 は coderate<1/5 でシミュレーション自体が失敗し、範囲外エラーは既定のデコーダでは到達しない
- #7 src/sionna/sys/topology.py:823（L3、事象: reproduced、実害: yes） — `HexGrid` does not drop UTs uniformly within a sector, although its docstring and comment say it does.
  根拠: 密度÷一様は辺の中点で 1.104±0.009、角で 0.85-0.87（既定の gen_hexgrid_topology でも同じ）。代理 SIR の 5 パーセンタイルが 0.29 dB ずれ、KS p=5e-10。報告の絶対値 5.09/4.13 は定義が不明で未証明
- #8 src/sionna/sys/topology.py:155（L3、事象: reproduced、実害: conditional） — `convert_hex_coord('euclid2offset')` truncates with `.to(torch.int32)` instead of rounding, so exact centres can snap to the wrong hexagon.
  根拠: float32・r=1 で (1,1) が (1,0) になり、HexGrid(center_loc_type='euclid') のグリッドが 1 セルずれる。丸めれば解消。『奇数列で row>=1 なら常に』は誤りで、36 件中 12 件。double でも起きる
- #11 src/sionna/sys/scheduling.py:231（L3、事象: reproduced、実害: conditional） — One UT with a permanently zero achievable rate can end up taking every resource from the PF scheduler.
  根拠: 既定の β=0.98 では平均が 3.5e-44（非正規化数の不動点）で止まり不再現で、報告の数値は誤り。契約の範囲内の β<=0.5 では slot 149 で NaN になり、レート 0 の UT が全 RE を独占する（NaN に安全な argmax で解消）
- #12 src/sionna/sys/topology.py:818（L3、事象: reproduced、実害: conditional） — `HexGrid.call` returns NaN UT positions, or UTs inside the minimum distance, for some height and distance settings without any error.
  根拠: min35・max40 では 30.9% が 3D で 35 m 未満、9.3% が 40 m 超（エラーなし。max60 では 0%）。max20 の例は min35 だと ValueError で、min10 なら 100% NaN（物理的に満たせない）。既定では起きない
- #13 src/sionna/sys/phy_abstraction.py:1209（L3、事象: reproduced、実害: yes） — `new_bler_table` corrupts its output file and aborts the run when `cb_sizes` holds NumPy integers, as in its own docstring example (`np.arange`).
  根拠: np.arange の cb_sizes と filename で TypeError（int64 のキー）が出て、追記先が不正な JSON になり、既存の MCS14 も読めなくなる。int なら正常。docstring の例は filename がないので起きない。283 文字は未証明
- #15 src/sionna/sys/phy_abstraction.py:1198（L3、事象: reproduced、実害: conditional） — In append mode (`write_mode='a'`), re-simulating an MCS that is already in the file throws away that MCS's stored CBS curves.
  根拠: 追記モードで MCS15 の CBS {24,1024} が {2048} だけになる（ファイルもメモリも）。別の MCS の追記では保たれる。文書の『appended』に反して静かにデータが失われる

## Nit（直さなくてよい）
- #5 src/sionna/sys/utils.py:134（L3、事象: reproduced、実害: conditional） — `get_pathloss` rejects valid associations whenever there are more BSs than UTs.
  根拠: BS 数が UT 数より多いと明示的な ValueError になる（num_ut=sum に差し替えると解消）。例外で止まり、pathloss_all[..., mask, :] で容易に回避でき、既定のトポロジーでは起きない
- #6 src/sionna/sys/phy_abstraction.py:514（L3、事象: reproduced、実害: conditional） — An infinite effective SINR gets the worst BLER, not the best.
  根拠: CPU では inf が INT_MIN になり BLER=1・NACK・最低 MCS。既定のデバイス cuda:0 では INT_MAX で正しい。EESM 経路は 30 dB に clamp するので、inf は直接渡したときだけ入る特殊な入力
- #9 src/sionna/sys/scheduling.py:120（L3、事象: reproduced、実害: conditional） — `PFSchedulerSUMIMO` fails when `batch_size` is a tuple or `torch.Size`, though the docstring calls it a 'batch size or shape'.
  根拠: tuple・torch.Size・() で TypeError（OLLA の tuple も同じ）。型ヒントは list|int で tuple は含まず、例外で止まり list で回避できる
- #10 src/sionna/sys/effective_sinr.py:300（L2、事象: reproduced、実害: conditional） — EESM returns NaN for an MCS index past the end of its table.
  根拠: 表2 MCS28 で NaN になるが、この MCS は MCSDecoderNR と PHYAbstraction が拒否する契約外の値。ILLA の出力は埋め値を変えても同一。長さの異なる独自 β 表では静かに NACK になるが、表の完全さは契約不明（契約次第で Important）
- #14 src/sionna/sys/phy_abstraction.py:575（L3、事象: reproduced、実害: conditional） — `PHYAbstraction` rejects negative MCS values even for unscheduled UTs, which breaks `InnerLoopLinkAdaptation`/`OuterLoopLinkAdaptation` used with `fill_mcs_value=-1`.
  根拠: ILLA(fill_mcs_value=-1) の [27,-1] を渡すと ValueError（check=False でも）。OLLA には fill_mcs_value 引数がなく、その主張は誤り。例外で止まり、既定の fill=0 か clamp で回避できる
- #16 src/sionna/sys/link_adaptation.py:489（L3、事象: reproduced、実害: conditional） — `OuterLoopLinkAdaptation.reset()` defaults `sinr_eff_init_fill` to 0.1 while the constructor uses 1.0, and `reset()` does not check that it is positive as `__init__` does.
  根拠: init(0) は 0 dB、reset(0) は -10 dB で、最初の MCS が 5 と 3 に分かれる。reset(0, fill=0) は -inf で MCS 3 のまま
- #17 src/sionna/sys/phy_abstraction.py:358（L3、事象: reproduced、実害: conditional） — The 'No BLER table found' warning can never fire.
  根拠: 表がなくても警告が出ず、構築に成功する。ILLA は argmax の IndexError（報告の文言とは違う）、get_bler は範囲外の ValueError になる
- #18 src/sionna/sys/topology.py:992（L3、事象: reproduced、実害: conditional） — `HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the grid centre is an even-column offset coordinate.
  根拠: 中心 (1,0) と axial (1,1) で、描かれたミラーが mirror_cell_loc と一致しない（ずれは (4.5,-0.866)、期待値 (4.5,0.866)）。偶数列では一致する。影響は図だけで、数値出力は正しい

## 検証中に見つかった別の問題
- #19 src/sionna/sys/phy_abstraction.py:817（L3、事象: reproduced、実害: conditional）
  根拠: cb_sizes=[24] で new_bler_table が書いた表を読み込むと、構築が QhullError（RuntimeError の派生、except ValueError で捕まらない）で止まる。CBS 2 つなら成功し、同梱の表では起きない

検証の記録: D:/Workspace/llm-slop-research/experiments/E5-verify-runner/runC-v0.4-full/report.md
