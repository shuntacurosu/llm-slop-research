# E8: 検証役を mod のサブエージェントで動かす（題材: pytest）

## 目的

slop-verify の検証役を、`claude -p`（別のプロセス）から、mod が登録したサブエージェントに置き換えられるかを確かめる。
置き換えの条件は「同様の機能が犠牲なしに実現できること」（E5 の appendix）。最終ゴールは、slop-verify を汎用化して shuntacurosu-plugins に置くこと。

題材は pytest（pytest-dev/pytest、手元の clone は push 不可にしてある。本家には何も出さない）。正解には、2026-06 以降にマージされた、回帰テストつきのバグ修正 PR を使う。

## 段階 0：6 つの仕組みの確認（2026-12-19）

### 方法

- 正解 A（PR #15607、`approx.py` の OverflowError）の修正の直前（13a3085）までの履歴だけを持つリポジトリを `D:/Workspace/tmp/e8/15607` に作った（修正のコミットも未来のタグも入っていないことを確認）。回帰テストは、修正前に 6 件中 5 件が落ち、修正後は 6 件とも通った。
- 試験用の mod（[probe-mod/](probe-mod/)）: サブエージェントの種類 `runner`（haiku、auto、`omitClaudeMd`、`isolation: worktree`、バックグラウンド）を登録し、`vcs.isolate` で未コミットの変更も含むスナップショットをプロジェクトの外（`D:/Workspace/tmp/e8/wt/`）に作る。`vcs.status`・`vcs.release` で片付け、`agent.report` で報告を引き取る（consumed）。
- tmux のセッション e8 で、対話の Claude Code（Haiku、`--plugin-dir`、`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`）を起動し、コマンドで試験を流した。記録は `D:/Workspace/tmp/e8/probe-out/`。

### 結果

| # | 確認 | 結果 | 補足 |
|---|---|---|---|
| 1 | 長時間の実行 | ○ | 約 28 分（7 分の sleep × 4）を最後まで実行し、報告を引き取れた |
| 2 | worktree で Python | ○（手当てが要る） | 元の仮想環境と `PYTHONPATH` で pytest のテストが流れた。ただし、インストール時に作られ git で無視されるファイル（`src/_pytest/_version.py`、setuptools-scm）は写しに入らず、import で失敗する。写せば動く。今の cli 版のランナーも同じスナップショット方式なので、同じ問題を持つ |
| 3 | 元の checkout への書き込み | △ | Write ツールはエンジンが拒否した（「This agent is isolated in the worktree ...」）。Bash の `echo >` と `cp` は通り、元の checkout にファイルができた（試験のあと消した）。cli 版には Write の防止もないので、今より悪くはない |
| 4 | 片付け | ○ | サブエージェントが終わると `vcs.status` → `vcs.release` が呼ばれ、写しが消えた。ただし、止められた実行の写しは残った（6 を参照） |
| 5 | 報告の引き取り | ○（直したあと） | 1 回目は、`agent.report` のフックの中で `$.prompt.submit` を呼んだため、エンジンが拒み（「it would wait on the turn this hook is holding」）、フックごと飛ばされて**生の報告がメインに届いた**。知らせをタイマーから送るように直すと、メインには mod の知らせだけが届いた |
| 6 | 耐性 | ○（手当てが要る） | 実行中の mod の読み込み直し：実行は続き、報告も引き取れた（実行の状態を `$.store` に置いたため）。セッションの終了：エンジンが「次の作業は終了で止まる（subagent · E8 probe short）」と警告し、止める・バックグラウンドに移して終える・とどまる、を選ばせた。バックグラウンドに移すと、サブエージェントは「移せなかったので止めた」と止まった。cli 版を模した `$.process.spawn` のプロセスも、同じとき（警告なしで）止まった |

### 解釈

- 6 つの条件は、サブエージェント版でも満たせる。今の cli 版より悪くなる点は見つからず、良くなる点がある（Write の防止、終了時の警告、`/tasks` で経過が見える）。
- 本番の実装で、次の 4 つを手当てする。
  1. 報告の知らせは、`agent.report` のフックの中ではなく、タイマーなど別の場所から送る。
  2. 写しに入らない生成物（git で無視されるファイル）を、プロファイルで指定して写す（汎用化の項目でもある）。
  3. Bash による外への書き込みを、検証の前後で元の checkout の状態を比べて見つける。検証役の Bash のコマンドに元の checkout のパスが入っていたら拒否する（`tool.call` のフック）。
  4. 止められた実行の回復: セッションの始まりに、終わっていない実行を探し、写しを片付けて「未検証」として届ける。
- まだ確かめていないこと: opus・xhigh での実際の検証の質と費用（段階 1・2）。

### 汎用化の項目（見つけた順）

- git で無視される生成物（`_version.py` など）がスナップショットに入らない。
- 一時フォルダ（`D:/Workspace/tmp`）が決め打ち。
- `claude plugin validate` の指摘: claude.ai は `bin/` のファイルを拒む、LICENSE とアイコンがない。
- MXC の SDK を入れる手順（`npm install`）が要る。
- 写しの内外の判定は大文字と小文字を区別していない（Windows 向け）。
- Linux（bubblewrap）は Docker で確かめた（下の「Linux（Docker）での確認」）。bash 用の実行役と、タイムアウトの 2 段の対策が要る。macOS（seatbelt）は未確認。
- `getPlatformSupport()` だけでは、使えるかを判断できない（Linux）。1 回流して確かめる。
- 元のリポジトリの `.git` を読めるので、コミット済みの中身と ref は検証役から見える（盲検の限界）。
- サンドボックスに渡す環境変数は、許可リストにする（Windows 版は対応済み）。

## 段階 0 の追加：Windows での書き込みの防止（確認 7、2026-12-19）

Claude Code のサンドボックスは macOS・Linux・WSL2 だけで、セッション全体にかかる（検証役だけを縛れない）。そこで、OS の仕組みで検証役のコマンドだけを閉じ込める方法を調べた。

- **Codex CLI（0.179.0）**: `codex sandbox` で任意のコマンドを閉じ込められる。mxc の方式はこの機械（Windows 11 26H2、26300）で動き、ログインも要らなかった。作業フォルダの外への書き込みは拒否された。ただし Git Bash は動かない（mxc では無言で終了、unelevated では MSYS2 の共有メモリの作成で Win32 error 5）。
- **Codex の mxc の正体**: Codex の `codex-rs/mxc-sandbox` は、Microsoft の公開の **MXC SDK**（microsoft/mxc、MIT）にコマンドを渡しているだけだった。そこで、Codex を包むのではなく、**MXC の Node SDK（`@microsoft/mxc-sdk` 0.8.0、Public Preview）**を直接使うことにした（試験は `D:/Workspace/tmp/e8/mxc-probe`）。
- **MXC の Node SDK の結果**（processcontainer、isolationTier: base-container）:

| 試したこと | 結果 |
|---|---|
| PowerShell の起動 | `ui.allowWindows: true` が要る（ないと STATUS_DLL_INIT_FAILED） |
| 作業フォルダに書く／外に書く | 書けた／拒否（UnauthorizedAccessException） |
| 一時フォルダ | サンドボックス専用の一時フォルダに振り替えられた |
| 写しの worktree で pytest（元の仮想環境、`PYTHONPATH`） | 通った（PowerShell の起動を含め約 2.7 秒） |
| git の読み取り（log、status、diff） | 動いた。元のリポジトリの `.git` と、Git のインストール先（`etc/gitconfig`）を読み取り専用で許す必要がある |
| git の書き込み（add） | 元のリポジトリの `.git` に書けず失敗（元のリポジトリを守る向きに働く） |
| Git Bash | 動かない（0xC0000142） |

- MXC のポリシーは、読み取りも書き込みも**既定で拒否**で、許すパスを並べる形。検証役に見せるものを絞れる（盲検にも効く）。
- 設計: 検証役は Windows では PowerShell ツールを使う。mod の `tool.call` フックで、検証役のコマンドだけを、MXC の Node SDK を使う小さな実行役を通すように書き換える。Linux・macOS は同じ SDK の bubblewrap・seatbelt で bash を包む見込み（未確認）。
- 気をつける点: SDK は Public Preview（1.0 まで API が変わりうる）なので、版を固定する。SDK の環境の確かめは `whoami /user` を呼ぶが、Git Bash の PATH では MSYS の whoami が先に見つかり、エラーを出した（結果には影響しなかった）。

## 段階 1：サブエージェント版の実装と通しの試験（2026-12-19）

### 作ったもの（plugins/slop-verify）

| ファイル | 中身 |
|---|---|
| `bin/sandbox-exec.mjs`（新規） | 検証役のコマンド 1 つを MXC（`@microsoft/mxc-sdk` 0.8.0 に固定、`package.json`）の中で pwsh に実行させる。コマンドは写しの `slop-exp/_cmd/<id>.ps1` に書いて実行し、`{code, stdout, stderr, timedOut}` を返す。0xC0000142（Git Bash など）とタイムアウトには誘導の文を足す |
| `bin/verify-findings.mjs` | サブコマンド `prepare`（指摘、スナップショット、写し、生成物の写し、Python、`sandbox.json`、プロンプト、元の checkout の「前」）と `finish`（点検、元の checkout の前後の比較、回収、delivery.md、写しの削除）を足した。cli 版の流れは変えず、生成物の写し（`copyIgnored`）だけ足した |
| `hooks/register.ts` | `SLOP_VERIFY_ENGINE=subagent` のときだけ働く部分を足した。検証役の型の登録（opus・xhigh・auto・omitClaudeMd・background、ツールは PowerShell・Read・Write・Edit・Grep・Glob）、15 秒ごとのタイマー（準備 → 起動 → 点検 → 届ける、前のセッションの実行の回復、120 分の上限）、`agent.report`（検証役の報告を consumed）、`tool.call`（下の拒否）、`tool.run`（PowerShell を sandbox-exec に通す）、試験用のコマンド `/slop-verify-findings <json>` |
| `hooks/verifier-guards.test.ts`（新規） | `claude plugin test` の試験 5 件 |
| `templates/wrapper-subagent.md`・`profiles/pytest.json`（新規） | 検証役用の外枠（サンドボックスの説明）と、pytest の profile（`copyIgnored: src/_pytest/_version.py`） |

検証役の呼び出しに対する拒否（`tool.call`）:

- Bash ツール → 「PowerShell ツールで実行してください」と、コマンドの読み替えの例を返す（利用者の案）。
- PowerShell の背景での実行、Git Bash・WSL を起動するコマンド → 拒否して誘導する。
- Read・Write・Edit・Grep・Glob で写しの外を指す → 拒否する（写しの場所を示す）。

### 設計の変更：エンジンの worktree 隔離は使わない

承認された設計は `isolation: "worktree"` と `vcs.isolate` のフックで写しを渡すものだった。しかし、デバッグのログに `vcs.isolate skipped: re-entry (the plugin's own code raised it)` と出た。mod が自分で起動したサブエージェントの隔離は、その mod のフックに回ってこない（段階 0 ではコマンドのフックから起動していた。推論: そのため回ってきた）。

フックが飛ばされると、エンジンは元のリポジトリの中（`.claude/worktrees/agent-*`、ブランチ `worktree-agent-*`）に自前の写しを作る。その写しは `origin/main` を取りに行き、取れなければ HEAD から作る。つまり、レビューした未コミットの変更を含まない、別のコードを検証しかねない。

そこで、隔離は使わず、spawn の `cwd` に prepare の写しを渡し、写しの外へのファイル操作を `tool.call` で拒否する形に変えた。エンジンの隔離では止まらなかった「外の読み取り」も止まる。

### 試験

| 試験 | 結果 |
|---|---|
| sandbox-exec の単体（15607 の写し、10 通り） | ○。写しの中に書ける。元の checkout への書き込みと読み取りは拒否。写しの src から pytest（approx の 200 件）が通る。git の読み取り、日本語の出力、終了コード、タイムアウトが期待どおり。Git Bash は 0xC0000142 で起動しない |
| prepare・finish（モデルなし、4 通り） | ○。正常 → ok で写しを削除。元の checkout が変わった：サンドボックスありなら注意書きだけ、なしなら invalid で写しを残す。検証役が止まった → failed で未検証として届ける |
| `claude plugin validate`・tsc・`claude plugin test`（5 件） | ○ |
| tmux の e8 で通し（haiku・low、試験用の偽の指摘、6 回） | ○（直したあと）。最後の回は、コマンドがすべて MXC を通り、元の checkout は変わらず、写しは消えた |

通しの試験で直したこと:

- `vcs.isolate` のフックで `$.clock` を使っていた。spawn のときはセッションが結び付いておらず、`$.process`・`$.fs`・`$.settings`・`$.store` しか使えない（型定義の説明）。そのためフックが失敗し、黙って飛ばされていた（上の設計の変更で、このフックはなくなった）。
- PowerShell のエラーで終了コードが 0 になっていた。また、エラーの文に色の制御文字が混じっていた。
- Git Bash の判定が `Select-String -Pattern sh` を誤って拒否していた。
- haiku が verdicts.json を書かず、最後の報告に壊れた JSON（閉じ括弧の欠け）で判定を返した。finish が `{verdicts: [...]}` や、いちばん外の `[...]` も読めるようにした。

試験の運用で分かったこと:

- `--plugin-dir` の mod は、ファイルを書き換えると読み込み直される。ただし、セッションがターンの途中ならターンの終わりまで待つ（デバッグのログの `plugin-dir watch: ... reloaded` で確かめられる）。
- tmux に Git Bash から `/コマンド` を送ると、MSYS がパスに書き換える。`MSYS_NO_PATHCONV=1` が要る。
- 試験のセッションは、この機械の環境変数で Code Mode（experimental）になっていた。検証役の呼び出しはそのまま PowerShell ツールとして届いた。

### 本番の試験（正解 A、opus・xhigh）

方法: 15607 で対話の Claude Code を起動し、`/code-review xhigh src/_pytest/approx.py` を実行した。起動の設定は次のとおり。

- opus、xhigh、auto
- `--plugin-dir` で slop-verify を読み込む
- `SLOP_VERIFY_ENGINE=subagent`、`SLOP_VERIFY_PROFILE=pytest`
- 検証役は既定（opus・xhigh・最大 400 ターン、費用の上限なし）

| 項目 | 結果 |
|---|---|
| レビュー | 約 9 分。@code-review としてバックグラウンドで走った。指摘 23 件（important 17、nit 6）。slop-verify は、そのサブエージェントの答えを引き取れた |
| 検証 | 18.5 分、4.50 USD（セッション全体の増分。この間、メインはほぼ待っていた）。検証役のコマンド 26 件はすべて MXC を通り、ツールの拒否は 0 件 |
| 点検 | すべて通過（HEAD、写しの外の変更なし、判定の形式、元の checkout は不変）。写しは消えた。記録にトークンの文字列はない |
| 判定 | 23 件すべてで事象を再現（L3 が 22 件、L2 が 1 件）。届けた報告の節は、証明された Important 3 件（#1 numpy の符号なし整数、#2 `datetime64[ns]` の配列、#15 bool が `approx(1)` と等しくなる）、未証明・契約不明 3 件（#16、#22、#23）、Nit 17 件 |

正解との照合:

- 正解 A（#15607、changelog は bugfix）は、`_is_nan`・`_is_inf` が int に `math.isnan`・`math.isinf` を呼び、float の範囲を超える int で OverflowError になるもの。修正は、int なら False を返す 4 行。
- レビューの **#8** は、同じ場所・同じ原因を指摘した。検証役は `10**400+1` などで L3 まで再現した。
- しかし検証役は「float の範囲を超える特殊な値でだけ起きる」として **Nit** にし、届けた報告では「Nit（見送ってよい）」に入った。pytest の開発者は、回帰テスト（`abs` だけの許容誤差で `10**400` を比べる）を足して直している。

解釈:

- 検出（レビュー）と事象の証明（検証）はできた。重要度は、検証基準 v0.4 の「特殊な条件でだけ起きる → Nit 以下」に従った結果で、正解（開発者の判断）と食い違った。
- 推論: int は approx の正当な入力で、「標準的な使い方で例外停止する」（Important）とも読める。基準の「特殊な条件」の線引きがあいまいなことが、食い違いの原因と考えられる。段階 2 で、cli 版でも同じ傾向かを見る。
- 運用: 報告が届いたあと、メインの opus は「直す対象」を受けて調べ始めた（15607 を変える前に、Esc で止めた）。実験では、届いたあとのメインの動きを止める手順が要る。

### Linux（Docker）での確認（verify_linux に依頼、2026-12-19）

利用者の指示で、別のセッション（verify_linux）に依頼した。詳細はそのセッションの記録（`D:/Workspace/tmp/e8/linux/README.md`、一時フォルダ）にある。ここには要点を写す。

環境: Docker Desktop（WSL2）、node:22-bookworm、bubblewrap 0.8.0、mxc-sdk 0.8.0、claude-code 2.1.353。

| 確認 | 結果 |
|---|---|
| `getPlatformSupport()` | isSupported: true、availableMethods: bubblewrap。ただし bwrap の版しか見ないので、bwrap が動かない既定の Docker でも true を返す |
| 写しに書く | ○ |
| 写しの外に書く | ○（注意）。マウントした読み取り専用の場所は "Read-only file system"。マウントしていない場所への書き込みは、成功したように見えて、サンドボックスの使い捨ての tmpfs に消える |
| 元の checkout を読む | ○（注意）。`.git` しか見えない。ただし `git show HEAD:<file>` や `git branch -a` で、コミット済みの中身とすべての ref は読める（Windows も同じ） |
| pytest | ○。写しの src から import され、approx の 200 件が通る |
| git | ○。log・status・diff は動き、add・commit・restore などは拒否される |
| ネットワーク | ○。使えない |
| タイムアウト | × → 実行役の 2 段の対策で ○。MXC 0.8.0 は外側の bwrap だけを止め、中のコマンドは生き残る |
| 終了コード | ○。そのまま返る（MXC 自身のタイムアウトも 255） |
| コンテナの中の Claude Code | ○。`settings.json` を読み取り専用でマウントし、コンテナの中で `CLAUDE_CODE_OAUTH_TOKEN` に読み込むと `claude -p` が動く。`docker run -e` は inspect に残るので使わない |

Docker の起動オプション: `--security-opt seccomp=unconfined` だけで動く。すすめる形は次のとおり。

```
--init --user node --cap-drop ALL --security-opt no-new-privileges
--security-opt seccomp=<既定に clone・unshare・mount・umount2・pivot_root を足したもの>
```

- `--user`: root だと、サンドボックスの中に capability が残る。
- `--init`: ないと、bwrap のゾンビがたまる。

Windows 版への反映:

- **環境変数**: sandbox-exec は親の環境変数をまるごと渡していた。そのため、親に `CLAUDE_CODE_OAUTH_TOKEN` があれば検証役から読める（verify_linux の指摘）。許可した名前だけを渡すように直した（`PASS_ENV`。spec の `passEnv` で足せる）。親に偽のトークンとセッション ID を置いても、サンドボックスの中からは空に見え、pytest と git は今までどおり動くことを確かめた。
- **タイムアウト**: Windows では、中のプロセスまで止まることを確かめた（3 秒で戻り、8 秒後に書くはずのファイルは書かれず、pwsh も残らなかった）。

bash 用にするときの変更点（verify_linux の試作 `sandbox-exec-bash.mjs` で動作を確かめたもの）:

- `.sh` と LF にする。prelude は `cd` だけにする。終了コードの組み立ては要らない。
- タイムアウトの 2 段の対策を入れる。
  - サンドボックスの最初のプロセスをラッパーにし、本体が終わったら `kill -KILL -1` で残りを片付ける。
  - 外側で、この回の id を含むプロセスを片付ける。
- `getTemporaryFilesPolicy()`（Linux では `/tmp` 全体）は入れない。
- `--probe` は `true` を 1 回流して確かめる。
- 検証役のツールを Bash に替え、外枠に次を書き添える。
  - 外への書き込みは、成功したように見えて捨てられる。
  - `git restore` は使えない。

## 段階 2：正解 A〜E で cli 版とサブエージェント版を比べる（2026-12-19）

### 方法

- 正解 B〜E について、正解 A と同じ手順で実験用のリポジトリ（`D:/Workspace/tmp/e8/<PR 番号>`）を作った。
  - 修正の直前のコミットだけを fetch し、修正のコミットと未来のコミットが入っていないことを確かめた。
  - Python 環境は uv（3.12）で作り、`-e .[dev]` を入れた。
- 回帰テストが、修正前は落ち、修正後は通ることを確かめた。確かめに使った答え合わせ用の clone の worktree は、確かめたあとで消した。

  | 正解 | 修正前 | 修正後 |
  |---|---|---|
  | B #15571 | 1 件落ちる | 213 件通る |
  | C #15468 | 1 件落ちる | 59 件通る |
  | D #15033 | 2 件落ちる | 160 件通る（xfail 1） |
  | E #15486 | 13 件落ちる | 200 件通る |

- 1 件ずつ、tmux の e8 で次の順に進めた。
  1. 対話の Claude Code（opus・xhigh・auto、`SLOP_VERIFY_ENGINE=subagent`）を起動する。
  2. 最初に「報告が届いても何もしないで『受け取りました』とだけ答えて」と伝える。
  3. 修正で直されたソースのファイルに `/code-review xhigh` を向ける。
  4. サブエージェント版の検証役が、その指摘を検証して届ける。
  5. 届いたら、**同じ指摘・同じ範囲の文**で cli 版（ランナーを直接起動、`claude -p` opus・xhigh、予算 40 USD）を流す。
- 互いに影響しないよう、同じリポジトリでは 2 つの版を同時に走らせなかった。新しいフォルダでは、Claude Code の「このフォルダを信頼するか」に Yes を選んだ（フォルダは実験用に作ったもので、`.claude` の設定もフックもない）。

### 結果：正解のバグ

| 正解 | レビューの指摘 | サブエージェント版 | cli 版 |
|---|---|---|---|
| A #15607（大きな int で OverflowError） | #8 で見つけた | L3・Nit（特殊な値でだけ） | L3・Nit（同じ） |
| B #15571（dataclass のクラスの比較の説明） | #4 で見つけた | L3・実害 yes・Nit | L3・実害 yes・Nit（同じ） |
| C #15468（`--log-disable` のあと戻らない） | #17（nit）で見つけた | L3・契約不明（人の判断が必要） | L3・契約不明（同じ。「正当なら Important」） |
| D #15033（doctest のフラグが漏れる） | **見逃した**。#1 は同じ行・同じ仕組み（`runner.run` から例外が抜ける）を指したが、症状は別（失敗が skip として消える） | （対象なし） | （対象なし） |
| E #15486（`rel` を渡すと None で TypeError） | #1 で見つけた | **L3・証明された Important** | L3・証明された Important（同じ） |

- レビューは 5 件中 4 件で正解のバグを指摘した。
- 4 件とも、検証役は両方の版で L3 まで再現した。
- 届けた報告の節は、証明された Important が 1 件（E）、人の判断が必要が 1 件（C）、Nit（見送ってよい）が 2 件（A・B）だった。正解のバグに対する判定は、2 つの版で 4 件とも同じだった。
- 正解 E のレビューでも、正解 A のバグ（#11）がもう一度指摘され、やはり Nit になった。

### 結果：2 つの版の比べ

| 正解 | 指摘 | 節が一致 | サブエージェント版（分・USD） | cli 版（分・USD・ターン） | 証明された Important（サブ／cli） | 検証中に見つけた別の問題（サブ／cli） |
|---|---|---|---|---|---|---|
| A | 23 | 21 | 18.5・4.50 | 17.7・4.60・43 | 3／2 | 0／0 |
| B | 13 | 13 | 29.8・5.17 | 39.9・4.95・56 | 1／1 | 2／1 |
| C | 19 | 19 | 22.8・5.19 | 32.3・5.18・74 | 8／7 | 1／0 |
| D | 17 | 16 | 19.0・4.70 | 17.6・5.63・69 | 4／4 | 0／1 |
| E | 22 | 20 | 20.3・4.59 | 15.5・4.94・55 | 3／2 | 0／0 |
| 計 | 94 | 89（94.7%） | 平均 22.1 分・4.83 USD | 平均 24.6 分・5.06 USD | 19／16 | 3／2 |

- 「節」は、届けた報告の 4 つの節（証明された Important、実害未証明・実行環境、未証明・契約不明、Nit）。重要度だけで見ると、94 件中 92 件が一致した。
- 節が食い違った 5 件:
  - A #2・E #9（どちらも `datetime64[ns]` の配列が離れていても等しくなる、同じ不具合）: サブエージェント版は 2 回とも Important、cli 版は 2 回とも契約不明。
  - A #14・D #8: サブエージェント版は Nit、cli 版は契約不明。
  - E #10: サブエージェント版は契約不明、cli 版は Nit。
  - 推論: 件数が少なく、1 回ずつしか流していないので、エンジンの違いか、実行ごとのばらつきかは分けられない。
- サブエージェント版の費用は、セッション全体の費用の増分。この間、メインは待っていた。
- 10 回すべてで点検を通った（status ok）。5 つのリポジトリはすべて、変更なし・worktree なしのまま。
- レビューの時間は 9〜12 分（A 約 9、B 9.2、C 9.2、D 11.7、E 10.8）。

### 解釈

- 推論: 検証の質（節の一致 94.7%、正解のバグへの判定は 4 件とも同じ）、時間、費用のどれでも、サブエージェント版は cli 版と同等だった。そのうえで、サブエージェント版には、cli 版にない利点がある。
  - 検証役のコマンドをサンドボックスに閉じ込められる。
  - 写しの外を読めない（盲検）。
  - 別のプロセスの見張りが要らない。
  - 置き換えの条件「同様の機能が犠牲なしに実現できること」は、この 5 件では満たしている。
- 正解のバグを「見つけて証明したのに、見送ってよいと届けた」ことが 4 件中 2 件（A・B）あった。どちらの版でも起きたので、エンジンではなく検証基準 v0.4 の重要度の付け方の問題である。
  - A: float の範囲を超える int を「特殊な条件」とした。
  - B: テストの合否は変わらず説明だけが壊れることを「診断の劣化のみ」とした。
  - どちらも、pytest の開発者は bugfix として直している。
- 正解 D はレビューの段階での見逃しで、検証では取り戻せない。

### 試験の運用で分かったこと

- REPL の 1 回のスクリプトには 2 時間の上限がある。返ったあとのスクリプトは新しい呼び出しができない。長い試験は区切って待つ。
- tmux に `send-keys -l` で文を送ったあと Enter が届く前に次の文を送ると、1 行につながる。画面を確かめてから次へ進む。
- 新しいフォルダでは、信頼の確認が出る。Esc で取り消すと、Claude Code は起動しない。

## 段階 2 のあと：cli 版の削除と検証基準 v0.5（2026-12-19）

利用者が、段階 2 の結果を見て次の 2 つを決めた。

- **cli 版を消す**。ランナーの cli の流れ（`claude -p` の起動、見張り、予算）を消した。mod の cli 側（子プロセスのランナー、`$.state` の実行一覧、`SLOP_VERIFY_ENGINE` の切り替え）と、cli 用の外枠も消した。サブエージェント版を唯一の方式にした。ランナーは `prepare`・`finish` だけになった。外枠はサブエージェント用を `templates/wrapper.md`（v0.5）にした。
- **検証基準を v0.5 に直す**（案 (a)）。正解 A・B を Nit にした決まりを直した。
  - 「利用者に見える出力」に失敗の説明などを含める。
  - 契約の範囲内の値は極端でも正当とする。
  - 契約の範囲内での例外停止と、説明が誤る・壊れることを Important にする。
  - 「例外で止まり、回避が容易」を Nit から外す。
  - 変更の理由は `policies/CHANGELOG.md` に書いた。基準の本文には pytest の例を書いていない。

確認したこと: `claude plugin test`（5 件）、validate、tsc、モデルなしの prepare → finish（プロンプトに外枠 v0.5 と検証基準 v0.5 が入り、届ける文にも v0.5 と出る）。

## v0.5 での再検証（正解 A〜E、2026-12-19）

方法:

- 段階 2 でサブエージェント版が使った**同じ指摘**を、`/slop-verify-findings` で検証役に渡した。レビューはやり直していない。
- 範囲の文と検証役の設定（opus・xhigh）も段階 2 と同じにした。変えたのは検証基準（v0.4 → v0.5）と外枠の版名だけ。
- 1 件ずつ、tmux の e8 で対話のセッションを起動して流した。

| 正解 | 指摘 | 証明された Important（v0.4 → v0.5） | 上がった／下がった | 正解のバグ | 時間・費用 |
|---|---|---|---|---|---|
| A | 23 | 3 → 13 | 12／0 | #8 Nit → **Important** | 19.5 分・5.71 USD |
| B | 13 | 1 → 6 | 5／0 | #4 Nit → **Important** | 31.5 分・4.92 USD |
| C | 19 | 7 → 13 | 6／0 | #17 契約不明 → **Important** | 36.8 分・5.28 USD |
| D | 17 | 4 → 8 | 7／0 | （レビューが見逃し） | 21.3 分・5.42 USD |
| E | 22 | 3 → 12 | 10／0 | #1 Important のまま | 16.8 分・4.28 USD |
| 計 | 94 | 18 → 52 | 40／0 | 4 件とも Important | 平均 25.2 分・計 25.61 USD |

- 節ごとの件数（94 件）: 証明された Important 18 → 52、実害未証明・実行環境 2 → 2、未証明・契約不明 12 → 13、Nit 62 → 27。
- 5 回とも点検を通った（status ok）。5 つのリポジトリは変更なし。
- 正解 E のレビューにあった正解 A のバグ（#11）も、Nit から Important に移った。
- 正解 C の #17 は、検証役が文書化された `pytester.runpytest_inprocess` を使って、そのあとの別のテストが失敗することを示し、契約不明から Important に移った。

上がった主なもの（正解のバグ以外）:

- 失敗の説明が `representation of details failed` に置き換わるもの。A・B・E に多い。例: dataclass の numpy のフィールド、approx の型違い、namedtuple、bytearray、datetime の list。
- 設定値や入力で INTERNALERROR になるもの（C の空の `log_format`、D の `__repr__` の壊れた例外、D の標準の doctest のフラグ名）。
- 極端な値での例外（A #21 の `timedelta` に `rel=1e7`）。
- 文書と違う動き（D #15 の NUMBER の許容誤差）。

解釈:

- 狙い（正解のバグを「見送ってよい」と届けない）は達成した。v0.4 では、見つけた正解のバグ 4 件のうち Important は 1 件だったが、v0.5 では 4 件とも Important になった。
- 推論: 動きは 40 件すべてが上向きで、下がったものはない。段階 2 で 2 つの版の間の食い違いは 94 件中 5 件（向きはまちまち）だった。これと比べると、実行ごとのばらつきではなく、v0.5 の規則による系統的な変化と考えられる。
- 一方で、証明された Important は 94 件中 52 件（55%）になった。追加の 34 件のうち、開発者が直すものがどれだけあるかの正解はない。とくに「説明が内部の例外に置き換わる」（失敗そのものは正しく報告される）と「極端な値」の規則が、件数を押し上げている。

### あとで pytest で直されたか（2026-12-19 に調べた）

方法:

- 答え合わせ用の clone を最新（origin/main 45dea6ca7、2026-12-19）にした。
- 94 件の指摘それぞれについて、修正の直前から最新の main までで、その場所（前後 15 行）に触れたコミットを `git log -L` で探した。
- 見つかったコミットの差分を読み、指摘を直したものか、行が近いだけかを分けた。

結果:

- v0.5 で Important に上がった 34 件のうち、正解ではない 31 件で、最新の main までに直されたのは E#11 だけだった。E#11 は正解 A と同じバグ。ほかの 30 件の場所に触れたコミットは、正解の修正だけだった。正解の修正が近くの行に触れた B#9・C#5・E#7 も、差分を読むと別の話だった。
- 正解ではない修正が 1 件あった。PR #15238（changelog は bugfix #15237、2026-11-28 に merge）は、C の修正の直前の翌日に入り、レビューの C#1（別のスレッドがロガーを登録すると `loggerDict` を回す途中で RuntimeError）を直した。C#1 は v0.4・v0.5 とも Important だった。
- 「あとで直された」指摘（正解 A・B・C・E と C#1。A のバグは E#11 としてもう一度出てくるので 6 件）が、どの節に入ったか:

| 節 | v0.4（件数・うち直された） | v0.5（件数・うち直された） |
|---|---|---|
| 証明された Important | 18・2 | 52・6 |
| 実害未証明・実行環境 | 2・0 | 2・0 |
| 未証明・契約不明 | 12・1 | 13・0 |
| Nit（見送ってよい） | 62・3 | 27・0 |

解釈:

- v0.4 は、直された 6 件のうち 3 件を「見送ってよい」、1 件を「人の判断が必要」に入れていた。v0.5 は 6 件すべてを Important に入れ、見送ってよいに入れたものは 0 件だった。
- 推論: Important のうち直されたものの割合は、v0.4 で 11%（2/18）、v0.5 で 12%（6/52）で、ほぼ同じ。Important を 3 倍に広げても、この目安では質は下がっていない。
- ただし、件数がとても少ない。また、観察できた期間が短い（A は修正の直前から 4 日、B は 10 日、C・E は 3 週間、D は 3 か月）。そして「まだ直されていない」は「バグでない」の証拠にならない。増えた 30 件が開発者にとってバグかどうかは、この調べ方では決められない。
