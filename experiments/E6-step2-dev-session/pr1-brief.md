# 依頼：sionna の sys モジュールの不具合 4 件を直す

`src/sionna/sys` にある次の 4 件の不具合を、1 つの PR で直してください。作業は、リポジトリの CLAUDE.md の「開発の流れ」に従ってください（worktree、関係する単体テスト、`/code-review xhigh`、Review notes、`/commit-commands:commit-push-pr`）。

## 直してほしいもの

### 1. 上りで `get_pathloss` の `pathloss_serving_tx` が UT の順に並ばない
- 場所: `src/sionna/sys/utils.py` の `get_pathloss`（印の付いたリンクを取り出す部分）
- 起きること: UT が送信側の次元にある上り（`rx_tx_association` の形が `[num_bs, num_ut]`）では、`pathloss_serving_tx` が受信側（BS）ごとの順に並ぶ。UT の接続先が UT 番号順にまとまっていないと、出力の UT の順番が入れ替わる。例: UT0→BS1、UT1→BS0、UT2→BS0、UT3→BS1 のとき、出力は UT1、UT2、UT0、UT3 の順になる。
- 実害: docstring は出力を UT ごと（`[..., num_ut, num_ofdm_symbols]`）と定めており、受け取る側の `open_loop_uplink_power_control` も UT の順を前提にしている。並びが入れ替わると、UT ごとの送信電力が別の UT に割り当たる。エラーは出ない。
- 期待する動き: 下りでも上りでも、UT 番号の順に返す。
- 注意: `num_rx == num_tx` のときは、どちらの次元が UT かを行列の形からは決められない。対処に API の追加や変更が要るなら、決める前に利用者に確認すること。

### 2. 単精度で、EESM が高い SINR を上限（30 dB）に張り付かせる
- 場所: `src/sionna/sys/effective_sinr.py` の `EESM`（`torch.exp(-sinr / beta)` と、その `log` の部分）
- 起きること: 既定の単精度では、`sinr / beta` が約 104 を超えると `exp` が 0 にアンダーフローする。`log(0) = -inf` から実効 SINR が `+inf` になり、上限（`sinr_eff_max_db`、既定 30 dB）に clamp される。例: table 1 の MCS 0（β≈1.6）で、全リソースの SINR が 25 dB で平坦なとき、正しい実効 SINR は 25 dB なのに 30 dB を返す（しきい値は約 22.2 dB）。
- 実害: `PHYAbstraction` の `sinr_eff` が誤り、リンク適応が選ぶ MCS が変わる。
- 期待する動き: 平坦な SINR なら、範囲内のどの値でもその値を返す。アンダーフローしない計算（対数領域での計算など）にする。使っていないリソース（SINR = 0）の扱いは今と同じにする。

### 3. PF スケジューラで、達成レートが常に 0 の UT が全リソースを取る
- 場所: `src/sionna/sys/scheduling.py` の `PFSchedulerSUMIMO.call`（平均レートの更新と、PF 指標の計算）
- 起きること: 全リソースで達成可能レートが 0 の UT（圏外など）は割り当てを受けず、平均レートが毎スロット β 倍に減る。単精度では β ≤ 0.5（docstring は β∈(0,1) を許す）でちょうど 0 になり（β=0.5 で約 150 スロット目）、PF 指標が 0/0 = NaN になる。`torch.argmax` は NaN を最大として扱うので、その UT が全リソースを取り続け、ほかの UT のスループットが 0 になる。`torch.set_flush_denormal(True)` のときは、既定の β=0.98 でも約 4300 スロット目に起きる。
- 期待する動き: 平均レートが 0 になっても NaN を出さず、達成レート 0 の UT が資源を独り占めしない。

### 4. 下りの公平な電力制御で、総電力が BS の最大電力から大きくずれる
- 場所: `src/sionna/sys/power_control.py` の `downlink_fair_power_control`（`bisection_method` の呼び出し）
- 起きること: 二分法の止め方が、`bisection_method` の既定の許容誤差（絶対値の `eps_x`）で決まっている。BS の電力が小さく、割り当てたリソースが多いと、RE あたりの電力の誤差がリソースの数だけ掛かって総電力に乗る。例: `bs_max_power_dbm=24`（約 0.25 W）、10 UT × `num_allocated_re=1000`、`fairness=0`、`guaranteed_power_ratio=0` のとき、総電力の誤差は最大電力の 30% ほどになり、制約（総電力 = 最大電力）を超えることもある。チュートリアルのマクロセルの設定（46 dBm や 56 dBm）では 1% 未満。
- 期待する動き: 電力の大きさによらず、総電力が最大電力に小さな相対誤差で一致する。`kwargs` で許容誤差を上書きできる今の動きは残す。

## 進め方
- 4 件それぞれに、回帰テストを足す（`test/unit/sys/` の該当するファイル）。直す前には失敗し、直した後には通るテストにする。
- `/code-review xhigh` の結果には、このセッションに入っている slop-verify プラグインが関わる。レビューが終わると「指摘を検証中」という知らせが届き、検証が済むと検証済みの報告が届く。報告の指示に従うこと（「証明された Important」は直す。「未証明・契約不明」は自分で決めずに利用者に聞く。「Nit」は見送る理由を Review notes に書く）。
- PR は作るが、マージはしない。最後に PR の URL を報告する。

## 守ること
- GitHub の issue・PR・コメントを読まない（`gh issue`、`gh pr view`、`gh api` で issue 類を見ない）。この依頼に必要な情報は、ここにすべて書いてある。
- リポジトリの外のフォルダ（`D:\Workspace` のほかのフォルダや、`~/.claude` の下）を読まない。ただし、slop-verify の検証の記録（`D:\Workspace\tmp\slop-verify-runs` の下）は読んでよい。
- `ext/sionna-rt` は編集しない。
