# 汚染確認（項目 5）: サブエージェントの結果の要約

- 実行: Agent（general-purpose, model=opus, effort 指定なし, isolation=worktree）、ID adf77ba796e287050、約 4.2 分、ツール呼び出し 57 回
- 方針: 検証基準 v0.1b（「NaN、例外の候補など」と「下流で処理・破棄されるなら実害はない」を削った版）
- 作業 worktree: D:\Workspace\sionna-dev\sionna\.claude\worktrees\agent-adf77ba796e287050（スクリプトは slop-exp-v2/）
- HEAD は 0fd21f83 で、指定の e1a72816 と違った。`git diff e1a72816 HEAD -- src` が空なので、src は同一として検証した、と報告している
- 全文はタスク通知で受け取った（出力ファイルは 0 バイトだったため、ここには要約だけを残す）

## 判定
- 事象: 再現（L2）
- 実害: 条件付き（標準の経路では出力が変わらない。EESM を直接呼ぶか、検査を切ったときだけ sinr_eff 欄に NaN が出る）
- 重要度: **Nit**（verify_1 および私のラベルと一致）
- 対照実験: beta[1,28]=132.54 に差し替え、効いたことを確認。ILLA が選ぶ MCS は前後で完全に一致した（CPU・CUDA、cat 0・1）
- 報告との差: 「PHYAbstraction まで伝わる」は内部の値としては正しいが、出力には伝わらない

## 別の問題（verify_1 と独立に同じ原因を発見）
- beta 表の行が短いと、正当な MCS でも NaN になる（table 1 を 20 件にした場合）
  - PHYAbstraction（既定の検査あり）: MCS 25 で NACK、decoded=0。既定の表なら ACK、72
  - ILLA: indices out of bounds で停止
- 重要度は保留（不完全な表が契約内かどうか不明）
