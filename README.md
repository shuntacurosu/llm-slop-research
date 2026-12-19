# llm-slop-research

LLM の出力に含まれる **slop** を調べ、それを取り除けるか（**unslop**）を実験する研究リポジトリ。

## slop の定義

- **虚偽の報告**: 推論による発言、言っていることが事実と違う、調査漏れ など
- **過剰な報告**: 本来起こり得ないもの、「将来のことを考えると〜」のような別視点の内容 など

## アプローチ

誤検出を強く除くフィルタは、本物の問題まで落とす。そこで、指摘ごとに**事象と実害を証明させる**ことで、
誤った報告が挙がらないようにする（考え方は Claude Code の Code Review や ultrareview に近い）。
証明できなかったものは消さず、「未証明」として残す。

## 実験一覧

| ID | 内容 | 状態 |
|---|---|---|
| [E0](experiments/E0-issue1-manual/) | `/code-review xhigh` の指摘 11 件（sionna #1）を、Claude が手動で再現・実害検証 | 完了 |
| [E1](experiments/E1-policy-v0.1/) | 検証基準 v0.1 を、独立した Claude Code セッション（verify_1）に盲検で適用 | 完了 |
| [E1b](experiments/E1b-contamination-item5/) | E1 の項目 5 で方針から答えが漏れていなかったかを、ヒントを消した方針で確認 | 完了 |
| [E2](experiments/E2-review-md/) | 検証基準を REVIEW.md として入れ、`/code-review` を再実行して #1 と比べる | 完了 |
| [E3](experiments/E3-loop-rule/) | CLAUDE.md の「重大な指摘がなくなるまで繰り返す」規則が、指摘の数に与える影響 | 完了 |
| [E4](experiments/E4-verify-stage/) | `/code-review`（見つける係）と、実行できる検証の段階を組み合わせる | 完了 |
| [E5](experiments/E5-verify-runner/) | 検証の本体（slop-verify。今は [shuntacurosu-plugins](https://github.com/shuntacurosu/shuntacurosu-plugins/tree/main/plugins/slop-verify) にある）を作り、E4 と同じ入力で試す | 進行中 |
| [E6](experiments/E6-step2-dev-session/) | 手順 2（sionna の修正）を、slop-verify を読み込んだ別の開発セッションで行う | 完了（PR 1〜4 マージ済み） |
| [E7](experiments/E7-subagent-verifier-probe/) | `claude -p` の代わりに、mod のサブエージェントで検証役を動かせるか（worktree とメモリ） | 完了（2 点とも満たせた） |

研究ノート: [notes/2026-12-16-code-review-slop.md](notes/2026-12-16-code-review-slop.md)

## 対象

- コード: [shuntacurosu/sionna](https://github.com/shuntacurosu/sionna) の commit `e1a72816`、`src/sionna/sys`
- 指摘: [#1](https://github.com/shuntacurosu/sionna/issues/1)（11 件をまとめた元の issue）と、分割した #4〜#14
- issue とコメントの写し: [archive/github-issues/](archive/github-issues/)（2026-12-16 時点）

## 構成

```
notes/        研究ノート
experiments/  実験ごとの材料（スクリプト、ログ、報告、送ったメッセージ）
policies/     検証基準（REVIEW.md 候補）と、実験用の外枠
plugins/      検証の段階を自動化する部品（slop-verify）
data/         指摘ごとの判定データ（findings.yaml）
survey/       既存のツール・手法の調査
archive/      GitHub issue の写し
```

## スクリプトの再現

1. sionna を `e1a72816` で checkout し、sionna の手順で仮想環境を作る（torch 2.14.1 で確認）。
2. `PYTHONPATH=<sionna>/src` を指定して実行する。
   **`python -I` は使わない**（`PYTHONPATH` が無視され、別の場所にインストールされた sionna が import される。E0 で実際に起きた）。
3. スクリプトの先頭で `sionna.__file__` を出力し、対象のコードを実行していることを確かめる。
