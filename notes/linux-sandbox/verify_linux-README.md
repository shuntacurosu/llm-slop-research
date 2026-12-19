# E8 段階 1：Linux（Docker）での MXC の確認（2026-12-19）

main_session からの依頼で、MXC の Node SDK（`@microsoft/mxc-sdk` 0.8.0）が Linux（bubblewrap）で bash のコマンドを閉じ込められるか、またコンテナの中で Claude Code が動くかを確かめた。auth token は、どのファイルにもイメージにも書いていない。

## 環境

- Docker Desktop 29.2.1（Linux エンジン、カーネル 6.18.58.1-microsoft-standard-WSL2、cgroup v2、AppArmor なし）
- イメージ `e8-mxc-linux:1`（`image/Dockerfile`）: node:22-bookworm（Debian 12.15）、bubblewrap 0.8.0、Python 3.11.2、git 2.39.5、Node 22.24.0、mxc-sdk 0.8.0（固定）、claude-code 2.1.353
- pytest: `pytest-src/` は D:/Workspace/tmp/e8/15607 を clone した写し（Windows 側のため CRLF）。コンテナの中では、これをさらに clone して LF で取り出し、`git worktree add` で写しを作った。venv は `pip install -e ".[dev]"` で、元の checkout を editable で入れている。

## ファイル

| ファイル | 中身 |
|---|---|
| `image/Dockerfile`, `image/package.json` | 試験用のイメージ |
| `probe/run.mjs` | SDK を直接呼ぶ試作（Linux 版） |
| `probe/timeline.mjs` | タイムアウトの時系列を見る試作 |
| `sandbox-exec-bash.mjs` | slop-verify の `sandbox-exec.mjs` を bash 用に直した試作（下の「変更点」） |
| `spec.json` | 最初のコンテナ（/work 配置）の sandbox.json |
| `seccomp-bwrap-s5.json` | 最小の seccomp プロファイル（moby の既定に 5 つの syscall を足したもの） |
| `seccomp-default.json` | 元にした moby の既定プロファイル（github.com/moby/profiles） |
| `seccomp-bwrap-s4.json`, `seccomp-bwrap-s6.json` | 比較用（s4 は動かない、s6 は動く） |

## A. MXC で bash を閉じ込める

### 1. getPlatformSupport()

`{"isSupported":true,"reason":"","availableMethods":["bubblewrap"]}`。`isolationTier` は出ない（Windows の `wxc-exec --probe` だけが返す値）。LXC は入れていないので出てこない。

**注意**: `bwrap --version` が 0.5.0 以上かどうかしか見ていない。既定の Docker では bwrap が名前空間を作れないのに `isSupported: true` が返る。そのため、試作の `--probe` では `true` を 1 回実際に流して確かめるようにした。

### 2. lxc-exec が組み立てるもの（strace で確認）

`commandLine` は `bwrap … -- sh -c "<commandLine>"` として渡される（シェルの文字列）。bwrap の主な引数は次のとおり。

- `--unshare-user --unshare-pid --unshare-ipc --unshare-uts --unshare-net`（ネットワークの既定は block）
- 既定で読み取り専用になるもの: `/bin /sbin /lib* /usr/bin /usr/sbin /usr/lib* /usr/libexec /usr/share /etc`（**/etc は全体**）、resolv.conf 系
- `--dev /dev --proc /proc --tmpfs /tmp`
- readwritePaths → `--bind`、readonlyPaths → `--ro-bind`、deniedPaths → `--ro-bind /dev/null <path>`
- `--clearenv` と `--setenv NAME VALUE`（**値が bwrap の argv に載るので、コンテナの中の ps から見える**）
- `--die-with-parent` は付かない

### 3. 各項目

ポリシー: 読み書きは写し（/work/wt）だけ。読み取り専用は venv、元の `.git`、cmdDir と、getAvailableToolsPolicy（/usr/local/{bin,sbin}）。一時フォルダの方針（getTemporaryFilesPolicy）は入れていない（下の「罠」を参照）。

| 項目 | 結果 | 根拠 |
|---|---|---|
| (a) 写しに書ける | ○ | rc=0。外から見て中身が届いている |
| (b) 写しの外に書けない | ○（注意あり） | 読み取り専用のマウント（.git、venv、/etc）は `Read-only file system`。マウントしていない場所（/work/pytest/x、/x、/tmp/x）は **rc=0 で成功したように見えるが、サンドボックスの使い捨ての tmpfs に書かれただけ**で、外には何も残らない |
| (c) 元の checkout を読めない | ○（注意あり） | /work/pytest には .git しか見えず、README.rst は No such file。ただし **`git show HEAD:README.rst` や `git branch -a` で、コミット済みの中身とすべての ref は読める**（.git を読み取り専用で見せているため。Windows も同じはず） |
| (d) PYTHONPATH=写し/src で approx.py | ○ | `_pytest.__file__` = /work/wt/src/_pytest/__init__.py、`200 passed in 1.09s`（サンドボックス込みで約 1.6 秒）。_version.py は git で無視されるので、写しに手で写した |
| (e) git の読み書き | ○ | log・status・diff は動く。add・commit・stash・branch・tag・restore・config はすべて `Read-only file system` で失敗（index.lock、refs の lock、config の lock）。外から見て履歴は変わらない |
| (f) ネットワーク | ○ | lo だけ。curl は名前解決できず（rc=6）、socket は `ENETUNREACH`。コンテナ自体は外に出られる（200） |
| (g) timeoutMs で止まる | **× → 試作で ○** | 下を参照 |
| (h) 終了コード | ○ | 7→7、false→1、未知のコマンド→127、kill -9 $$→137、255→255、300→44、python の sys.exit(3)→3 |

### (g) タイムアウト

MXC 0.8.0 のままでは止まらない。lxc-exec は時間になると `{"error":{"code":"backend_error","message":"script timed out after 3000ms"}}` を stderr に出し、255 で終わる。しかし strace で見ると、SIGKILL を送っているのは**外側の bwrap だけ**だった。名前空間の init にあたる内側の bwrap は PID 1 に付け替えられて生き残り、コマンドは最後まで走る（`sleep 30` は 30 秒後に "end" を出した）。bwrap の init はすべての子が終わるまで待つので、バックグラウンドの子（`(sleep 100 &)`、`setsid`）が 1 つ残るだけで、サンドボックスは終わらない。TERM を無視するループは止まらなかった。

試作の対策（両方入れた）:
1. サンドボックスの中: ラッパーを `exec` で最初のプロセスにする。ラッパーは本体を走らせ、終わったら `kill -KILL -1` で残りを片付ける（-1 は自分と pid 1 を除くので、ラッパー自身と init は残る）。タイマーも時間になったら同じことをする。MXC の timeoutMs は T+5 秒にしておく。
2. 外側: lxc-exec が終わってから 0.5 秒後と、ガードの時刻に、`/proc/*/cmdline` にこの回の id を含むプロセスを SIGKILL する（内側の bwrap = 名前空間の pid 1 を殺せば全体が終わる）。

結果: `sleep 30`、二重 fork、setsid、TERM を無視するループのどれも 3.03 秒で終わり、code 137、`timedOut: true`、残るプロセスはなし。本体がすぐ終わって子だけ残る場合も 23ms で返る。コマンドが自分で `kill -9 -1` を打ってラッパーを殺した場合も、外側の片付けで 0.5 秒で終わった（killedLeftovers: 2）。

### 4. Docker の起動オプション

| オプション | 結果 |
|---|---|
| なし | × `bwrap: No permissions to create new namespace`（既定の seccomp が clone・unshare の名前空間フラグを止める） |
| `--security-opt apparmor=unconfined` | × 同じ（Docker Desktop に AppArmor はない） |
| `--cap-add SYS_ADMIN`（＋systempaths=unconfined） | × `bwrap: pivot_root: Operation not permitted` |
| `--security-opt seccomp=unconfined` | ○（root でも `--user node` でも、`--cap-drop ALL` でも） |
| `--privileged` | ○。ただし root で動かすと、サンドボックスの中に全 capability が残る（CapEff 000001ffffffffff） |
| **自作の seccomp（`seccomp-bwrap-s5.json`）** | ○ **これが最小**。moby の既定プロファイルから clone の引数制限の規則 2 つを外し、`clone`・`unshare`・`mount`・`umount2`・`pivot_root` を無条件で許す。pivot_root を抜くと失敗、umount2 を抜くと `unmount old root` で失敗する |

すすめる起動の形（全項目をこれで流し直して通った）:

```
docker run -d --init --user node --cap-drop ALL --security-opt no-new-privileges \
  --security-opt seccomp=D:/Workspace/tmp/e8/linux/seccomp-bwrap-s5.json ... e8-mxc-linux:1 sleep infinity
```

- `--user`（root 以外）: root で動かすと、サンドボックスの中にも Docker の既定の capability が残る（CapEff a80425fb）。一般ユーザーなら 0。
- `--init`: ないと、コマンドごとに `[bwrap] <defunct>` が PID 1（sleep infinity）の下にたまる。
- Git Bash から呼ぶときは `MSYS_NO_PATHCONV=1` が要る（下の「罠」を参照）。

### 5. sandbox-exec.mjs を bash 用にするときの変更点（試作: `sandbox-exec-bash.mjs`）

1. **コマンドのファイル**: `.ps1`、BOM、CRLF をやめ、`.sh`、BOM なし、LF にする。
2. **prelude**: `$ErrorActionPreference`、OutputEncoding、`$PSStyle`、`Set-Location` をやめ、`cd -- '<cwd>' || exit 125` だけにする。UTF-8 はそのままで通る。
3. **コマンドの渡し方**: lxc-exec は `sh -c "<commandLine>"` で実行する。`exec '/bin/bash' --noprofile --norc '<run.sh>' '/bin/bash' '<cmd.sh>' <秒>` のように、シングルクォートでくるむ（`'` は `'\''`）。`exec` でラッパーを最初のプロセスにするのが要点。
4. **終了コード**: `$LASTEXITCODE` と `$Error.Count` の扱いは要らない。bash は最後のコマンドの値を返し、それがそのまま届く。ただし MXC の自前のタイムアウトも 255 を返すので、コードだけでは区別できない（試作では、ラッパーのタイマーが印を出し、137 と `timedOut` で知らせる）。
5. **タイムアウト**: 上の (g) の 2 段の対策が必須。
6. **一時フォルダ**: Linux の `getTemporaryFilesPolicy()` は専用の一時フォルダではなく **`/tmp` 全体**を返し、それが読み書き可で bind される。入れずにおけば、bwrap の専用の tmpfs `/tmp` になる（実行ごとに空、終われば消える。pytester の tmp_path はそこで動く）。
7. **環境変数**: Windows 版は `...process.env` をまるごと渡している。Linux では `--setenv NAME VALUE` が bwrap の argv に載り、コンテナの中の ps から見える。親が `CLAUDE_CODE_OAUTH_TOKEN` などを持っていれば、それがサンドボックスに入り、写し（読み書き可）に書き出すこともできる。試作では許可リスト（PATH、HOME、LANG など）に変えた。
8. **cmdDir**: サンドボックスの中から `.sh` を読むので、readonlyPaths に足す。
9. **要らなくなるもの**: `ui.allowWindows`、STATUS_DLL_INIT_FAILED（0xC0000142）の案内、Git のインストール先の読み取り許可（/etc/gitconfig と /usr/{lib,share}/git-core は最初から見える。~/.gitconfig は見えないが、同じ uid なので safe.directory は要らない）。
10. **--probe**: getPlatformSupport() だけでは足りないので、`true` を 1 回流して確かめる。
11. **mod 側**: 検証役のツールを PowerShell から Bash に替える。検証役への説明には、次を書き添える。写しの外への書き込みは成功したように見えても捨てられる。変更を git restore で戻せないので、`git diff | git apply -R` か `git show HEAD:<f> > <f>` を使う（どちらも動いた）。

## B. コンテナの中の Claude Code

手順:
1. イメージで `npm install -g @anthropic-ai/claude-code`（2.1.353）。認証はイメージに入れない。
2. `~/.claude/settings.json` を読み取り専用でマウントする: `-v C:/Users/<user>/.claude/settings.json:/run/cc/settings.json:ro`
3. コンテナの中で、トークンを環境変数に入れてから呼ぶ:
   `export CLAUDE_CODE_OAUTH_TOKEN="$(jq -r .env.CLAUDE_CODE_OAUTH_TOKEN /run/cc/settings.json)"; claude -p "..."`

結果: `pong` が返った（rc=0、約 2.6 秒）。`--output-format json` では is_error: false、model は claude-sonnet-5-5、cost は $0.017。`docker inspect` の Env にトークンは出ない。-p なので、初回の案内や信頼の確認は出なかった。

注意:
- トークンだけを渡すので、settings.json の `model` などは効かない（既定のモデルになる）。必要なら `--model` で指定する。
- `docker run -e CLAUDE_CODE_OAUTH_TOKEN=<値>` はやめる（docker inspect と、ホストのプロセスの引数に残る）。
- slop-verify の実行役をこのコンテナで使う場合、cc の環境にはトークンがある。そのため、上の 7 の許可リストが必須。

## 踏んだ罠

1. Git Bash から `docker run -w /opt/mxc` → `D:/ProgramData/Git/opt/mxc` に書き換えられた。`MSYS_NO_PATHCONV=1` で防げる。
2. 読み取り専用で bind した Windows のフォルダから git clone すると `dubious ownership` で失敗した。`git -c safe.directory=...` は upload-pack に届かないので、`git config --global` で足す必要があった。
3. getPlatformSupport() は、bwrap が動かない環境でも isSupported: true を返す。
4. getTemporaryFilesPolicy() は Linux では /tmp 全体を返す。
5. 写しの外への書き込みが黙って成功する（tmpfs に消える）。
6. MXC のタイムアウトがコマンドを止めない（上の (g)）。
7. PID 1 が子を回収しないコンテナでは、bwrap のゾンビがたまる。`--init` で防げる。
8. 環境変数の値が bwrap の argv に載る。
9. pytest の `_version.py`（git で無視される）が写しにない。
10. Windows 側の clone は CRLF になる。コンテナの中で clone し直せば LF になる。
