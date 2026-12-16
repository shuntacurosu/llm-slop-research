<!-- sent to: verify_1 [1a2097] at 2026-12-16T13:24:28.856Z -->
予備試験の結果を受け取りました。同じ方針 v0.1（外枠と検証基準は予備試験のメッセージのとおり）で、残り 9 件を検証してください。出力は同じ report.md に追記してください（報告の原文は以下）。

# 今回の対象（残り 9 件）

レビュー対象: src/sionna/sys 全体（commit e1a72816）。レビューは全件を重要度 important と報告している。
以下は報告の原文。

### 項目 1（分類: A. 計算結果が静かに狂うもの（優先度高））
**1. wraparound の仮想 BS 位置がずれる** — `src/sionna/sys/topology.py:1459`
`gen_tr38901_multicell_topology` のリング数 1 と 2（既定値）で起きる。原因は `_tr38901_wrap_vectors` の回転の向きで、1 リングは本来 90° 回すべきところを回しておらず、2 リングは逆に余分に 90° 回している。最も近い隣接サイトまでの距離が 1.0·ISD にならず、1 リングで 0.78·ISD、2 リングで 0.907·ISD になる。このためキャリブレーション用の結合損失や SIR/SINR がずれる。
修正案: 1 リング側を 90° 回転し、2 リング側の回転を外す。各ラップベクトルが `(isd, 0)` と `(isd/2, isd·√3/2)` の整数結合になっていることを確かめるテストを追加する。

### 項目 2（分類: A. 計算結果が静かに狂うもの（優先度高））
**2. `get_pathloss` の対応付けチェックが間違っている** — `src/sionna/sys/utils.py:134`
`num_ut = max(shape)` で UT 数を決め、行列全体の和しか見ていない。そのため UT 数が BS 数より少ないと、正しい対応付け（例: DL で `[[1,0,0],[0,0,1]]`）がエラーになる。逆に `[[1,1],[0,0]]` のように 1 人の UT にリンクが 2 本ある不正な行列は通ってしまう。
修正案: UT がどちらの軸かを明示し、UT ごとに和が 1 になることを検査する。

### 項目 3（分類: A. 計算結果が静かに狂うもの（優先度高））
**3. 上りリンクで `pathloss_serving_tx` の UT の並び順が入れ替わる** — `src/sionna/sys/utils.py:146`
リンクを受信側（BS）優先の順で集めているため、1 つの BS が離れた番号の UT を担当すると並びが崩れる。例えば `[[1,0,1,0],[0,1,0,1]]` では `[PL0, PL2, PL1, PL3]` の順で返る。その結果 `open_loop_uplink_power_control` が別の UT のパスロスを使う。

### 項目 4（分類: A. 計算結果が静かに狂うもの（優先度高））
**4. BLER テーブルを差し替えても補間テンソルが作り直されない** — `src/sionna/sys/phy_abstraction.py:339`（マージ処理は 1243 行目付近）
`bler_table_filenames` を再代入したときも、`new_bler_table` でマージしたときも、`_interpolate_bler` / `_interpolate_snr` が呼ばれない。テーブルの形が変わると範囲外インデックスのエラーになり、形が同じだと古い値がそのまま使われる。

### 項目 6（分類: A. 計算結果が静かに狂うもの（優先度高））
**6. `euclid2offset` が隣の六角形を返すことがある** — `src/sionna/sys/topology.py:155`
最も近い六角形に丸めずに int32 で切り捨てているうえ、偶奇判定に丸める前の値を使っている。例えば r=1/3 のとき、(1.4999, 0.2887) が本来の (3,0) ではなく (2,0) に割り当てられる。

### 項目 7（分類: A. 計算結果が静かに狂うもの（優先度高））
**7. `HexGrid` がエラーにならずに NaN の UT 位置を返す** — `src/sionna/sys/topology.py:788`
`r_max2 = max_bs_ut_dist² - cell_ut_max_dist_z²` が負になる入力を検査していない。例: `isd=500, cell_height=25, min/max_bs_ut_dist=10/20, max_ut_height=22.5`。

### 項目 9（分類: B. データ消失・クラッシュ）
**9. `write_mode='a'` で既存の MCS の CBS 結果が消える** — `src/sionna/sys/phy_abstraction.py:1196`
既存の MCS を再シミュレーションすると、その MCS のエントリが `{'CBS': {}, ...}` で丸ごと置き換えられる。数時間かかる Monte-Carlo の結果が失われうる。

### 項目 10（分類: B. データ消失・クラッシュ）
**10. `batch_size` にタプルや `torch.Size` を渡すとクラッシュする** — `src/sionna/sys/scheduling.py:120` / `src/sionna/sys/link_adaptation.py:438`
`PFSchedulerSUMIMO` と `OuterLoopLinkAdaptation` の両方で起きる。ドキュメント上は "batch size or shape" として受け付けることになっている。

### 項目 11（分類: C. API の挙動）
**11. `TransportBlockNR` サブクラスの `call` が無視される** — `src/sionna/sys/phy_abstraction.py:275`
`TransportBlockNR` のインスタンスであれば必ず高速パスに回すため、`call` をオーバーライドしても警告なしに無視される。
