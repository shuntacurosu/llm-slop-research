[slop-verify] 直前の /code-review の指摘 24 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、38.6 分、費用不明）。
注意: 検証の点検を通っていません（状態: invalid）。{"claudeJson":"unreadable: Unexpected end of JSON input","head":true,"changedOutsideOutdir":[],"verdictProblems":[],"missingIds":[]}
直す対象は「証明された Important」だけです。Nit は、下の根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/sionna/sys/topology.py:1459（L3、事象: reproduced、実害: yes） — `gen_tr38901_multicell_topology` produces wrong wraparound virtual BS locations for both `num_rings=1` and `num_rings=2` (2 is the default).
  根拠: 両分岐とも6本のwrapベクトルがすべてサイト格子から外れる。既定のnum_rings=2 UMiでbs_virtual_locの41%が格子外、リンクの43%が正しい2通りの敷き詰め(A/B)のどちらとも違い、distance_2dの誤差は最大415m。8%のUTで実在しない像が本当の最寄りサイトより近くに現れる。対照パッチは全リンクで正解と一致(A1/f1_wraparound, f1_channel)
- #2 src/sionna/sys/utils.py:146（L3、事象: reproduced、実害: conditional） — In uplink, `get_pathloss` returns `pathloss_serving_tx` in BS order, not UT order.
  根拠: 連続でない uplink の割り当て（契約の範囲内。例: 最も強い BS に接続）では、出力が rx-major（BS 順）になり、UT 順にならない。get_pathloss→open_loop_uplink_power_control の受信電力が P0=-90 dBm から ±9 dB ずれる（対照パッチでは全員 -90）。tutorial の連続な割り当てと downlink では起きない。修正案は、正方の置換行列では方向の引数なしに直せない。コメント・テスト（rx-major）と docstring（num_ut 軸）が食い違う
- #3 src/sionna/sys/topology.py:155（L3、事象: reproduced、実害: conditional） — `convert_hex_coord(..., 'euclid2offset')` truncates with `.to(torch.int32)` instead of rounding.
  根拠: R=0.7、offset(1,3)でrow=2.999999762が2に切り捨てられ、Hexagon/HexGrid/euclid2axialが隣のセルにずれる。HexGrid(isd=10√3, euclid(30,0))も(15,8.66)に置かれる。ランダムな半径の9.4%で失敗し、丸めると0件。既定の経路はeuclidを通らない。件数84は半径の集合が不明で未証明
- #4 src/sionna/sys/phy_abstraction.py:1243（L3、事象: reproduced、実害: yes） — BLER tables that `new_bler_table` merges in, or that are loaded later through the `bler_table_filenames` setter (lines 339-366), are never re-interpolated.
  根拠: new_bler_table/setter後も_bler_table_interpは不変(exp4): 既定表+PUSCH t1 MCS28で30dBでもbler=inf・HARQ常に0・ILLA/OLLAは27を選ぶ。再補間の対照で28・ACK。空表から始めるとcallがValueError
- #6 src/sionna/sys/topology.py:788（L3、事象: reproduced、実害: conditional） — `HexGrid.call` never checks that `r_max2 >= r_min2 >= 0`.
  根拠: UMa, UT高1.5-22.5, min35/max40でgen_hexgrid_topologyのut_locの40.9%が3D距離[35,40]を外れる（<35が31.7%、>40が9.3%。2Dでは100%<35）。高さごとに条件を満たす環状域はあるのに検証も例外もない。max<23.5のNaNは幾何的に満たせない設定で、NaNになるのはx,yだけ（zは正常）。既定の高さ(1.5-1.5)では起きない
- #7 src/sionna/sys/phy_abstraction.py:1205（L3、事象: reproduced、実害: yes） — `new_bler_table` with a `filename` crashes mid-write when `cb_sizes` is a numpy array, as in the docstring example `np.arange(24, 8448, 1000)`.
  根拠: cb_sizes=np.arange(...)とfilenameでjson.dumpがTypeError(np.int64キー)、ファイルは途中までのJSON。write_mode='a'では既存カテゴリの表が消える(BLER配列4→2)。docstringの例そのものはfilenameが無いので落ちない。SNRのfloat化は不要
- #12 src/sionna/sys/topology.py:810（L3、事象: reproduced、実害: yes） — `HexGrid.call` does not drop UTs uniformly over each sector, although the docstring says it does.
  根拠: 既定のHexGrid/gen_hexgrid_topologyで、docstringが「一様」とするut_locが角度方向に偏る。P(|α|<π/12)=0.5004±0.0002（一様なら0.4640、z=106）、密度比は1.317±0.004（理論値4/3）。tanαを一様に引くパッチで1.000±0.003に戻る。下流の幾何SIR proxyへの影響は+0.056dB（z=21）と小さい
- #13 src/sionna/sys/phy_abstraction.py:817（L3、事象: reproduced、実害: conditional） — Building `PHYAbstraction` crashes when a loaded BLER table has a single CBS for some MCS, instead of warning and skipping.
  根拠: QhullError(RuntimeError)がexcept ValueErrorで捕まらず構築が止まる。CBSが1つの表に加え、tutorialと同じ設定にMCS 2を加えてBLERが全部0になる表でも再現。捕捉を(ValueError, RuntimeError)に広げる対照で構築が通る(B2/v13*.out)
- #14 src/sionna/sys/topology.py:632（L3、事象: reproduced、実害: conditional） — Changing `cell_radius` or `isd` (line 649) on a `HexGrid` built with `center_loc_type='euclid'` moves the whole grid, while `center_loc` still reports the old center.
  根拠: cell_radiusを10→20にするとcell_loc[0]=(60,0)、center_locは(30,0)のまま、新規作成は(30,17.32)。cell_loc・mirror_cell_loc・wraparound距離・call()のUT位置が新規作成と食い違い、center_locのdocstring『グリッド中心』(topology.py:583)とも矛盾。_compute_gridを呼ぶ対照で一致。テストの契約(変更後==新規)はoffset中心だけを検査

## Nit（直さなくてよい）
- #5 src/sionna/sys/scheduling.py:120（L3、事象: reproduced、実害: conditional） — `PFSchedulerSUMIMO` crashes for `batch_size` passed as a tuple or `torch.Size`.
  根拠: tuple/torch.Size は PF では call で、OLLA では __init__ で TypeError。() と np.int64・0-d tensor は PF の __init__ で TypeError。型ヒントは List[int]|int（OLLA は int|list）で、docstring の「shape」と食い違うため契約不明。例外停止で、list() で包めば容易に回避できる
- #8 src/sionna/sys/link_adaptation.py:489（L3、事象: reproduced、実害: conditional） — `OuterLoopLinkAdaptation.reset()` defaults `sinr_eff_init_fill` to 0.1 (-10 dB), but the constructor defaults to 1.0 (0 dB).
  根拠: reset(sinr_eff_init=0.) は -10 dB で、新しく作ったときの 0 dB と違い、最初のスロットの MCS が 5→3 になる。引数なしの reset()（tutorial の経路）では同じ。reset のシグネチャが 0.1 を明示しているので、契約不明（契約次第で Important）。報告の例 reset(sinr_eff_init_fill=0) 単独では -inf にならない（init≤0 と一緒のときだけ）
- #9 src/sionna/sys/phy_abstraction.py:514（L3、事象: reproduced、実害: conditional） — `get_idx_from_grid` casts to int32 before it clamps.
  根拠: CPUでのみ再現(CUDAは飽和変換でidx350): sinr_eff=+infを直接渡すとBLER=1.0/全NACK/ILLA MCS3、パッチで解消。sinr経路はEESMが30dBにclampし到達せず、+infは物理的に満たせない入力で契約不明→Nit(契約次第でImportant)。NaN部分は実害なし
- #10 src/sionna/sys/phy_abstraction.py:275（L3、事象: reproduced、実害: conditional） — Any `TransportBlockNR` subclass is routed to `transport_block_fun.transport_block_size`, which bypasses the subclass's overridden `call`.
  根拠: TransportBlockNRサブクラスの上書きcallは呼ばれずdecoded_bits/TBLERが3GPP値のまま(4352/0.0 vs 期待24/0.1176)、type判定パッチで解消。具象クラスの継承は文書化された拡張点でなく契約不明(TransportBlock直接継承なら正常)→Nit(契約次第でImportant)
- #11 src/sionna/sys/utils.py:134（L3、事象: reproduced、実害: conditional） — `get_pathloss` validates the association with `num_ut = max(shape)` and a total-sum check.
  根拠: BS が UT より多い正しい割り当て（例 [[1,0,0],[0,1,0]]）は ValueError で止まる（num_ut ≥ num_bs の標準の経路では起きず、association=None で回避できる）。誤った入力を通すのは契約外の入力のときだけ。報告の例 [[1,1],[0,0]] は uplink として読めば正しい割り当てで、方向の引数がないので判定できない
- #15 src/sionna/sys/phy_abstraction.py:1133（L3、事象: reproduced、実害: conditional） — `new_bler_table` creates an empty `{'MCS': {}}` placeholder for each table index (and `{'index': {}}` per category) before any simulation succeeds.
  根拠: 空の{'MCS':{}}がファイルに残り、単体で読むとmax()でValueError(有効MCSのPDSCH t3 MCS0,1でも再現)。ファイルに残るのは失敗するtableが先のときだけ。元のオブジェクトが落ちるのはそのtableが無いときだけ。例外のみで回避は容易
- #16 src/sionna/sys/phy_abstraction.py:575（L3、事象: reproduced、実害: conditional） — The docs promise that `get_bler` returns `inf` for any (category, table, MCS) combination without BLER data.
  根拠: PUSCH_table1だけを読むとcat1・table2・MCS28でget_bler/call/ILLAがValueError(文書はinfを約束)。既定の読み込みでは有効な226通りすべてで起きない。infで埋める対照で解消。一部の表だけを読む使い方でだけ起き、例外で止まり回避は容易
- #17 src/sionna/sys/phy_abstraction.py:733（L3、事象: reproduced、実害: conditional） — `_interpolate_bler` passes the CBS keys in dict insertion order and `SNR_db` as stored to `RectBivariateSpline`, which requires strictly increasing coordinates.
  根拠: 昇順でないCBS/SNRで'x/y must be strictly increasing'の警告、BLER=inf、ILLA=-1。並べ替えの対照で解消。既定のearly_stopでは報告の例がQhullErrorになる。構築時に警告が出るので静かではなく、入力も特殊
- #18 src/sionna/sys/effective_sinr.py:300（L2、事象: reproduced、実害: none） — `EESM` zero-pads `beta_tensor` for tables shorter than the longest one, and `mcs_index` is never range-checked.
  根拠: eesm(mcs=28,table=2)はbeta=0でNaN。ILLA内部のMCS28候補もNaNだがBLER=infで選ばれず、beta差し替えの対照でILLA出力は完全一致。table2のMCS28は3GPPに存在せずMCSDecoderNR/PHYAbstraction(既定check)はValueError→契約外のみ
- #19 src/sionna/sys/phy_abstraction.py:358（L3、事象: reproduced、実害: conditional） — The 'No BLER table found' warning can never fire, because `_bler_table` is initialized to `{'category': {}}` and so never equals `{}`.
  根拠: DeepUpdateDict({'category':{}})=={}がFalseなので警告は出ない。[]を渡すと警告なしに構築でき、最初のcallが'indices out of bounds'で止まる。条件を直す対照で警告が出る。診断だけの問題
- #20 src/sionna/sys/topology.py:992（L3、事象: reproduced、実害: conditional） — `HexGrid.show(show_mirrors=True)` draws the mirror grids in the wrong place unless the center is offset (0,0).
  根拠: show()が描く鏡像中心は、奇数列のoffset中心・axial(2,0)・euclid(30,0)でmirror_cell_locと食い違う。偶数列のoffset中心は正しく描かれ、『(0,0)以外すべて』は言い過ぎ。誤るのは図だけで数値出力は正しい
- #21 src/sionna/sys/phy_abstraction.py:869（L3、事象: reproduced、実害: conditional） — `validate_bler_table` requires each MCS entry to have exactly the keys `{'CBS','SNR_db'}`.
  根拠: EbN0_dbを含むJSONはValueError『Keys must be [CBS, SNR_db]』。docstring(396-397)は実際の内容と合わない(new_bler_tableも同梱の表もこのキーを持たない)。契約不明、例外で止まり回避は容易
- #22 src/sionna/sys/phy_abstraction.py:1082（L3、事象: reproduced、実害: conditional） — `new_bler_table(filename_log=...)` configures logging with `logging.basicConfig(filename=..., filemode='w', level=INFO)`, which does nothing once the root logger has handlers.
  根拠: 2回目のfilename_log='b.log'でb.logが作られず出力はa.logへ、設定済みロガーではファイルが作られない、ルートがINFOのFileHandlerになり他モジュールのログも入る。force=Trueの対照で解消。ログだけで計算結果は不変
- #23 src/sionna/sys/link_adaptation.py:193（L2、事象: reproduced、実害: none） — `InnerLoopLinkAdaptation` accepts `sinr` together with `num_allocated_re` (the XOR check passes when `sinr_eff` is None).
  根拠: illa(sinr=,num_allocated_re=)はXOR検査を通りutils.py:58から別仕様のValueError。例外停止で回避容易、同時指定はdocstringに記載なく契約不明。sinr+sinr_effはsinr_effを静かに無視
- #24 src/sionna/sys/topology.py:877（L2、事象: reproduced、実害: unproven） — `HexGrid` documents `wraparound_dist` as the distance 'in the X-Y plane', but the code takes the 3D norm of UT positions (with height) minus mirror cell positions (with `cell_height`).
  根拠: wraparound_distは3Dノルム（例: 水平10mで25.539m。2D化パッチで10.0m）。ただしmirror_cell_per_ut_locのdocstringとテストは3D前提で、契約が食い違う。ライブラリ内に利用箇所はなく（gen_hexgrid_topologyは捨てる）、mirrorの選択は2Dでも3Dでも同じ。高さの二重計上は未証明。契約次第でImportant

## 検証中に見つかった別の問題
- #25 src/sionna/sys/topology.py:785（L2、事象: reproduced、実害: unproven）
  根拠: HexGridはmin_bs_ut_distを3D距離として扱う。既定のgen_hexgrid_topologyで2D最小距離がUMi 5.32m(<10m)、UMa 26.0m(<35m)になる。同じファイルのgen_tr38901系(topology.py:1803)は同じ既定値を『2D最小距離』と書いている。HexGrid側のdocstringに2D/3Dの記載はなく、契約不明。契約次第でImportant
- #26 src/sionna/sys/phy_abstraction.py:1205（L3、事象: reproduced、実害: conditional）
  根拠: snr_dbsが降順で既定のearly_stopのとき、シミュレーションしていないSNR点がBLER=0として記録される(0 dB: early_stop=Trueで0.0、Falseで1.0)。SNRの順序はどこにも書かれておらず契約不明(契約次第でImportant)
- #27 src/sionna/sys/phy_abstraction.py:607（L2、事象: reproduced、実害: conditional）
  根拠: PHYAbstraction.callはsinrとnum_allocated_reの同時指定を受け付けnum_allocated_reを再計算で上書き(num_allocated_re=0でもHARQ=1)。同時指定は契約不明→Nit(契約次第でImportant)、対照実験なし

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261217-113021-d593/report.md
