# 引き継ぎ: 手順 1（検証の段階の自動化）を始める前（2026-12-17）

compact の前に書いた引き継ぎ。この文書と研究ノート・各実験の README を読めば、手順 1 から再開できるようにする。

## 1. 研究の目的と前提（利用者の定義）

- 目的: `/code-review` の出力に含まれる slop を調べ、取り除けるか（unslop）を確かめる。
- slop の定義:
  - 虚偽の報告: 推論での発言、言っていることが事実と違う、調査漏れ
  - 過剰な報告: 本来起こり得ないもの、「将来を考えると」など別視点の内容
- 利用者のアプローチ: 誤検出を強く除く（本物も落ちる）のではなく、**事象と実害を証明させる**（Code Review / ultrareview と同じ考え方）。証明できないものは消さず「未証明」と残す。
- 素材: sionna の issue #1（`/code-review xhigh` の 11 件を、検証せずにわざと起票したもの）。#4〜#14 に分割し、検証コメントを付けた。

## 2. 場所とアカウント

| もの | 場所 |
|---|---|
| sionna | `D:\Workspace\sionna-dev\sionna`（公開: shuntacurosu/sionna）。upstream（NVlabs）には絶対に出さない |
| 研究リポジトリ | `D:\Workspace\llm-slop-research`（公開: shuntacurosu/llm-slop-research）。研究の記録はすべてここ。sionna には入れない（検証役の worktree から答えが見えないように） |
| gh | 普段は `shuntacurosu-bot`（sionna と研究リポジトリの両方に push 可）。`shuntacurosu` への切り替えは、リポジトリ作成など必要なときだけにして、終わったら bot に戻す |
| メモリ | `slop-research-code-review.md`（研究の前提・研究リポジトリの場所・E2 の教訓） |

sionna の開発手順は sionna の CLAUDE.md（worktree で作業、`uv run pytest`、`/code-review xhigh`、Review notes、`/commit-commands:commit-push-pr`）。

## 3. ここまでの実験（詳細は研究リポジトリ）

| 実験 | 結果 | 記録 |
|---|---|---|
| E0 | 11 件すべて事象は再現。slop は重要度・到達性・例・数値に集中。Claude 自身の検証にも slop（付記の水増し、未検証の推論、`python -I` で別のコードを実行、`cdist` の誤差、0.907 の取り違えの断定、HexGrid の実害の過大評価、簡易 SIR による分布の過大評価） | experiments/E0-issue1-manual、notes/2026-12-16-code-review-slop.md |
| E1 / E1b | 検証基準を独立セッション（verify_1）に盲検で適用 → 属性の slop を正し、E0 の誤り 2 件を発見。答えの漏れの影響ではなかった（E1b） | experiments/E1-policy-v0.1、E1b-contamination-item5 |
| E2 | 検証基準を REVIEW.md（sionna PR #16）にして `/code-review` → 見つける力と書き方は向上、**重要度は全件 Nit に潰れた**（`/code-review` は読むだけ）。PR #17 で REVIEW.md を削除済み | experiments/E2-review-md |
| E3 | CLAUDE.md の「重大な指摘がなくなるまで繰り返す」規則あり 6・8 件、なし 4・4 件（各 2 回、`MSYS_NO_PATHCONV=1` でやり直した結果） | experiments/E3-loop-rule |
| E4 | **レビュー（見つける係）＋ 実行できる検証の段階** → 重要度が証明された実害に収束（入力が全件 important でも全件 nit でも Important 8 件）。2 本の検証役は重なる 15 件で完全一致。確定判定と 21 件中 19 件一致。新しい本物の問題を 4 件証明。1 本あたり約 22 分・約 7 USD | experiments/E4-verify-stage |
| 追試 | verify_3 が wraparound（項目 1）を L3 まで再現（約 20% の UT で接続先が変わる。分布の差は小さい） | experiments/E2-review-md/treatment/followup-wraparound-L3 |

確定判定（data/findings.yaml）: Important = 項目 1, 3, 4, 6, 8, 9。Nit = 項目 2, 5, 7, 10, 11。
利用者の裁定: 項目 6 = Important、項目 11 = Nit、項目 3 = Important（利用者向けの文書を優先）。

## 4. 確かめた事実（設計で前提にしてよいもの）

- `/code-review` は**読むだけ**のレビュー。サブエージェントへの指示に "Do not copy the target to read or run it ... Judge the code by reading it." とある。証明（実行）はレビューの中に置けない。
- `/code-review` の結果は ReportFindings ではなく JSON ブロック（指示に「ReportFindings を呼ばない」とある）。バックグラウンドの fork として動き、完了通知で届く。
- Opus 5.5 では、`--include-nits` を付けないと nit は表示されない（サブエージェントの最終出力には残る）。
- 手元の `/code-review` は、origin の既定ブランチにある REVIEW.md を読む（v2.1.333 以降）。`origin/HEAD` が未設定の checkout（sionna の main の checkout）では読まれない。
- hooks: `PreToolUse` の `updatedInput`、`PostToolUse` の `updatedToolOutput`、`SubagentStop`（最終出力を読み、止めずに続けさせるだけ）。`/code-review` の完了通知を書き換える hook はない。
- mod（v2.1.287 以降。手元は 2.1.348）: `turn.complete` でサブエージェントの最終出力（`e.answer`、`e.agentId`）を観察できる（書き換えは不可）。`$.process.spawn` で外部プロセス、`$.prompt.submit` でターン開始、`command.run` で fork のスキルのコマンドを止められる。`claude -p` では一部の呼び出しが拒否される。
- `/code-review` の公式の拡張方法: 同名のスキルで置き換え、独自のレビュー用サブエージェント／スキル、`/verify` などの隣のコマンド。

## 5. 作業上の注意（踏んだ罠）

- Git Bash から `claude -p "/code-review ..."` を渡すと `/code-review` が Windows のパスに変換される → `MSYS_NO_PATHCONV=1` を付ける。
- 長いプロンプトは引数でなく標準入力で `claude -p` に渡す。`env -u CLAUDECODE` を付ける。出力はシェルのリダイレクトでファイルに書く。
- REPL: スクリプトが終わった後の `.then` の中のツール呼び出しは実行されない → 必ず await するか、シェル側でファイルに書く。`file().exists()` はフォルダに使えない（`test -d` を使う）。
- `python -I` は `PYTHONPATH` を無視する。実行したコードが対象か、import 元を必ず出力する。
- 公開リポジトリに入れる前に、ローカルのユーザー名を含むパス（`C:\Users\...`）を伏せる。
- 実験ごとに新しいパスの clone を使う（プロジェクトのメモリを共有させない）。
- verify セッションの画面は `tmux capture-pane -p -t <セッション>:@1.%1` で読める（読むだけ）。
- 自分の付記や推論は、事実と分けて「未検証」「推論」と書く。

## 6. 現在の状態（2026-12-17 00:12 UTC 時点）

- sionna: origin/main = f93ac066（REVIEW.md なし）。手元の main の checkout は 0fd21f83（behind 4。ファイルの差はなし）。worktree なし。
- 研究リポジトリ: main = 7c139cb（push 済み、差分なし）。
- D:\Workspace\tmp: 実験用の clone はすべて削除済み（`sb_teams_thumbnail` は以前からあるもの）。
- verify セッション（verify_1〜3）はすべて閉じた。
- 検証基準の最新: policies/REVIEW-v0.3.md（変更点は policies/CHANGELOG.md）。

## 7. 決定済みの順番と、手順 1 の設計（利用者が推奨を承認）

順番: **3（検証基準 v0.3、済み）→ 1（自動化）→ 2（sionna の修正）**。2 は 1 の実地試験（PR の差分のレビュー）を兼ねる。

手順 1 の設計:

1. **検証の本体を独立した部品として作る**: 入力 = 指摘の JSON ＋ コードの状態（リポジトリ・コミット、必要なら未コミットの差分）。出力 = 検証済みの報告（report.md）と verdicts.json。
2. **検証役は一時的な worktree（または clone）で `claude -p`**（E4 と同じ。Opus、effort xhigh、permission-mode auto、`--max-budget-usd`）。PR の差分を確かめるときは、未コミットの変更を一時的な場所に写す。
3. **外枠（実行の安全）**: レビュー対象の作業ツリーを変更しない／パッチはスクリプト内か一時的なコピー／`ext/sionna-rt` を編集しない／信頼できないコード（他人の PR）はサンドボックスの外で実行しない／乱数は同じ seed、モンテカルロは差がばらつきより大きいことを示す。雛形は experiments/E4-verify-stage/prompts/*.md と policies/wrapper-v0.1.md。
4. **その後で mod から自動で呼ぶ**: `turn.complete` で `/code-review` のサブエージェントの完了（`e.answer` の JSON）を捉え、検証の本体を起動し、結果を `$.prompt.submit` などで返す。`/code-review` の表示は書き換えない（観察のみ）。
5. **置き場所**: 研究リポジトリの中に plugin として置き、手元に入れて使う。
6. **最初の試験**: 正解の分かっている e1a72816 の `src/sionna/sys` で、レビューから検証まで通す。確かめること: E4 と同等の結果、v0.3 で項目 3 が Important、他の判定が変わらないこと。費用の目安はレビュー 1〜2 USD ＋ 検証 7 USD 程度。

未解決（手順 1 の中で確かめる）:
- mod の `turn.complete` で、`/code-review` のサブエージェントをどう見分けるか（`agentId` だけで種別が分かるか）。
- nit を含めた全件をどう受け取るか（`e.answer` の JSON か、`--include-nits` か）。
- 未コミットの差分を一時的な worktree に写す方法と、CLAUDE.md の手順 0（submodule・`uv sync`）との兼ね合い。

## 8. 保留している論点

- 手順 2: Important 確定の 6 件（項目 1, 3, 4, 6, 8, 9）と、E4 で証明された 4 件（EESM のアンダーフロー、HexGrid の配置の偏り、PF の NaN、下りの電力制御）の修正。
- CLAUDE.md の手順 2 に `--include-nits` を付けるか（利用者の判断待ち）。
- E3 の仮説「繰り返しの規則は直す側の slop を増やす」は未検証。
- v0.3 の新しい規則は項目 3 の一件から作ったので、11 項目での評価は過大になりうる。

## 追記（2026-12-17、手順 1 の途中経過）

- **訂正**: 4 節の「`/code-review` の完了通知を書き換える hook はない」は、hooks については正しい。
  ただし mod には `agent.report` があり、サブエージェントの報告を差し替えたり（`{ text }`）、引き取ったり（`{ consumed }`）できる。
  `claude -p` で実行した `/code-review` では、このイベントは呼ばれなかった。対話のセッションでは未確認。
- **未解決の 3 点の答え**（詳細は experiments/E5-verify-runner/README.md）:
  - 見分け方: `skill.prompt`（code-review）→ `turn.start`（agentId つき、本文がスキルの本文と一致）→ `turn.complete`（同じ agentId）。
  - nit を含む全件: `e.answer` に入っている（`--include-nits` は要らない）。ただし、件数の上限はレビュー役の出力そのものに効く。
  - 未コミットの差分: 一時的な index で commit-tree する。利用者の index には触れない。
- **追加の発見**: sionna の worktree で動かした `claude -p` は、sionna のプロジェクトのメモリを読み込む。`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` で防げる。
- **進み具合**:
  - ランナー（plugins/slop-verify）ができた。
  - 試験 A（E4 の base と同じ入力、v0.3）: 18 件のうち 16 件が E4 と同じ判定。項目 3 は Important になった。
  - id 11（PF の NaN）は判定が割れた。試験 A の調査漏れ（β の範囲を試していない）と見ている。
  - 次は mod（試験 B）。
