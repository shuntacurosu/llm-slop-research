[slop-verify] 直前の /code-review の指摘 8 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、34.4 分、5.37 USD）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 未証明・契約不明（人の判断が必要）
- #3 src/sionna/sys/scheduling.py:251（L2、事象: reproduced、実害: conditional、契約不明） — When every user has zero achievable rate on a resource, all PF metrics are 0 and `argmax` still gives the resource to user 0.
  根拠: 全員レート 0 の PRB が UT0 に割り当てられ、電力制御が UT0 に P の 25% を配るのを再現（旧版も同じ）。矛盾するのはテストの文言だけで、利用者向け docstring は argmax の同点処理を定めていない（契約不明。契約次第で Important）。同梱チュートリアルの入力では到達しない
- #7 src/sionna/sys/utils.py:161（L2、事象: reproduced、実害: conditional、契約不明） — The order of the uplink serving pathloss changes silently, from BS-major to user index.
  根拠: uplink の並びが BS 順からユーザ順に変わるのを再現。連続しない対応付けを BS 単位で reshape する呼び出し側だけが影響を受ける。チュートリアルの連続した対応付けでは新旧の出力が一致。旧版の並びは文書化されておらず契約不明

## Nit（見送ってよい）
- #1 src/sionna/sys/utils.py:154（L3、事象: reproduced、実害: conditional） — `get_pathloss` now raises ValueError for every square `rx_tx_association` when `direction` is not given.
  根拠: 正方の対応付けで direction 無しは ValueError。E2E/Power_Control チュートリアルを num_ut_per_sector=1 で実行して再現（torch.compile 有効でも同じ）。旧版は動き、direction を渡せば旧版と同じ結果。既定値では起きず、例外のメッセージが原因を示し回避が容易で、新 docstring に要件が明記されているので Nit（後方互換を壊す変更ではある）
- #2 src/sionna/sys/utils.py:183（L2、事象: reproduced、実害: conditional） — An association whose shape does not match `h_freq` is silently broadcast, so the function returns a full-size, wrong serving pathloss.
  根拠: [[0,1]] と direction='downlink' で全受信機に BS1 の値が黙って返るのを再現（形の検査を足す対照では例外）。ただし docstring の [num_rx,num_tx] に反する入力で、direction=None なら例外。列が少ない場合は旧版も受け付けており、値は旧版の方が誤っていた
- #4 src/sionna/sys/effective_sinr.py:412（L2、事象: reproduced、実害: conditional） — EESM returns NaN when `mcs_index` is valid for the largest table but past the end of the selected table.
  根拠: 表 2 で MCS 28 のとき EESM が NaN を返すのを再現（旧版も同じ。beta の対照で消える）。表 2 の MCS 28 は契約外。PHYAbstraction は既定で ValueError、検査を切っても NaN は sinr_eff だけで、BLER は inf・HARQ は NACK なので「BLER とスループットに NaN が届く」は誤り
- #5 src/sionna/sys/power_control.py:491（L2、事象: reproduced、実害: none） — Normalizing by `power_unit = P / sum(r_u)` makes the default `eps_x`/`eps_y` coarser in Watt whenever the power per RE is above 1 W, which is the docstring example's regime.
  根拠: 56 dBm・1 RE・20 UT・double で誤差が 9〜32 倍（幾何平均、20 抽選）に増えるが、絶対値は相対 1e-5 程度。E2E チュートリアルの既定経路では新版の方が正確（|tx/P-1| の最大 7.8e-6、旧版 2.2e-3）で、MCS・HARQ・復号ビットは一致。文書の eps_y についての指摘は正しい
- #6 src/sionna/sys/utils.py:159（L2、事象: reproduced、実害: conditional） — With more BSs than users and no `direction`, the direction is inferred the wrong way.
  根拠: BS がユーザより多いと uplink と推定され、正しい DL は拒否、誤った DL は通ることを再現。docstring が direction の指定を必須としているので契約外で、旧版もまったく同じ動作（退行ではない）
- #8 test/unit/sys/sys_utils.py:359（L2、事象: reproduced、実害: none） — The test helper `get_pathloss_compiled` wraps `get_pathloss` but does not accept or pass on the new `direction` argument.
  根拠: 補助関数に direction 引数が無く、eye(3) で ValueError になるのを再現。リポジトリ内に呼び出し元が無いので実害なし

## 検証中に見つかった別の問題
- #9 src/sionna/sys/power_control.py:539（L2、事象: reproduced、実害: conditional、重要度: Nit）
  根拠: fairness>0・ρ=0.5 で RE あたり SNR の中央値が −38 dB 以下だと、既定の許容誤差で総電力が予算から最大 47.5% ずれる（参照解は制約を満たす）。旧版の方がずれが大きく（既存の問題で、この変更で縮小）、現実的な SNR では 1e-5 以下。原因は未証明

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261217-151915-6c3f/report.md
