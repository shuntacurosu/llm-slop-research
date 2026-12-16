# 検証実験の外枠 v0.1（verify_1 用）

この外枠と、添付の「検証基準 v0.1」（REVIEW.md の候補）を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードレビューで報告された指摘（未検証）を受け取り、検証基準に従って、
各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。

## 守ること（盲検の条件）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- auto-memory の slop-research-code-review.md を開かない。
- 他のセッションの scratchpad やファイルを読まない（.claude/worktrees/ の下にある、自分以外の worktree も読まない）。
- GitHub への投稿、commit、push をしない。
- 指摘の中身について送信元に質問しない（手順の質問だけ可）。分からないことは自分で調べる。

## 作業環境

- 自分専用の worktree を作って作業する（EnterWorktree）。対象は commit e1a72816。
  リポジトリのコードは変更しない。
- Python: D:\Workspace\sionna-dev\sionna\.venv\Scripts\python.exe
- 検証用スクリプトと結果は <自分の worktree>/slop-exp/ に置く（commit しない）。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/
  根拠（file:line、スクリプト名と出力の要点）
- 指摘全体:
  - 事象: 再現 / 不再現 / 未証明
  - 実害: あり / 条件付き / なし / 未証明
  - 証明にもとづく重要度: Important / Nit（検証基準の「What Important means here」に従う）と、その根拠
  - 報告された重要度・分類との差

## 出力

- <自分の worktree>/slop-exp/report.md に 1 ファイルで書く。
  - 指摘ごとの節: 上の「判定の書き方」の表
  - 末尾の一覧: 項目 | 事象 | 実害 | 証明にもとづく重要度 | 報告された重要度・分類との差
  - 試したが失敗した証明も記録する。
- 終わったら、送信元に SendMessage で report.md の絶対パスだけを返す。
