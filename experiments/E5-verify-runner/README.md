# E5: 検証の本体（slop-verify ランナー）の試験

## 目的

手順 1（検証の段階の自動化）の最初の部品「検証の本体」を作り、次を確かめる。

- E4 と同じ入力で、E4 と同等の判定が出るか。
- 検証基準 v0.3 の変更（利用者向けの文書を優先する）で、項目 3 が Important になり、ほかの判定は変わらないか。

あわせて、mod から自動で呼ぶために必要なことを調べた。

## 事前の調べもの

### 未コミットの差分の写し方

- 一時的な index（`GIT_INDEX_FILE`）で `read-tree HEAD` → `add -A` → `write-tree` → `commit-tree` の順に実行し、作業ツリーをコミットにする。
- 試験用のリポジトリで確かめたこと:
  - 利用者の `.git/index` のハッシュと `git status` は、前後で変わらなかった。
  - 写したコミットには、変更したファイル、staged のファイル、未追跡のファイルが入った。削除したファイルと ignore されたファイルは入らなかった。
  - worktree に出すと、autocrlf の設定で改行が CRLF になる（中身は同じ）。

### プロジェクトのメモリ（盲検の条件）

- sionna の worktree（`D:\Workspace\tmp` の下）で `claude -p` を動かすと、sionna のプロジェクトのメモリが読み込まれた。読み込まれたのは研究の前提を含む 2 件。
  公式の文書にも「メモリはリポジトリ単位で、worktree の間で共有される」とある。
- `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` を付けると読み込まれなかった。ランナーはこの変数を付けて検証役を起動する。
- E4 は別のパスの新しい clone で動かしたので、この問題はなかった。

### `/code-review` が起こすイベント（[obs-code-review-events/](obs-code-review-events/)）

観察だけをする mod（[slop-obs-mod](obs-code-review-events/slop-obs-mod/)）を `--plugin-dir` で読み込んで調べた。
対象は小さな差分（off-by-one と未使用の変数を入れた関数）で、`claude -p "/code-review medium"` を 1 回実行した。費用は 0.24 USD。

- **呼ばれたイベントの順番**:
  1. `skill.prompt`（`skill: "code-review"`、`source: "built-in"`）
  2. `turn.start`（`agentId` つき。本文はスキルの本文と完全に一致）
  3. `tool.call`（Bash × 4。同じ `agentId`）
  4. `turn.complete`（同じ `agentId`。`e.answer` に全件）
- **呼ばれなかったイベント**: `claude -p` では、`agent.spawn` と `agent.report` は呼ばれなかった。
- **nit の扱い**: `e.answer` には 6 件（important 2、nit 4）が入っていた。`claude -p` の結果として表示されたのは important の 2 件だけ。nit を除いているのは親の側。
- **件数の上限**: レビュー役への指示（スキルの本文）に「最大 10 件。超えたら重要度の低いものから削る」とある。上限は、レビュー役の出力そのものに効く。
- **引き継ぎ文書の訂正**: 「`/code-review` の完了通知を書き換える手段はない」は、hooks については正しい。
  ただし mod には `agent.report` がある。サブエージェントの報告が親に届く前に呼ばれ、`{ text }` で本文を差し替え、`{ consumed }` で報告を引き取れる。
  `/code-review` でこのイベントが呼ばれるかは、対話のセッションでは未確認（`claude -p` では呼ばれなかった）。

## 方法（試験 A）

- **部品**: [plugins/slop-verify/](../../plugins/slop-verify/)
  - `bin/verify-findings.mjs`: ランナー
  - `templates/wrapper.md`: 外枠 v0.3
  - `policy/REVIEW.md`: 検証基準 v0.3
  - `profiles/sionna.json`: 実行環境の設定
- **入力**: E4 の base と同じ、E2 の基準側の 18 件（[input/e2-base-findings.json](input/e2-base-findings.json)）。
- **コード**: e1a72816 の一時的な worktree（detached）。
  - Python は main の checkout の `.venv` を流用した（`--venv reuse`）。`pyproject.toml` と `uv.lock` の差は 3 行ずつで、torch の版は同じ。
  - PYTHONPATH で worktree の `src` を読ませた。
- **検証役**: `claude -p`（opus、xhigh、permission-mode auto、`--max-budget-usd 40`）。環境変数は `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` と `PYTHONDONTWRITEBYTECODE=1`。
- **コマンド**:
  ```
  node plugins/slop-verify/bin/verify-findings.mjs --repo <sionna> --rev e1a72816 --findings experiments/E5-verify-runner/input/e2-base-findings.json --scope "src/sionna/sys 全体（コミット e1a72816）" --venv reuse --budget 40 --out experiments/E5-verify-runner/runA
  ```
- **成果**: [runA/](runA/)
  - `report.md`、`verdicts.json`
  - `work/`: 検証役のスクリプトと出力
  - `run.json`: 実行の記録と点検の結果
  - `raw/`: 生の出力

## 結果

| | E4 base（v0.2、手作業の構成） | 試験 A（v0.3、ランナー） |
|---|---|---|
| レビューの指摘 18 件の判定 | Important 8 / Nit 10 | Important 8 / Nit 10 |
| 新しい問題 | — | 2 件（どちらも Nit） |
| 所要時間・費用 | 23.6 分・6.10 USD | 22.2 分・6.34 USD |
| ランナーの点検 | — | HEAD は一致、追跡しているファイルの変更なし、判定の形式も正しく、全部の番号に判定あり |

- **18 件のうち 16 件は、E4 と同じ判定**だった。
- **id 2（get_pathloss の上りの並び順 = 項目 3）は Nit から Important に変わった**。v0.3 で加えた規則で期待したとおりの変化。
  - E4 で確定判定と食い違っていたのは項目 3 だけだった。そのため、この入力のうち #1 の項目に当たる指摘は、すべて確定判定（data/findings.yaml）と一致した。
- **id 11（PF スケジューラ、scheduling.py:231。#1 にはない問題）は Important から Nit に変わった**。
  - 試験 A の判断:
    - 既定の β=0.98 では、平均レートが 3.5e-44 で止まり、0 にならない。
    - FTZ（`set_flush_denormal(True)`）のときだけ、4323 スロット目で 0 になる。
    - 以上から「既定の環境では、実行して実害が見つからなかった」として Nit にした。
  - E4 の判断（base・treat の 2 本の検証役）:
    - β=0.5 では、149 スロット目に NaN になり、ほかの UT が資源を得られなくなる。
    - docstring は β∈(0,1) としているので、β=0.5 は契約の範囲内。「正当だが特定の使い方」として Important にした。
  - 試験 A は β を変えて試していない（report.md の #11 の節）。到達性を既定値でしか探していない、**検証役の調査漏れ**と見る。
    - 推論: 検証基準の「到達性」の点検は、特殊な入力でだけ起きるかを確かめるよう求めている。しかし、契約の範囲の中で症状が起きる入力を探すことまでは、はっきり書いていない。
- **新しい問題**:
  - id 19: CBS が 1 点の表を読み込むと、QhullError で構築に失敗する。
  - id 20: get_pathloss が不正な割り当てを受け付け、行がずれた出力を返す（契約外の入力でだけ起きる）。

## 解釈

- ランナーは、E4 で手作業で組んだ構成を再現した。E4 と同じくらいの時間と費用で、同等の判定を出した。
- v0.3 の変更が動かしたのは、狙った 1 件（項目 3）だけだった。
- 検証役の判断が割れた指摘が 1 件あった。証明の段階でも、調べる範囲（到達性をどこまで探すか）がそろわないと、判定が割れる。

## 追試: id 11 を β の範囲で確かめる（[followup-id11-beta/](followup-id11-beta/)）

E4 の base のスクリプト（f11b_pf_variants.py）を基にした。平均に下限を付ける対照（提案された修正にあたる）を加えたスクリプトを、e1a72816 の一時的な worktree で実行した。
import 元は worktree の `scheduling.py`。

| 条件 | NaN が初めて出るスロット | 結果 |
|---|---|---|
| β=0.98（既定）、CPU | 出ない | 平均は 3.5e-44 で止まる。UT1・UT2 は正常に割り当てを受ける |
| β=0.6、CPU | 出ない | 平均は 1.4e-45 で止まる |
| **β=0.5**、CPU・CUDA | **149** | 速さ 0 の UT0 が全 8 マスを取り続け、最後の 50 スロットで全 UT の実績が 0 |
| **β=0.3**、CPU | **86** | 同上 |
| β=0.5 ＋ 対照（平均に 1e-30 の下限）、CPU・CUDA | 出ない | 正常。下限が効いたこと（平均 = 1e-30）も確認 |

E4 の結果（β=0.5 で 149 スロット目に NaN になり、ほかの UT が割り当てを受けられなくなる）を再現した。

**利用者の裁定（2026-12-17）: id 11 は Important**（E4 を採る）。β≤0.5 は docstring の契約（β∈(0,1)）の範囲内で、「正当だが特定の使い方で、結果が静かに誤る」に当たる。

## 試験 A'：v0.4 の候補で id 11 だけを検証し直す（[runB-id11-v0.4/](runB-id11-v0.4/)）

- **検証基準 v0.4 の候補**（[policies/REVIEW-v0.4.md](../../policies/REVIEW-v0.4.md)）: v0.3 に次の 2 点を加えた。
  - 到達性の点検で、報告された例や条件で起きないときは止めない。原因の仕組みから、契約の範囲の中で起きる条件（値の範囲の端や境界など）を探し、探した範囲を書く。
  - 「実行して実害が見つからなかったもの」を Nit に置くのは、契約の範囲の中で起きる条件を探したうえで、とした。
  - 利用者が案 A を承認した。
- **入力**: 試験 A と同じ id 11（[input/e2-base-finding-11.json](input/e2-base-finding-11.json)）。ランナーに `--policy` を足し、v0.4 を指定した。
- **結果**: **Important、L3**。8.1 分・1.59 USD。点検はすべて通った。
  - 報告書に「到達性（契約の範囲の中で起きる条件の探索）」の節があり、規則どおりに探していた。
    - float32 の丸めの仕組みから、境界を「float32 に丸めた β が 0.5 以下」と特定した。β=0.49、0.5、0.50000006、0.51 などで確かめた。
    - 対照実験を 2 種類（clamp_min、nan_to_num）行い、3 つの実行経路（CPU eager、CUDA eager、CUDA compile）で同じ結果を得た。
  - レビューの「約 5,080 スロット」は、考えられる定義ごとに計算し直したうえで、どの定義とも一致しないとした。
  - チュートリアルとテストの β（0.9〜0.98）では起きないことも書いていた。到達性の範囲がはっきりした。
- **限界**: この規則は id 11 の食い違いから作ったので、id 11 で効くのは当然に近い。
  ほかの判定が動かないこと（新しい規則で探す範囲が広がり、過剰に Important が増えないこと）は、全件の試験で確かめる必要がある。

## 対話のセッションで `agent.report` が呼ばれるか（[obs-code-review-interactive/](obs-code-review-interactive/)）

psmux（tmux）で対話のセッションを立ち上げ、観察用の mod を `--plugin-dir` で読み込ませた。
E5 と同じ小さな差分に、`/code-review medium` を 1 回実行した。

- **呼ばれたイベントの順番**:
  1. `skill.prompt`（code-review）
  2. `turn.start`（agentId つき）
  3. `tool.call`（Bash × 4）
  4. `turn.complete`（同じ agentId。`e.answer` に 8 件、important 3・nit 5）
  5. **`agent.report`**（同じ agentId）
  6. メインの `turn.start`（本文は task-notification）
- **`agent.report` は呼ばれた。** `claude -p` では呼ばれなかったが、対話のセッションで裏で動く `/code-review` では呼ばれる。
  - `subagentType` は `general-purpose`、`provider` は `{ plugin: "engine", tier: "core" }`、`status` は `completed`。
    これだけでは `/code-review` と見分けられないので、`skill.prompt` → `turn.start` でつないだ agentId で見分ける。
  - `text` は**nit を除いた後**の報告（important 3 件）。全件は、直前（約 1 秒前）の `turn.complete` の `e.answer` にある。
  - 何もしない場合の `next(e)` の結果は `{ text, review: "cleared" }`（auto mode の確認を通ったという印）。
- **メインの反応**: 報告を受け取ると、メインはすぐにファイルを読み、コマンドを実行して指摘 1・2 を「確認済み」とした。そのうえで、修正の案を示して進めてよいかを尋ねた。
  未検証の指摘が届くと、メインがすぐ動くことを確かめられた（今回は修正の前に止まった）。

この結果から、mod の形③（`agent.report` で報告を引き取り、検証済みの報告をメインに渡す）は作れる見込みになった。
全件（nit を含む）は `turn.complete` で先に受け取れる。

## 試験 B1：mod の動作確認（[testB1-mod-smoke/](testB1-mod-smoke/)）

- **構成**:
  - plugins/slop-verify を mod として `--plugin-dir` で読み込んだ対話のセッション（psmux）を使った。
  - 新しい clone に、E5 と同じ小さな差分を入れた。
  - `/code-review medium` を実行した。
  - 検証基準は v0.4 の候補を使った（`SLOP_VERIFY_POLICY` で指定）。
- **1 回目**（attempt1-detached-failed）:
  - ランナーを Node の `detached` で切り離して起動した。git が 0xC000013A（Ctrl+C／コンソールの終了）で止まり、`failed` になった。
  - 普通のシェルからでも同じように再現した。Windows で切り離して起動した子プロセスから git を呼ぶと、打ち切られる。
  - 失敗したときの扱いは動いた。元の指摘 8 件を「未検証」と付けて届けた。
- **2 回目**（attempt2-spawn-ok）: mod の `$.process.spawn` でランナーを起動する形に変えたところ、`ok` になった。
  - **流れ**:
    1. `/code-review` が 30 秒で終わる。
    2. メインには、差し替えの文（指摘を含まない）が届く。
    3. メインは「検証済みの報告が届くまで、指摘への対応は始めません」と答えて待った。
    4. 検証は 6.1 分・1.41 USD で終わった。
    5. 検証済みの報告が、新しいターンとして届いた。
  - **メインの記録で確かめたこと**（[transcript-check.json](testB1-mod-smoke/transcript-check.json)）:
    メインに届いたのは、差し替えの文と検証済みの報告だけだった。**未検証の指摘（failure_scenario を含む本文）は、一度もメインに届かなかった。**
  - **判定**:
    - レビューの 7 件は、Important 1（moving_average の off-by-one、L3）と Nit 6 になった。新しい問題が 2 件（どちらも Nit）。
    - レビューが important とした 2 件のうち、window の値の検査がない件は Nit に下がった。理由は「docstring では window は標本数なので、0 以下は契約外。0 なら例外で止まり、回避も容易」。
  - **メインの反応**: 報告を受けると、メインは Important の 1 件を直すために worktree を作り、テストを書き始めた（試験なので、ここで止めた）。
- **既知の点**:
  - この clone には `.venv` がないので、main の checkout の Python を代わりに使った。run.json に警告として記録した。
  - mod を再読み込みすると、実行中のランナーも止まる（`$.process.spawn` の仕様）。その場合は、60 分を過ぎた時点で元の指摘が「未検証」として届く。

## 未決定（利用者の判断待ち）

- v0.4 の候補を、全件（18 件）で試すか。いつ試すか（約 7 USD・約 22 分。mod の試験と一緒に行うこともできる）。
- 試験 B2（e1a72816 の src/sionna/sys で、レビューから検証まで）と、v0.4 の全件の試験を行うか。
- 同じ入力で検証役を 2 本走らせ、判定が割れたものだけを再検証する方式にするか（費用は 2 倍）。

## 制約

- 試験 A は 1 回だけ。比べる相手の E4 も、同じモデル系列。
- id 11 の β=0.5 の再現は、追試（followup-id11-beta/）で確かめた。
