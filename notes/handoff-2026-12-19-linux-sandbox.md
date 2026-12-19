# 引き継ぎ: slop-verify に Linux のサンドボックスを足す（2026-12-19）

compact の前に書いた引き継ぎ。この文書を読めば再開できるようにする。前の引き継ぎは [handoff-2026-12-19-e8.md](handoff-2026-12-19-e8.md)。

## 1. 目標と今の位置

- **目標**: shuntacurosu-plugins の slop-verify で、Linux でも検証役のコマンドを Microsoft MXC（bubblewrap）のサンドボックスに閉じ込める。今は Windows（pwsh、processcontainer）だけで、ほかの OS では検証役が Bash をサンドボックスなしで使う。
- **範囲に入れないもの**: macOS（seatbelt）。sionna（利用者が「もういい」と言った。提案もしない）。
- **ここまで（2026-12-19）**:
  - 汎用化して、shuntacurosu/shuntacurosu-plugins に載せた。PR #2 を merge 済み（main e9d1c63）。CI（`claude plugin validate --strict`）は通っている。
  - 研究リポジトリからはプラグインを外した（llm-slop-research #1・#2・#3 を merge 済み）。手元の研究リポジトリは main で clean。
  - 検証基準は v0.5 を採用した。
- **進め方**: 利用者は pstack の流儀（`/pstack:poteto-mode`）で進めるよう指示している。playbook は figure-it-out（多段の作業）か Feature。PR は shuntacurosu-plugins に開き、merge は利用者が行う。

## 2. 場所

| もの | 場所 |
|---|---|
| マーケットプレイス | D:\Workspace\shuntacurosu-plugins（手元の main は origin より 9 commit 古い。`bash.exe.stackdump` は私のものではないので触らない）。作業は `git worktree add` で別のフォルダに切る |
| プラグイン | `plugins/slop-verify`: `hooks/register.ts`（mod）、`scripts/verify-findings.mjs`（prepare・finish）、`scripts/sandbox-exec.mjs`（MXC で 1 コマンドを実行。今は pwsh だけ）、`templates/wrapper.md`、`policy/REVIEW.md`、`hooks/verifier-guards.test.ts` |
| Linux の試作と記録 | 研究リポジトリの [notes/linux-sandbox/](linux-sandbox/)（verify_linux の README、`sandbox-exec-bash.mjs`、Dockerfile、`seccomp-bwrap-s5.json`）。元は D:\Workspace\tmp\e8\linux\ |
| Docker | コンテナ `e8-linux-c`（イメージ `e8-mxc-linux:1`、node:22-bookworm、bubblewrap 0.8.0、claude-code 2.1.353）が動いている。`/home/node/work/{pytest,wt}`、`/home/node/venv` がある |
| 別のセッション | verify_linux（tmux 3、pytest のフォルダ）。Linux の確認を頼んだ相手。SendMessage の宛先 `verify_linux` で頼める（生きていれば） |
| 試験用のリポジトリ | D:\Workspace\tmp\sv-fresh（tinystats。`median` に、偶数の長さで上側の値を返すバグを仕込んである。`.venv` は Windows 用） |
| tsc | `node D:/Workspace/tmp/e8/tsc/node_modules/typescript/bin/tsc -p <プラグイン>`。型は、エンジンがプラグインを読み込んだときに `.claude-plugin/types/` に作る（gitignore 済み）。新しい worktree では、一度 `claude plugin test` か `--plugin-dir` で読み込んでから使う |

## 3. 今の作り（Linux に関係するところ）

- `verify-findings.mjs`:
  - `sandboxProbe(workRoot)` は、Windows 以外では `{available: false, reason: 'the MXC sandbox runs on Windows only in this version'}` を返す。
  - `ensureSdk` は `<work-root>/mxc-sdk` に `npm install @microsoft/mxc-sdk@0.8.0` を入れる（Windows だけで呼ばれる）。
  - `sandboxSpec` は pwsh を探し、読み取りを許すパス（venv とその home、git のインストール先、元の `.git`、pwsh）を並べる。
  - `sandboxText` は、外枠の「作業環境」の文を作る（PowerShell 前提）。
- `sandbox-exec.mjs`:
  - `.ps1`（BOM、CRLF）にコマンドを書き、pwsh で実行する。
  - `ENV_ALLOWLIST`（Windows の名前）で環境変数を絞る。
  - `getTemporaryFilesPolicy()` を読み書きに足している。
- `register.ts`:
  - `registerVerifier` は、Windows なら PowerShell、それ以外なら Bash をツールに入れる。
  - `tool.call` で、Windows のときだけ Bash を拒否する。
  - `tool.run` は `{ tool: 'PowerShell' }` だけを sandbox-exec に通す。
- 写しと記録は、`CLAUDE_PLUGIN_DATA` の `worktrees/`・`runs/`（なければ一時フォルダの `slop-verify`）。

## 4. verify_linux が確かめたこと（要点。詳細は notes/linux-sandbox/verify_linux-README.md）

- `getPlatformSupport()` は `{isSupported: true, availableMethods: ["bubblewrap"]}`。ただし bwrap の版しか見ないので、bwrap が動かない既定の Docker でも true を返す。**probe では `true` を 1 回流して確かめる**。
- 書き込み:
  - 読み取り専用でマウントした場所は "Read-only file system"。
  - マウントしていない場所への書き込みは、成功したように見えて、使い捨ての tmpfs に消える。外には残らない。外枠に書く。
- 元の checkout は `.git` しか見えない。ただし `git show HEAD:<file>` で、コミット済みの中身は読める。
- git の log・status・diff は動く。add・commit・**restore** は "Read-only file system"。戻すには `git diff | git apply -R` か `git show HEAD:f > f` を使う。外枠に書く。
- ネットワークは lo だけ（curl は rc=6）。
- **タイムアウトでコマンドが止まらない**（MXC 0.8.0）。SIGKILL するのは外側の bwrap だけで、中は生き残る。2 段の対策が要る。
  1. ラッパーを exec でサンドボックスの最初のプロセスにし、本体が終わったら `kill -KILL -1` で残りを片付ける。タイマーでも同じことをする（MXC の `timeoutMs` は T+5 秒）。
  2. 外側で、lxc-exec が終わったあとに、`/proc/*/cmdline` にこの回の id を含むプロセスを SIGKILL する。
  - この対策で、sleep・setsid・二重 fork・TERM を無視するループのどれも 3.03 秒で終わり、プロセスは残らなかった。
- 終了コードはそのまま返る。ただし MXC 自身のタイムアウトも 255。
- `getTemporaryFilesPolicy()` は Linux では `/tmp` 全体を返すので、足さない。bwrap の専用の tmpfs `/tmp` で pytester も動いた。
- 環境変数は許可リストにする。値は bwrap の argv に載るので、ps から見える。
- Docker の起動オプション:
  - `--security-opt seccomp=unconfined` だけで動く。
  - すすめる形は `--init --user node --cap-drop ALL --security-opt no-new-privileges --security-opt seccomp=<seccomp-bwrap-s5.json>`。
  - `--user` がないと capability が残る。`--init` がないと bwrap のゾンビがたまる。
- コンテナの中の Claude Code:
  - `settings.json` を `/run/cc/settings.json` に読み取り専用でマウントし、コンテナの中で `export CLAUDE_CODE_OAUTH_TOKEN="$(jq -r .env.CLAUDE_CODE_OAUTH_TOKEN /run/cc/settings.json)"` とする。
  - `docker run -e TOKEN=値` は inspect に残るので使わない。
- 試作 `sandbox-exec-bash.mjs` の変更点:
  - `.sh` と LF にする。prelude は `cd -- '<cwd>' || exit 125` だけ。
  - commandLine は `exec '/bin/bash' --noprofile --norc '<run.sh>' '/bin/bash' '<cmd.sh>' <秒>`。
  - `$LASTEXITCODE` などの組み立ては要らない。
  - Linux では、`ui.allowWindows`、0xC0000142 の案内、Git のインストール先の許可は要らない。

## 5. やること（案。compact のあと、figure-it-out の枠決めから）

1. 試作をもとに、`sandbox-exec.mjs` を OS で分ける。
   - win32: 今の pwsh の流れ。
   - linux: bash の `.sh` とラッパー、2 段のタイムアウトの対策、POSIX の `ENV_ALLOWLIST`（PATH、HOME、LANG、LC_*、TERM など）、`getTemporaryFilesPolicy` なし。
   - 同じ形を繰り返さないよう、OS ごとの違いを 1 か所の表に置く。
2. `verify-findings.mjs`:
   - Linux でも `ensureSdk` を呼ぶ。
   - `sandboxProbe` で `true` を 1 回流す。
   - `sandboxSpec` を Linux 用にする（bash、venv の home、元の `.git`）。
   - `sandboxText` を bash 用にする（外への書き込みは消える、`git restore` は使えない）。
3. `register.ts`:
   - `tool.run` を `Bash` にも掛け、Linux で `run.sandbox` のとき sandbox-exec に通す。
   - Bash を拒否するのは、今のとおり Windows だけ。
4. 試験:
   - `claude plugin test`。Linux の Bash を sandbox-exec に通す試験を足す（OS を mock.env で変える）。
   - Docker の中で、モデルなしの prepare・sandbox-exec・finish。
   - 最後に、コンテナの中の Claude Code にブランチから入れて、試験用のリポジトリで `/slop-verify-findings` を流す。
   - Windows の退行がないことも確かめる。
5. README の「知っておくこと」と「用意するもの」を直す（Linux は bubblewrap が要る、Docker なら seccomp の設定が要る）。
6. PR を開く。merge は利用者。

## 6. 踏んだ罠

- **重ねた PR**: 下の PR が先に merge されたら、上の PR の base を main に付け替える。そうしないと、上の PR は下のブランチに入る。
- **REPL**:
  - 1 回のスクリプトは 2 時間まで。
  - 返ったあとのスクリプトは、新しい呼び出しができない。長い待ちは、シェルの sleep（`$` で呼ぶ）で行い、区切る。
- **Git Bash**:
  - `/コマンド` や `origin/main:path` は、パスに書き換えられる。`MSYS_NO_PATHCONV=1`（と `MSYS2_ARG_CONV_EXCL='*'`）を付ける。
  - tmux に送るときも同じ。
- **tmux**:
  - `send-keys -l` のあと、Enter が届く前に次の文を送ると 1 行につながる。画面を確かめてから次へ進む。
  - 新しいフォルダでは、信頼の確認が出る。Esc で取り消すと起動しない。
  - 新しい `CLAUDE_CONFIG_DIR` では、テーマ・注意書き・Code Mode の画面が出る。
- **mod**:
  - mod が自分で spawn したサブエージェントの `vcs.isolate`・`tool.call`（spawn そのもの）は、その mod のフックに回らない（re-entry）。
  - `agent.report` の中で `$.prompt.submit` を呼ばない。
  - `--plugin-dir` の mod は、ターンの終わりに読み込み直される。
- **commit の前の確認**: staged のファイルに、ユーザー名を含むパス・メールアドレス・scratchpad・トークンがないかを確かめる。削除したファイルを grep しない（`--diff-filter=d`）。
- git の認証のアカウントは shuntacurosu-bot。shuntacurosu-plugins と llm-slop-research に書き込める。

## 7. 利用者の方針

- 説明は 背景／課題／施策 と具体例。分かりにくいものは HTML の図にする。推論を、確かめずに事実や利用者の決定として書かない。
- upstream（pytest-dev など）には何も出さない。sionna は終わり。
- commit の末尾に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`、PR の本文の末尾に 🤖 の行を付ける。PR の本文は pstack の見出し（Why、What changed、Scope、Tradeoffs、Blast Radius、Verification）で 40 行以内。
- merge は利用者。Babysit は merge しない。
