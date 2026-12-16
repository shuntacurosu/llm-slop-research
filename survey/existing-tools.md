# 既存のツール・手法の調査（2026-12-16）

調べ方: GitHub のリポジトリ検索（名前・説明・README）とコード検索、Web 検索。
下の表は、リポジトリの実ファイルまたは公式ドキュメントを直接読んで確かめたもの。★ は 2026-12-16 時点。

## レビュー指摘の検証・誤検出除去

| 名前 | 種類 | 判定方法 | 出典 |
|---|---|---|---|
| Claude Code の Code Review（GitHub PR 向け） | 製品機能 | 発見 → 検証で誤検出を除く → 重複を除き重要度で並べる → 投稿 | https://code.claude.com/docs/en/code-review.md |
| 組み込みの `/code-review` | 組み込みスキル | 結果は `ReportFindings` ツールで返す。仕様は「検証を通った指摘を渡す」で、`verdict: CONFIRMED/PLAUSIBLE` を持つ | Claude Code 内のツール定義 |
| anthropics/claude-code-security-review（★7.3k） | GitHub Action | ① 正規表現の固定除外（DoS、レート制限、オープンリダイレクト、C/C++ 以外のメモリ安全性 など）② Claude が確信度で除外。除外基準は利用者が差し替えられる（HARD EXCLUSIONS / SIGNAL QUALITY CRITERIA / PRECEDENTS）。セキュリティ専用 | claudecode/findings_filter.py、docs/custom-filtering-instructions.md |
| trailofbits/skills の fp-check（★9k） | プラグイン | 5 段階の分析と 6 つの関門で TRUE/FALSE POSITIVE を判定。`Stop` と `SubagentStop` の prompt フックで手順の抜けを防ぐ。セキュリティ専用 | plugins/fp-check/ |
| bitwarden/ai-plugins の avoiding-false-positives（★167） | スキル | 除外基準（前からあるコード、実は正しい、細かすぎる、リンターで分かる、一般論、抑止済み、別の場所で処理済み）と 3 つの確認。答えられなければ落とす | plugins/bitwarden-code-review/skills/avoiding-false-positives/SKILL.md |
| joaquimscosta/arkhe-claude-plugins の verify-findings（★24） | スキル | 「全部誤りと仮定して証拠で覆す」。CONFIRMED / DISMISSED / DOWNGRADED。迷ったら CONFIRMED | plugins/review/skills/verify-findings/SKILL.md |
| purav10/deep-review（★0） | プラグイン | 反証を試みる finding-verifier（CONFIRMED / PLAUSIBLE / REJECTED、「具体的な失敗シナリオがなければ却下」）。誤検出を出してはいけないケースを含む評価セットを `claude plugin eval` で回す | agents/finding-verifier.md、evals/README.md |
| subvertnormality/paranoia（★13） | MCP サーバ | Claude と Codex が互いをレビューする。設計計画の主張を最小単位の命題に分けて検証する | README.md、docs/claim_verification.md |

## 名前が似ているが対象が違うもの

- `unslop` 系のスキル（heydamir/unslop など）: UI や文章の「AI っぽさ」が対象
- mikluko/slopguard: コードコメントの slop を指摘する `PostToolUse` フック
- 0design/unslop-skill: デザインの監査

## 組み込み先（Claude Code の公式ドキュメント）

- フック（https://code.claude.com/docs/en/hooks.md）
  - `PreToolUse` の `updatedInput`: ツールの引数を実行前に書き換えられる
  - `PostToolUse` の `updatedToolOutput`: ツールの結果を書き換えられる
  - `type: "agent"` のフック: ファイルを読める検証用のサブエージェント。返せるのは `{ok, reason}` だけ（実験的機能）
- REVIEW.md（https://code.claude.com/docs/en/code-review-customize.md）
  - 指摘を見つけるエージェントと検証するエージェントに渡され、最終的に重要度を決める段階でも参照される
  - レビューの書式は変えない。「誤りの多い種類の指摘には、報告前に証拠を求める」書き方が例として載っている
  - 手元の `/code-review` は、origin の既定ブランチにある REVIEW.md を読む（v2.1.333 以降）
  - ultrareview のページには REVIEW.md の記載が無かった（読むかは未確認）
- `/eval-builder`: 過去のバグに対する `/code-review` の検出を測り、REVIEW.md の変更を試す

## 二次情報（元の資料は読んでいない）

- Web 検索の要約に、「誤検出を強く除くと本物の脆弱性も落とす」という比較研究や、
  失敗時に指摘を残す（fail-open）設計の例が出てきた（arXiv 2601.22952 など）。原文は未確認。

## 見つからなかったもの

- `/code-review` の出力をフックで受け取り、slop を除いて返すプラグイン（調べた範囲では無い）
- 指摘の属性（重要度・到達性・例・数値）ごとに判定する仕組み
