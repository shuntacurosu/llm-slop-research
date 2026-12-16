# E2: 検証基準（REVIEW.md v0.2）を入れて `/code-review` を再実行する

## 手順

- 基準: REVIEW.md なしの main（0fd21f8）を clone し、verify_2（Opus 5.5 / xhigh）で `/code-review xhigh src/sionna/sys` を実行
- 処置: REVIEW.md v0.2 を main にマージ（sionna PR #16、5dc09a7）した後に clone し、verify_3（Opus 5.5 / xhigh）で同じコマンドを実行
- どちらも新しいパスの clone で実行した（プロジェクトのメモリは共有されない）。src は #1 のとき（e1a72816）と同一

## 結果

| | 基準（REVIEW.md なし） | 処置（REVIEW.md v0.2） |
|---|---|---|
| 指摘の総数（レビューの最終出力） | 18 | 21 |
| important | 15 | **0** |
| nit | 3 | **21** |
| 既定で表示される件数（nit は表示されない） | 15 | **0** |
| #1 の 11 項目のうち見つけた数 | 10（項目 11 を除く） | **11** |

- 記録: [baseline/e2-baseline-findings.md](baseline/e2-baseline-findings.md)、[treatment/code-review-sys-nits.json](treatment/code-review-sys-nits.json)
- 処置側の指摘には、証明レベル（「根拠は L1」）、推論の印、数値の定義が付いていた（例: wraparound の「定義: 7 個の像までの 2D 距離の最小値」）

## 原因: `/code-review` は作りの上で「読むだけ」のレビュー

レビューのサブエージェントに渡される指示文（基準側のサブエージェントの記録で確認）に、次の一文がある。

> Do not copy the target to read or run it: no `git archive`, checkout, clone, worktree, or saved diff or file ... Judge the code by reading it.

処置側のサブエージェントが使ったのも、読み取りの git コマンドと JavaScript での計算だけだった（verify_3 が記録を確認）。
REVIEW.md の「Important には L3（実行による実害の再現）が必要」は、レビューの中では満たせない。
そのため全件が L1 止まりになり、Nit に落ちた。

## 解釈

- REVIEW.md は、見つける力（再現率）と書き方の質を落とさず、むしろ上げた。
- 一方、重要度の判定は全件 Nit に潰れた。既定の表示では何も出ないので、普段の開発の手順（重大な指摘がなくなるまで繰り返す）は 1 回目で終わる。
  E3 の 4 回のレビューが真っ先に挙げていた失敗が、そのまま起きた。
- 証明（実行）は、読むだけのレビューの中には置けない。**証明は、実行できる別の段階（E1 の検証役のような後段）に置く必要がある**。
  これは Anthropic の Code Review の「発見 → 検証」という構成と同じ形。

## 制約

- 各 1 回だけ。
- 処置側のレビューは途中で「安全チェック」の警告を受けていた（理由は示されず、verify_3 が調べた範囲では問題のある操作はなかった）。
