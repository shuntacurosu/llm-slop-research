# slop-verify の汎用化と shuntacurosu-plugins への追加

## 目標

slop-verify を sionna・pytest・この機械に依存しない形にして、shuntacurosu/shuntacurosu-plugins に載せる。まっさらなリポジトリで、マーケットプレイスから入れて動くことを確かめる。

## 完了の判定（偽にできる形）

1. shuntacurosu-plugins の PR が、`plugins/slop-verify` と marketplace.json の項目を足し、CI（`claude plugin validate --strict`）が通る。
2. この機械（Windows）で、別の設定フォルダ（`CLAUDE_CONFIG_DIR`）の Claude Code に、そのブランチからマーケットプレイスを足してプラグインを入れる。環境変数も手作業の `npm install` もなしで、新しく作ったリポジトリ（仕込んだバグ 1 件）に `/slop-verify-findings` を流すと、status ok・サンドボックス MXC で、仕込んだバグが証明された Important として届く。
3. 研究リポジトリから `plugins/slop-verify` を外し、マーケットプレイスへの案内に替える（PR 1 の merge のあと）。

## 範囲と厳しさ

- 公開のマーケットプレイスに載せるが、revert で戻せる。厳しさは中から高。各段階を、モデルなしの prepare・finish、`claude plugin test`、validate で確かめる。最後に、実物のインストールで確かめる。
- 範囲に入れないもの:
  - Linux・macOS のサンドボックス。今は Windows（pwsh）だけ。ほかの OS では、サンドボックスなしで動き、前後の比較で書き込みを見つける。bash 用の実行役は、verify_linux の試作をもとに次の段階で入れる。
  - 英語への翻訳。届ける文と外枠は日本語のまま。

## データの形

profile（手で書く JSON、既定は sionna）をやめて、リポジトリごとに自動で決まる設定にする。

```
RepoSetup = {
  python?: { exe, pythonpath }   // リポジトリの .venv があるときだけ（Windows は Scripts/python.exe、ほかは bin/python）
                                 // pythonpath は、src があれば <写し>/src、なければ <写し>
  copyIgnored: string[]          // 自動: pythonpath の下で git が無視している .py（生成された版のファイルなど）
  submodules: boolean            // 自動: .gitmodules があれば
  rules: string[]                // リポジトリの .claude/slop-verify.json だけで指定
  sandboxReadonly: string[]      // 同上
}
```

上の自動の値は、リポジトリの `.claude/slop-verify.json`（任意）で上書きできる。写しと記録は、プラグインのデータのフォルダ（`CLAUDE_PLUGIN_DATA`）の `worktrees/`・`runs/` に置く。

## 段取り（もっとも不確かなものから）

| 段階 | 中身 | 確かめ方 |
|---|---|---|
| 0 | 試作: SDK の実行時の npm install とデータのフォルダからの読み込み、`CLAUDE_PLUGIN_DATA` の有無とパスの長さ | 実際に動かす |
| 1 | 研究リポジトリの今の状態（E8 の記録、サブエージェント版、v0.5）を commit し、PR にする | git の状態、秘密情報の確認 |
| 2 | マーケットプレイスのブランチに、プラグインを**そのまま**取り込む（commit 1）。author・license・LICENSE を足す（commit 2） | validate --strict |
| 3 | 使っていない仕組みを消す（`--rev`・`--venv`・ロックファイル・予備の Python・profiles・`bin/` → `scripts/`） | plugin test、モデルなしの prepare・finish |
| 4 | RepoSetup（自動で決める ＋ 任意の `.claude/slop-verify.json`）と、データのフォルダの写し・記録 | 新しく作ったリポジトリと pytest の写しで、モデルなしの prepare・finish |
| 5 | SDK の実行時のインストール | データのフォルダを空にして、モデルなしの prepare で MXC が使えるようになる |
| 6 | 実物のインストールで通す（完了の判定 2） | 届いた報告、run.json |
| 7 | マーケットプレイスの PR を開き、CI を見守る | CI が通る |
| 8 | 研究リポジトリから外す PR（7 の merge のあと） | リンクの確認 |

判断の記録: [decisions.tsv](decisions.tsv)。実物のインストールの試験の記録: [live-test/](live-test/)（`sandbox.json` は、ユーザー名を含むパスがあるので除いた）。

## 進み具合（2026-12-19）

- 段階 0〜6 は済んだ。マーケットプレイスのブランチ `feat/slop-verify` に 6 つの commit がある。
- 段階 7（マーケットプレイスの PR）は止まっている。git の認証のアカウント（shuntacurosu-bot）に shuntacurosu-plugins への書き込みの権限がなく、push が 403 で拒否された。
- 段階 6 は、GitHub のブランチではなく、手元の worktree をマーケットプレイスとして足して確かめた。push のあとで、GitHub から入れ直して確かめる。
