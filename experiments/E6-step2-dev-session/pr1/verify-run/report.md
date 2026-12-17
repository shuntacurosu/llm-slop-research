# 検証報告書（slop-verify、対象コミット dfaa152d）

- 確認: `git rev-parse HEAD` = `dfaa152dbd088332e3136dbf948e7b216fb814e7`（一致）。
- 実行環境: `D:/Workspace/sionna-dev/sionna/.claude/worktrees/fix-sys-bugs/.venv/Scripts/python.exe`（Python 3.12.13、torch 2.14.1+cu130、CUDA あり）、`PYTHONPATH=<作業場所>/src`。
  どのスクリプトも冒頭で import 元を出力しており、新しいコードは `<作業場所>\src\sionna\...` から読み込まれている。
- 対照（変更前）: `slop-exp/src_old/` に `src/` を写し、変更された 4 ファイル（`sys/utils.py`、`sys/scheduling.py`、
  `sys/effective_sinr.py`、`sys/power_control.py`）を `HEAD~1` の版に差し替えた。2 通りの使い方をした。
  - スクリプト内で比べるときは、`slop-exp/common.py` の `load_old()` で旧モジュールを単独のモジュールとして読み込む（読み込み元を出力）。
  - チュートリアルを丸ごと動かすときは、`PYTHONPATH=slop-exp/src_old` に切り替える（読み込み元を出力）。
- 追跡されているファイルは変更していない。生成物はすべて `slop-exp/` の下にある。

---

## 指摘 1: `get_pathloss` が正方の `rx_tx_association` で `direction` 無しのとき ValueError（utils.py:154）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 1a | `direction` を渡さないと、正方の対応付けはすべて ValueError になる | 事象 | L2 | 正しい | utils.py:153-158 は形だけで判定している。`exp_pathloss.out`: `[[1]]`、`eye(3)`、3×3 の置換行列のいずれも `ValueError: direction must be specified ...` |
| 1b | 変更前は動いていた。`[[1]]` と単位行列は、どちらの方向でも同じ結果になる | 事象（比較） | L2 | 正しい | `exp_pathloss.out`: 旧版は `ok`。`[[1]]` と `eye(3)` では、新版に `direction="downlink"` / `"uplink"` を渡した出力が旧版と一致（True）。置換行列では uplink の解釈だけ旧版と異なる（旧版は受信機順＝downlink の解釈） |
| 1c | `num_ut_per_sector=1` で End-to-End_Example と Power_Control の各チュートリアルが落ちる | 到達性・影響 | L3 | 正しい | `exp_tutorial_e2e.py`（ノートブックのコードセルをそのまま実行し、パラメータだけ置換）: 新版は downlink・uplink とも cell 31 で ValueError（`exp_tutorial_e2e_dl1.out`、`exp_tutorial_e2e_more.out`）。チュートリアルどおり `torch.compile` を有効にしても同じ（`exp_tutorial_e2e_compile.out`）。旧版は最後まで動いて結果を出す。対照: チュートリアルの `get_pathloss` に `direction` を渡すと新版も動き、TBLER・MCS・TX power・Pathloss の平均が旧版と一致。Power_Control も新版は cell 22（UL）と cell 35（DL）で ValueError、旧版は成功（`exp_tutorial_pc.out`） |
| 1d | 既存のテストは `direction="downlink"` を足さないと通らなくなった | 事象 | L2 | 正しい | `HEAD~1` のテスト（`slop-exp/oldtests/test_sys_utils_old.py`）を新版に対して実行: `test_get_pathloss_with_association` と `test_get_pathloss_batched_and_unbatched_association` の 6 件が同じ ValueError で失敗（`exp_oldtests.out`） |
| 1e | 到達条件 | 到達性 | L2 | 補足 | 既定値（E2E `num_ut_per_sector=10`、Power_Control `5`）では起きない（同じ out ファイル）。`num_ut == num_bs` のときだけ起きる |
| 1f | 修正案: 対称行列なら `direction` なしで受け付け、それ以外は警告して旧動作に戻す | 修正案 | L1 | 未評価（参考） | 推論: 対称性での判定で `[[1]]` と単位行列は救える。ただし一般の置換行列で旧動作（受信機順）に戻すと、uplink の利用者には黙って downlink の解釈を返すことになる |
| 1g | 重要度 important | 重要度 | — | 部分的に正しい | 下記 |

- 事象: 再現（L3）。実害: 条件付き。`num_ut == num_bs` のときに例外で停止する。結果が静かに誤るわけではない。
- 契約: 新しい docstring（utils.py:85-93）は「`num_rx == num_tx` のときは指定が必要」と明記している。チュートリアルの既定値は正方ではない。
- 証明にもとづく重要度: **Nit**。
  - 例外で止まり、メッセージが原因（`direction` の指定）をそのまま示すので、回避は容易（1c の対照で、`direction` を渡すだけで旧版と同じ結果になることを確認）。
  - 既定・標準の設定（チュートリアルの既定値）では起きず、`num_ut == num_bs` という特定の設定でだけ起きる。
  - ただし、既存の呼び出し側を壊す後方互換性の変更ではある。チュートリアルを `num_ut_per_sector=1` で使う利用者は止まる。チュートリアル側にも `direction` を渡すよう直すのが望ましい。
- 報告との差: important → Nit。

## 指摘 2: `h_freq` と形が合わない対応付けが黙ってブロードキャストされる（utils.py:183）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 2a | num_rx=4・num_tx=2 の `h_freq` に `[[0,1]]` と `direction='downlink'` を渡すと、形 `[...,4,n_sym]` で全受信機に BS1 の pathloss が返り、エラーにならない | 事象 | L2 | 正しい | `exp_pathloss.out`: `serving shape (2, 4, 3)`、`all rows equal pathloss_all[..., r, 1, :]: True`。uplink でも同じ（`[[1],[0]]` と `direction='uplink'` → `(2, 4, 3)`） |
| 2b | 原因は utils.py:183-185 の `reshape(-1,1,1).expand(...)` によるブロードキャスト | 原因 | L2 | 正しい | 対照: 形の検査を足した版は ValueError になる。行数が 1 以外で合わない場合（3 行と 4）は `expand` が RuntimeError を出す。広げられるのは 1 行のときだけ |
| 2c | `h_freq` の num_tx より BS 列が少ない対応付けも受け付けられる | 事象 | L2 | 部分的に正しい | 新版が受け付けるのは事実。ただし旧版も受け付けており、旧版の値は対応付けと合わない（`old serving == pathloss[u, assoc-col]: False`）。新版の値は合う（True）。この部分は退行ではなく、むしろ改善 |
| 2d | 旧版の `sum == max(shape)` は `[[0,1]]` などを拒否していた | 事象（比較） | L2 | 正しい | 旧版は `[[0,1]]` で ValueError |
| 2e | 到達性 | 到達性 | L1/L2 | 補足 | docstring は `rx_tx_association: [num_rx, num_tx]`（utils.py:79）と定めており、形の不一致は契約外。さらに 1 行の場合は、形からの推定と逆の `direction` を明示したときだけ起きる（`direction=None` なら uplink と推定されて ValueError。`exp_pathloss.out`） |

- 事象: 再現（L2）。実害: 条件付き（契約外の入力でだけ、静かに誤った値になる）。
- 重要度: **Nit**（契約外の入力）。報告との差: important → Nit。

## 指摘 3: 全ユーザのレートが 0 のリソースを UT0 に割り当てる（scheduling.py:251）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 3a | 全ユーザの達成可能レートが 0 のリソースで PF 指標が全部 0 になり、`argmax` が UT0 に割り当てる | 事象 | L2 | 正しい | `exp_scheduler.out`: PRB0 は全員 0 で、`PRB0 scheduled UTs [0]`、`pf_metric PRB0 [0,0,0]`。過去レートが 0 の初回スロットでも UT0 |
| 3b | 新しい docstring とテストの文言「レート 0 のユーザはスケジュールされない」と矛盾する | 事象（文書） | L1 | 部分的に正しい | 矛盾するのはテストの docstring（test_scheduler.py:127「is never scheduled」）だけ。利用者向けの docstring（scheduling.py:36-38）は「PF 指標が 0」と書くのみで、定義は `argmax`（scheduling.py:29-34）。全員 0 の同点なら UT0 も argmax のひとつで、利用者向けの文書とは矛盾しない。利用者向け文書とテスト文言の食い違いとして記録する |
| 3c | UT0 に RE が割り当てられ、下りの電力制御が UT0 に保証電力ぶん以上を配る | 影響 | L2 | 正しい | 公開 API を順に通した（`PFSchedulerSUMIMO` → `num_allocated_re` → `downlink_fair_power_control`）。`num_allocated_re [1,3,0]` で UT0 が 99.5 W（P の 25% = ρP/2）、UT1 の utility は 35.39 → 34.52。対照（全員 0 の PRB を割り当てない版）では UT0 は 0 W |
| 3d | pre_existing | 分類 | L2 | 正しい | 旧版も同じ割り当て・同じ `num_allocated_re`（`exp_scheduler.out`） |
| 3e | 到達性 | 到達性 | L1 | 補足 | 起きるのは、あるリソースで全員のレートがちょうど 0 になるときだけ。<br>・E2E チュートリアル: レートは `log2(1+db_to_lin(sinr_eff_db_last))`（初期値は正、link_adaptation.py:472-476）で、0 にならない。<br>・SYS_Meets_RT: Shannon レートで、0 になるのはチャネル利得がちょうど 0 のときだけ。そうなるのは経路が無い場合で、その BS の全リソースで 0 になるため、他の利用者から資源を奪う「混在」の形にはならない（推論）。<br>同梱のチュートリアルでは、実害の出る形に到達しない |

- 事象: 再現（L2）。実害: 条件付き（全員 0 の資源と、そうでない資源が混在する入力でだけ電力が流れる）。
- 契約不明: 全員 0 の同点のときにどう振る舞うべきかを、利用者向けの文書は決めていない。「割り当てない」が正当と読めば実害あり、argmax の同点処理として正当と読めば実害なし。契約次第で Important（ただし条件は特殊）。
- 重要度: **Nit**（契約不明、かつ特殊な入力でだけ起きる）。報告: pre_existing（分類は正しい）。

## 指摘 4: EESM が選んだ表の範囲外の `mcs_index` で NaN を返す（effective_sinr.py:412）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 4a | `EESM()(sinr=10, mcs_index=28, mcs_table_index=2)` が NaN を返す | 事象 | L2 | 正しい | `exp_eesm.out`: 新版・旧版とも `[10.0, nan, 10.0]`。表 2 は 28 要素（`esm_params` で確認） |
| 4b | 原因: `beta_tensor` の 0 埋め（effective_sinr.py:300-303）で beta=0 → `-sinr/0=-inf` → logsumexp=-inf → `-0*-inf=NaN`。clamp と where では消えない | 原因 | L2 | 正しい | `beta[1,28]=0` を出力で確認。対照: 埋めた値を正の beta に替えると NaN が消える |
| 4c | NaN が PHYAbstraction の BLER とスループットの出力に届く | 影響 | L2 | 誤り | 既定（`check_mcs_index_validity=True`）では、PHYAbstraction は `ValueError: Invalid MCS index ...` で止まる（表 2 の 28 は `decode_mcs_index` でも無効）。検査を切っても NaN になるのは `sinr_eff` 出力だけで、`bler`・`tbler` は +inf（欠けた行の印、phy_abstraction.py:650）、`harq=0`（NACK）、`num_decoded_bits=0`。BLER とスループットに NaN は出ない |
| 4d | pre_existing | 分類 | L2 | 正しい | 旧版も NaN |
| 4e | 到達性 | 到達性 | L2 | 補足 | 表 2 の MCS 28 は 3GPP で予約された無効な値で、同じライブラリの MCS デコーダも無効と判定する。docstring の例も `randint(0,27)`（effective_sinr.py:202）。契約外の入力 |

- 事象: 再現（L2）。実害: 条件付き（契約外の MCS を渡し、かつ検査を切ったときに `sinr_eff` が NaN になる。既定では例外）。
- 重要度: **Nit**。報告: pre_existing（分類は正しい。影響の主張の一部は誤り）。

## 指摘 5: 電力の正規化で、既定の `eps_x`/`eps_y` が Watt 換算で粗くなる（power_control.py:491）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 5a | RE あたりの電力が 1 W を超えると、既定の許容誤差が Watt 換算で粗くなる | 事象・原因 | L1+L2 | 正しい | power_control.py:491-494 で単位を P/Σr に正規化し、537・570 で戻している。bisection の許容誤差は絶対値（numerics.py:161-162、345）。`exp_power.out` で誤差の増加を測定 |
| 5b | 1 ユーザあたりの精度が約 40 倍悪化する。例: f=0 で 3.7e-7 → 5.4e-6、f=2 で 5.1e-7 → 1.9e-5 | 数値 | L2 | 部分的に正しい | 定義: 1 抽選ごとに、ユーザ別相対誤差 \|tx−tx_ref\|/tx_ref の最大（参照電力が正のユーザだけ）。参照は eps=0・100 反復（新旧の参照は 4e-16 で一致）。条件は 56 dBm・1 RE・20 UT・double・pathloss U(70,110) dB・ipn=5e-10、20 抽選（seed 0-19）。<br>結果: 旧版の中央値 2.6e-7〜1.4e-6、新版の中央値 3.1e-6〜5.2e-5。比の幾何平均は ρ・f によって 9.2〜32 倍（log10 の標準誤差 0.02〜0.17。どの条件でも差はばらつきより十分大きい）。<br>桁は主張と合う。「約 40 倍」はやや過大（最大でも幾何平均 32 倍）。報告の個々の値は入力が書かれておらず、同じ値は再現できない |
| 5c | `eps_x`/`eps_y` を Watt で調整していた呼び出し側は、黙って別の許容誤差になる | 影響 | L1 | 正しい | 意味が変わったことは docstring（power_control.py:270-274）に書かれているが、実行時の通知は無い。リポジトリ内で eps を渡しているのはテスト 1 か所だけ（test_power_control.py:217） |
| 5d | 利用者に見える影響 | 影響 | L2（チュートリアル経路） | 実害なし | 56 dBm・double・20 UT の条件での新版の誤差は中央値 1e-5 前後（最大 5e-4。ρ=0・f=0 で電力がほぼ 0 のユーザ）。<br>E2E チュートリアル（downlink、既定値、single、20 スロット）では、電力制御だけを旧版に替えた対照（`cmp_e2e_power.out`）と比べて TBLER・MCS・HARQ・復号ビット・OLLA が完全に一致した。<br>TX 電力の \|tx/P−1\| の最大は新版 7.8e-6、旧版 2.2e-3 で、標準の経路ではむしろ新版の方が正確 |
| 5e | 新しい文書は `eps_x` しか挙げていない。外側の `eps_y` も新しい単位で、内側の `eps_y` には単位が無い | 文書 | L1 | 正しい（補足あり） | 外側の関数 `constraint_slackness` は正規化した電力の差（power_control.py:439）、内側の `kkt_fun` は無次元（power_control.py:394-405）で、同じ kwargs が両方に渡る（418・539）。<br>補足: 文書の「tolerances on power quantities, such as eps_x」は外側の `eps_y` も含むと読める。内側の `eps_y` は変更前から無次元 |

- 事象: 再現（L2）。実害: なし（利用者に見える出力は変わらず、標準経路ではむしろ改善。56 dBm・1 RE・double という指摘の条件でも相対誤差は 1e-5 程度）。
- 重要度: **Nit**。報告: nit（一致）。

## 指摘 6: BS の方がユーザより多く `direction` が無いと、方向を逆に推定する（utils.py:159）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 6a | 2 UT×3 BS の downlink で `direction` が無いと uplink と推定される | 事象 | L2 | 正しい | `exp_pathloss.out` |
| 6b | 正しい downlink の `[[0,0,1],[1,0,0]]` が「exactly one serving link per user」で拒否され、`direction` を指定せよとは言われない | 事象 | L2 | 正しい | 同上 |
| 6c | 誤った downlink の `[[1,1,0],[0,0,1]]` が uplink として通り、BS ごとに 1 件（形 `[...,3,n_sym]`）を返す | 事象 | L2 | 正しい | 同上。`direction="downlink"` を渡すと正しく拒否される |
| 6d | 到達性・退行か | 到達性 | L1/L2 | 補足 | docstring（utils.py:88-92）は「BS がユーザより多いときは指定が必要」と明記しており、契約外。旧版も 6b・6c とまったく同じ動作（`exp_pathloss.out`）で、退行ではない。新しいテストはこの動作を期待値にしている（test_sys_utils.py:342） |

- 事象: 再現（L2）。実害: 条件付き（契約外の呼び方でだけ起きる）。重要度: **Nit**。報告: nit（一致）。

## 指摘 7: uplink の serving pathloss の並びが BS 順からユーザ順に変わる（utils.py:161）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 7a | uplink の出力順が BS 順からユーザ番号順に変わる | 事象 | L2 | 正しい | `[[1,0,1,0],[0,1,0,1]]`: 旧版 `[UT0, UT2, UT1, UT3]`、新版 `[UT0, UT1, UT2, UT3]`（`exp_pathloss.out`） |
| 7b | BS ごとに reshape する呼び出し側は、旧版では BS あたりのユーザ数が等しければ正しく、新版では連続しているときだけ正しい | 影響 | L2 | 正しい（uplink について） | 同上: `[num_bs,2]` にまとめると、旧版は `[[UT0,UT2],[UT1,UT3]]`、新版は `[[UT0,UT1],[UT2,UT3]]` |
| 7c | チュートリアルへの影響 | 到達性 | L2 | 影響なし | チュートリアルと同じ連続した対応付け（21 BS×5 UT）では、UL・DL とも新旧の出力が完全に一致（`exp_pathloss.out`）。downlink の並びは変更前からユーザ順で、チュートリアルの `group_by_bs` は両方向で連続性を前提にしている |
| 7d | 契約 | 契約 | L1 | 補足 | 旧版の docstring は並びを定めていない（出力の次元名は `num_ut`）。旧版の BS 順はコードコメント（「receiver-major」）にしか書かれていない。新版は docstring で順序を明記（utils.py:97-101） |

- 事象: 再現（L2）。実害: 条件付き（BS ごとのユーザが連続していない uplink の対応付けを BS 単位で reshape する、文書化されていない使い方でだけ起きる）。
- 契約不明: 旧版の並びに依存してよいかは、文書から判断できない。重要度: **Nit**。報告: nit（一致）。

## 指摘 8: テスト補助関数 `get_pathloss_compiled` が `direction` を受け取らない（test/unit/sys/sys_utils.py:359）

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 8a | `direction` 引数が無く、`get_pathloss_compiled(h, torch.eye(3))` が ValueError になる | 事象 | L2 | 正しい | `exp_pathloss.out`: シグネチャは `(a, rx_tx_association=None, precision=None)`。`eye(3)` で ValueError、長方形の対応付けは ok |
| 8b | 影響 | 到達性 | L1 | 実害なし | リポジトリ内に呼び出し元が無い（grep で定義だけ）。この差分でも変更されていない |

- 事象: 再現（L2）。実害: なし。重要度: **Nit**。報告: nit（一致）。

## 新しい問題 9（origin: new）: fairness>0 かつ極端に低い SNR で、`downlink_fair_power_control` の総電力が予算からずれる（power_control.py:539 / 418）

- 事象（L2）: 24 dBm・1000 RE・20 UT・ρ=0.5・fairness=2・ipn=5e-10・pathloss U(70,110) dB（RE あたり SNR の中央値は約 −45 dB）で、既定の許容誤差を使うと次のようになる。
  - 新版: Σtx/P = 1.048（seed 0、予算を 4.8% 超過）、0.9875（seed 1。目的関数は −9.34e3 で、最適 −2.93e3 から大きく離れる）
  - 旧版: 1.475（seed 1）
  - 参照（eps=0、100/200 反復。eps=1e-12 でも同じ）は Σtx/P=1.000000 で、制約を満たす（`exp_power_lowpower.out`）。
- 範囲（`exp_power_sweep.out`、各条件 10 抽選）: 新版で大きくずれるのは、中央値 SNR が −38 dB 以下、ρ=0.5、f=2 のときだけ（最大 0.475）。現実的な SNR（−18 dB 以上）では新版のずれは 1e-5 以下。旧版の方がずれが大きく、範囲も広い。
- 原因: 未証明。`eps_y=0` だけでも、`eps_x=0` だけでもずれは消える（`exp_power_lowpower_eps.out`）。推論: 絶対値の許容誤差が、この条件での関数値のスケールに比べて粗すぎ、bisection が早く止まっている。
- 実害: 条件付き（物理的に極端な低 SNR でだけ、`tx_power` 出力が文書の制約 Σ r_u p_u = P を破る）。変更前からある問題で、この変更で縮小している。重要度: **Nit**。

---

## 一覧

| id | 由来 | 場所 | 事象 | 実害 | 証明 | 重要度（証明にもとづく） | 報告された重要度 |
|---|---|---|---|---|---|---|---|
| 1 | review | src/sionna/sys/utils.py:154 | 再現 | 条件付き（例外停止） | L3 | Nit | important |
| 2 | review | src/sionna/sys/utils.py:183 | 再現 | 条件付き（契約外） | L2 | Nit | important |
| 3 | review | src/sionna/sys/scheduling.py:251 | 再現 | 条件付き | L2 | Nit（契約不明） | pre_existing |
| 4 | review | src/sionna/sys/effective_sinr.py:412 | 再現 | 条件付き（契約外、既定では例外） | L2 | Nit | pre_existing |
| 5 | review | src/sionna/sys/power_control.py:491 | 再現 | なし | L2 | Nit | nit |
| 6 | review | src/sionna/sys/utils.py:159 | 再現 | 条件付き（契約外） | L2 | Nit | nit |
| 7 | review | src/sionna/sys/utils.py:161 | 再現 | 条件付き | L2 | Nit（契約不明） | nit |
| 8 | review | test/unit/sys/sys_utils.py:359 | 再現 | なし | L2 | Nit | nit |
| 9 | new | src/sionna/sys/power_control.py:539 | 再現 | 条件付き（極端な低 SNR） | L2 | Nit | — |

## 試したが失敗した証明・制約

- 指摘 5 の最初の測定（`exp_power.py` の初版）は、参照解を `max_n_iter=300` で抽選ごとに 2 回計算していた。内側と外側が入れ子の bisection になるため遅すぎ、10 分を超えて打ち切った。参照解を抽選ごとに 1 回にし、`max_n_iter=100` に減らして測り直した。区間は 2^-100 まで縮み、double の精度を超える。新旧の参照は 4e-16 で一致することを確認した。
- 最初の測定では、ρ=0 で電力が 0 のユーザが相対誤差の分母になり得た。そのため、相対誤差は参照電力が正のユーザに限って計算した。
- チュートリアルの実行（指摘 1、5）は、時間を短くするため、多くの実行で `torch.compile` を恒等関数に替え、スロット数を 3〜20 に減らした。
  - 指摘 1 は `torch.compile` を有効にした実行でも、同じ ValueError を確認した（`exp_tutorial_e2e_compile.out`）。
  - 指摘 5 の E2E 比較は `torch.compile` を無効にした実行だけで、有効にした場合は確かめていない。
  - 描画のセルは実行していない。
- 指摘 3 の実害を、同梱チュートリアルの実際の入力（RT のチャネルなど）で起こすことは試していない。到達性はコードを読んで判断した（L1）。
- 新しい問題 9 の原因は、どちらの許容誤差によるものか切り分けられなかった（未証明）。
