# slop-verify

`/code-review` などの読むだけのレビューが出した指摘を、実行できる検証役（`claude -p`）に渡し、
検証基準に従って事象と実害を証明させる部品。結果は `report.md` と `verdicts.json` で返す。

## 使い方

```
node bin/verify-findings.mjs --repo <リポジトリ> --findings <指摘の JSON> --scope <レビュー対象の説明>
    [--rev <コミット>] [--snapshot] [--profile <名前|パス>] [--out <出力先>]
    [--venv auto|reuse|sync] [--policy <path>] [--budget <USD>] [--model opus] [--effort xhigh]
    [--keep] [--dry-run] [--run-id <id>]
```

- `--findings`: レビューが出した JSON の配列を受け付ける。`-` なら標準入力から読む。JSON ブロックを含む本文（`/code-review` のサブエージェントの最終出力そのもの）でもよい。
- `--rev`: 検証するコミット。既定は HEAD。
- `--snapshot`: 未コミットの変更（未追跡のファイルを含み、ignore されたものは除く）をコミットにして検証する。
  一時的な index で作るので、利用者の index と作業ツリーには触れない。
- `--venv`: Python 環境の選び方。
  - `reuse`: `--repo` の `.venv` を流用し、PYTHONPATH で worktree の `src` を読ませる。
  - `sync`: worktree で `uv sync` を実行する。
  - `auto`（既定）: 検証するコードとロックファイル（profile の `lockFiles`）が `--repo` と同じなら `reuse`。違えば止まり、どちらかを選ぶよう求める。
- `--policy`: 検証基準のファイル。既定は `policy/REVIEW.md`（v0.4）。
- `--idle-min`（既定 10）、`--max-min`（既定 120）: 見張り。検証役が判定と報告書を書き終えたあと `--idle-min` 分たってもプロセスが終わらないとき、または全体で `--max-min` 分を過ぎたときに止める。前者は記録したうえで通常の終了として扱う。
- `--keep`: 終わった後も一時的な worktree を残す。失敗したとき、または点検を通らなかったときは、指定しなくても残す。
- `--dry-run`: worktree の作成とプロンプトの組み立てまでを行い、検証役は起動しない。

## mod として使う（`/code-review` の報告を検証済みの報告に差し替える）

対話のセッションで、この plugin を読み込む。

```
claude --plugin-dir <このリポジトリ>/plugins/slop-verify
```

1. `/code-review` のサブエージェントを、`skill.prompt`（code-review）→ `turn.start` → `turn.complete` の agentId で見分け、全件（nit を含む）を受け取る。
2. 報告が親に届く直前（`agent.report`）に、ランナーを `$.process.spawn` で起動する。親には、指摘を含まない差し替えの文を渡す。
3. 30 秒ごとに `run.json` を見る。終わっていたら、`delivery.md`（検証済みの報告）を新しいプロンプトとして届ける。
4. 検証が失敗したとき、または 60 分を過ぎても終わらないときは、元の指摘を「未検証」と付けて届ける。

環境変数:

| 変数 | 意味 |
|---|---|
| `SLOP_VERIFY_POLICY` | 検証基準のファイル（既定は `policy/REVIEW.md`） |
| `SLOP_VERIFY_PROFILE` | profile の名前（既定は `sionna`） |
| `SLOP_VERIFY_OFF=1` | 何もしない |
| `SLOP_VERIFY_CHILD=1` | 検証役の中であることを示す（ランナーが付ける）。mod は何もしない |

制約:

- `claude -p` では動かない（`agent.report` が呼ばれない）。`-p` で使うときは、ランナーを直接呼ぶ。
- 検証するのは、レビューが終わったときの作業ツリーを写したコミット。別のブランチや PR を対象にしたレビューには対応しない。
- mod を再読み込みすると、実行中のランナーも止まる。

## 処理の流れ

1. 指摘を読み、番号（id）を付ける。
2. 検証するコミットを決める（`--snapshot` なら作業ツリーを写したコミット）。
3. profile の `tmpRoot` の下に、一時的な worktree を作る（detached）。
4. Python 環境を用意する。
5. 外枠（`templates/wrapper.md`）、検証基準（`policy/REVIEW.md`）、指摘から、プロンプトを組む。
6. 検証役を起動する。
   - コマンド: `claude -p --permission-mode auto --output-format json --max-budget-usd`。
   - 環境変数: `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`（プロジェクトのメモリを読ませない）、`SLOP_VERIFY_CHILD=1`（mod から検証を重ねて起動しないための目印）、`PYTHONDONTWRITEBYTECODE=1`。
7. 結果を点検する。
   - HEAD が変わっていないこと。
   - 出力先（`slop-exp/`）の外で、ファイルが変わっていないこと。
   - `verdicts.json` の形式が正しく、全部の id に判定があること。
8. 結果を出力先に集め、worktree を消す。
9. `delivery.md`（セッションに返す文）を書く。節は「証明された Important」「Important（実害未証明・実行環境）」「未証明・契約不明（人の判断が必要）」「Nit」の 4 つ。

## 出力

| ファイル | 中身 |
|---|---|
| `report.md` | 検証役の報告書 |
| `verdicts.json` | 指摘ごとの判定 |
| `work/` | 検証役が書いたスクリプトと出力 |
| `findings.json` | 番号を付けた入力 |
| `prompt.md` | 検証役に渡したプロンプト |
| `run.json` | 実行の記録（コミット、検証基準の版、費用、時間、点検の結果、状態） |
| `raw/` | 検証役の生の出力 |

`run.json` の `status` は次のどれか。

- `ok`: 検証が終わり、点検もすべて通った。
- `invalid`: 検証は終わったが、点検を通らなかった。
- `failed`: 途中で止まった。
- `dry-run`: `--dry-run` で、検証役を起動しなかった。

## 版

- 外枠: v0.4（`templates/wrapper.md`）
- 検証基準: v0.4（`policy/REVIEW.md`。元は `policies/REVIEW-v0.4.md`）

試験の記録は [experiments/E5-verify-runner](../../experiments/E5-verify-runner/) にある。
