# 引き継ぎ: 手順 2（sionna の修正）の途中（2026-12-18）

compact の前に書いた引き継ぎ。この文書と、各実験の README（E5・E6・E7）を読めば再開できるようにする。
前の引き継ぎは [handoff-2026-12-17-step1.md](handoff-2026-12-17-step1.md)（手順 1 を始める前）。

## 1. 研究の目的（変わらず）

- `/code-review` の出力から slop を除く。誤検出を強く除くのではなく、**事象と実害を証明させる**。証明できないものは消さず「未証明」と残す。
- 構成: レビュー（見つける係、読むだけ）→ 実行できる検証役（証明する係）→ 検証済みの報告だけを開発者に返す。

## 2. 場所とアカウント

| もの | 場所 |
|---|---|
| 研究リポジトリ | `D:\Workspace\llm-slop-research`（公開: shuntacurosu/llm-slop-research）。記録はすべてここ |
| sionna | `D:\Workspace\sionna-dev\sionna`（公開: shuntacurosu/sionna）。upstream（NVlabs）には絶対に出さない |
| slop-verify | 研究リポジトリの `plugins/slop-verify/`（mod ＋ ランナー `bin/verify-findings.mjs`） |
| 検証の出力 | `D:\Workspace\tmp\slop-verify-runs\<run-id>\`（run.json、delivery.md、report.md、verdicts.json、work/） |
| gh | `shuntacurosu-bot`（sionna と研究リポジトリの両方に push 可） |

## 3. ここまでにできたこと

- **手順 1（自動化）**: 完了。E5（ランナー、試験 A、v0.4、B1、B2）、詳細は experiments/E5-verify-runner/README.md。
  - slop-verify の mod: `skill.prompt`（code-review）→ `turn.start` → `turn.complete`（全件を保存）→ `agent.report`（報告を引き取り、指摘を含まない知らせを渡す）。ランナーを `$.process.spawn` で起動し、30 秒ごとに run.json を見て、`delivery.md` を `$.prompt.submit` で届ける。
  - 報告は 4 節: 証明された Important（直す）／Important（実害未証明・実行環境）（直す）／未証明・契約不明（利用者に聞く）／Nit（見送り、根拠を Review notes に）。
  - 検証基準 v0.4（到達性は契約の範囲で探す）と外枠 v0.4（バックグラウンドのサブエージェント禁止、`contract_unknown`）が既定。ランナーには見張り（`--idle-min 10`、`--max-min 120`）。
- **sionna の CLAUDE.md**: 「重大な指摘がなくなるまで繰り返す」を削除（PR #18、マージ済み）。
- **手順 2（修正）**: E6。開発は別セッション **task_1** が行い、このセッションは見守りと説明をする。
  - PR 1（リンクレベル 4 件）: PR #19、マージ済み（origin/main = 6979e242）。レビューの important 2 件は証明されず、Important 0 件。詳細は experiments/E6-step2-dev-session/README.md。
- **E7**: `claude -p` の代わりに、mod のサブエージェントで検証役を動かせるか。worktree（`vcs.isolate` で未コミットを含む worktree をプロジェクト外に）とメモリ（`omitClaudeMd: true` で MEMORY.md も CLAUDE.md も入らない。付けないと両方入る）の 2 点は満たせた。詳細は experiments/E7-subagent-verifier-probe/README.md。

## 4. いま進行中: PR 2（BLER 表 4 件）

> 追記（2026-12-18 12:34 JST）: PR 2 は PR #20 としてマージ済み（origin/main = f88ccd70）。記録は experiments/E6-step2-dev-session/README.md の「PR 2」節。次は 5 の 2（PR 3）。

- 依頼の文: experiments/E6-step2-dev-session/pr2-brief.md（2026-12-17 23:18 UTC に task_1 へ送信）。
- task_1: tmux のセッション **3**（ペイン `3:@1.%1`）。SendMessage の宛先は `task_1 [2b85a7]`。worktree は `.claude/worktrees/fix-bler-table`（ブランチ `worktree-fix-bler-table`）。
- 状況（23:32 UTC）: バグ 1・2・4 は修正とテスト済み。バグ 3 の扱いで質問中。案 A（内部の表はファイルに合わせる）を推奨した。task_1 の画面に `bash.exe.stackdump` ができたので、コミットしないよう添えることを勧めた。
- **見守り方**（読むだけ）:
  - 画面: `tmux capture-pane -p -t 3 -S -80`（MSYS の Git Bash から）。
  - 検証の開始: `D:\Workspace\tmp\slop-verify-runs` に新しいフォルダができる（既存は 20261217-102714-50cd、-113021-d593、-151915-6c3f、-192408-cfa4 の 4 つ）。
  - 検証の終了: その run.json の `status` が ok / invalid / failed。30 秒ほどで task_1 に「Prompt from the slop-verify plugin」として届く。
  - task_1 が利用者に質問したら、選択肢の意味を 背景／課題／施策 と具体例で説明する（利用者は tmux で直接答える）。
- **PR ができたら**: `gh pr list --repo shuntacurosu/sionna --state open` で番号を調べ、中身（変更、テスト、Review notes）を要約。マージは利用者の承認を得てから。E6 に pr2 の記録（依頼、検証の記録の写し、PR の本文）を足し、承認を得て push。

## 5. このあと

> 追記（2026-12-19 1:33 JST）: PR 4（issue #28、最小距離の 2D 化）は PR #33 としてマージ済み（origin/main = 0aee8a86）。手順 2 の修正はすべて終了。残りは E7 の続きの判断と、upstream（NVlabs）への issue の相談（メモリの方針変更による）。

> 追記（2026-12-18 22:56 JST）: PR 3 は PR #31 としてマージ済み（origin/main = ce0c8513）。記録は experiments/E6-step2-dev-session/README.md の「PR 3」節。残る候補は issue #28（最小距離の 2D 化）。

1. PR 2 を見守り、マージの承認 → 記録。
2. PR 3（topology.py）の依頼の文を書いて task_1 へ。対象: 項目 1（wraparound を格子ベクトルに）、項目 6（euclid2offset を最も近い六角形に丸める）、UT 配置を面積あたり一様に、距離の範囲（UT ごとの高さで 2D の範囲を求め、満たせない設定はエラー。NaN の項目 7 もついでに直る）、候補 B2 #14（center_loc_type='euclid' で cell_radius・isd を変えるとグリッドが動く。直す前に再現を確かめる）。
3. E7 の続き（未決定）: サブエージェント版の検証役を作るか。残る確認は、長い検証の完走、worktree での Python の実行、Bash から main の checkout に届く経路、片付けのフック（`vcs.status`・`vcs.release`）。

## 6. 利用者の裁定（主なもの）

- 項目 3・6 は Important、項目 11 は Nit（前の引き継ぎ）。id 11（PF の NaN）は Important。
- HexGrid が距離の範囲を静かに破る問題は Important。CBS が 1 つの表で止まる問題は Important（例外停止の重要度の境目の規則は保留）。B2 #14 は手順 2 の候補。
- v0.4 を既定に採用。予算の上限（USD）は E7 の条件から外した。
- PR 1: `get_pathloss` は選択肢 2（`direction` を追加、正方行列で省略したらエラー、指定時はその次元を UT として UT ごとに 1 リンクを検査、docstring に前提）。#3 は今のまま、#7 は UT 順に変えて PR に挙動の変更として書く。

## 7. 作業上の注意（踏んだ罠）

- commit と push は、利用者に頼まれたときだけ。公開する前に、ステージしたファイルに、ローカルのユーザー名を含むパス（C:\Users の下）、メールアドレス、scratchpad のパスが入っていないか、必ず grep で調べる。**セッションの transcript にはメールアドレスが入るので、公開しない**。
- Windows: Node の `detached` で起動した子から呼ぶ git は打ち切られる（0xC000013A）。mod からは `$.process.spawn` を使う。
- 検証役の `claude -p` は、バックグラウンドのサブエージェントを使うと終わらないことがある（外枠 v0.4 で禁止、見張りで対処）。
- worktree はリポジトリのメモリを共有する。`claude -p` には `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`、サブエージェントには `omitClaudeMd: true`。
- `/code-review` は対話のセッションでだけ `agent.report` が呼ばれる（`claude -p` では呼ばれない）。
- Git Bash から `/code-review` などを渡すときは `MSYS_NO_PATHCONV=1`。tmux は psmux。他人のセッション（0、1、2、4）には触れない。
- このセッションの作業場所が worktree に入ると、そのフォルダを消せない（ExitWorktree か作業場所を戻してから）。
- 利用者への説明は、背景／課題／施策＋具体例、必要なら HTML の図（メモリ: explain-decisions-with-structure）。
