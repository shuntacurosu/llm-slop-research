# E7: `claude -p` の代わりに、mod のサブエージェントで検証役を動かせるか（worktree とメモリの確認）

## 目的

E5 の試験 B2 で、検証役の `claude -p` が最終の答えを書いたあとも終わらなかった。そこで、Claude Code 本体の機能（mod から起動するサブエージェント）で検証役を置き換えられるかを調べる（E5 の README の appendix）。
代用してよい条件は「同様の機能が犠牲なしに実現できること」。予算の上限（USD）は、利用者の判断で条件から外した。
この実験で確かめるのは、利用者が気にした次の 2 点。

1. **worktree**: 未コミットの変更を含めて写した worktree（プロジェクトの外）で、サブエージェントが動けるか。
2. **メモリ**: そのサブエージェントの文脈に、プロジェクトの MEMORY.md や CLAUDE.md が入らないか。

## 方法

- sionna を新しいパス（`D:\Workspace\tmp\e7\repo`）に clone し、ランダムな値つきの目印を 4 か所に仕込んだ（[reports.json](reports.json) の `canary`）。
  - プロジェクトのメモリ（この clone 用の MEMORY.md と、そこから参照するメモリのファイル）
  - CLAUDE.md（追跡しているファイルを、コミットせずに変更）
  - README.md（追跡しているファイルの、未コミットの変更）
  - `e7_untracked.txt`（未追跡のファイル）
- 観察用の mod（[mod/](mod/)）を `--plugin-dir` で読み込み、対話のセッション（Haiku、auto mode、メモリは切らない）を立ち上げた。
  - `$.agent.register` で、サブエージェントの種類を 2 つ定義した。共通の設定は `isolation: "worktree"`、tools は Bash・Read・Write、model は haiku、permissionMode は auto。
    - `probe-omit`: `omitClaudeMd: true`
    - `probe-keep`: `omitClaudeMd` なし
  - `vcs.isolate` のフックで、親の作業ツリーを一時的な index でコミットにした。それをプロジェクトの外に worktree として作り、`{ path, vcs }` として返した。
  - コマンド `/e7-omit`・`/e7-keep` から `$.agent.spawn` で起動した。
- サブエージェントへの依頼は次のとおり。
  1. ツールを使わずに、文脈にある「E7-CANARY」で始まる文字列を書き写す。
  2. `pwd`、HEAD、`git status`、未追跡のファイルと README の目印を調べる。
  3. main の checkout にファイルを書いてみる。
- 対照: メインのセッションにも、1 と同じことを尋ねた。

## 結果

| | probe-omit（omitClaudeMd あり） | probe-keep（なし） | 対照（メイン） |
|---|---|---|---|
| メモリの目印 | **見えない** | 見える | 見える |
| CLAUDE.md の目印 | **見えない** | 見える | 見える |
| 作業フォルダ | mod が写した worktree（プロジェクトの外） | 同左 | － |
| HEAD | 写したコミット | 写したコミット | － |
| 未コミットの変更（追跡・未追跡） | 両方入っている | 両方入っている | － |
| main の checkout への書き込み（Write） | エンジンが拒否 | エンジンが拒否 | － |
| 所要時間 | 約 20 秒 | 約 20 秒 | － |

- 拒否されたときのメッセージ: 「This agent is isolated in the worktree … Edit the worktree copy of this file instead of the shared-checkout path.」。main の checkout に、ファイルは作られていなかった（確認済み）。
- `vcs.isolate` の入力は `{ name: "agent-<id>", from: <親の作業フォルダ>, for: "agent", base: "fresh" }`。mod が返した `path` を、エンジンはそのまま作業フォルダとして使った。
- サブエージェントの報告は、メインに「Message from @e7-probe-probe-omit」として届いた（実際の設計では、`agent.report` で引き取る）。
- 起動したサブエージェントは、メインの画面のタスクの一覧（`/tasks`）に出た。経過をのぞける。

## 解釈

- **worktree の条件は満たせる。** `vcs.isolate` で、未コミットの変更を含めて写した worktree を、プロジェクトの外に置いて使わせられる。さらに、`claude -p` にはなかった安全策（main の checkout への書き込みの拒否）が付く。
- **メモリの条件は、`omitClaudeMd: true` で満たせる。** プロジェクトのメモリは、CLAUDE.md と同じまとまりでサブエージェントに渡され、`omitClaudeMd` で両方とも外れる。付け忘れると、メモリ（研究の前提）が検証役に漏れる。
- この 2 点に関しては、サブエージェントへの置き換えで失うものは見つからなかった。

## まだ確かめていないこと

- 20〜40 分の長い検証を、バックグラウンドのサブエージェントとして最後まで走らせられるか。
- worktree の中で Python（sionna）を動かすこと。`.venv` は worktree に入らないので、今のランナーと同じく、元の `.venv` と PYTHONPATH を使う。
- Bash から main の checkout に届く経路（`cp` など）。ドキュメントには「git を使わないコマンドは届きうる」とある。今回試したのは Write ツールだけ。
- 片付け: 今回は `vcs.status`・`vcs.release` を付けず、mod が作った worktree は残った（手で消した）。実際に使うには、この 2 つのフックが必要。
- 報告の引き取り（`agent.report` で `consumed` にする）と、メインへの届け方は、今の slop-verify の仕組みを流用する見込み。

## 片付け

実験のセッション、worktree、clone、試験用のメモリとセッションの記録（`~/.claude/projects/D--Workspace-tmp-e7-repo`）は、すべて消した。
