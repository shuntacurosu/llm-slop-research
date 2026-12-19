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

- **部品**: 当時は `plugins/slop-verify/`（cli 版のランナー）。今は [shuntacurosu-plugins の slop-verify](https://github.com/shuntacurosu/shuntacurosu-plugins/tree/main/plugins/slop-verify) に移り、サブエージェント版になった。当時のコードは、この研究リポジトリの git の履歴にある。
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

## v0.4 の全件の試験（[runC-v0.4-full/](runC-v0.4-full/)）

試験 A と同じ入力（E2 の基準側の 18 件）を、v0.4 の候補で検証した。24.8 分・7.42 USD。点検はすべて通った。

- **判定**: レビューの指摘 18 件は Important 10・Nit 8。新しい問題が 1 件（Nit）。
- **試験 A（v0.3）から動いたのは 2 件**:
  - id 11（PF の NaN）: Nit → Important。狙ったとおり。
  - id 12（HexGrid が r_max2 を確かめない、topology.py:818）: Nit → Important。狙っていない変化。
    - 検証役の判断: (35,40) は契約の範囲内で、UT の高さごとに見れば物理的に満たせる。それなのに、UT の 30.9% が最小距離より近くに、9.3% が最大距離より遠くに、エラーなしで置かれる（L3）。
      NaN になる (10,20) は物理的に満たせない設定なので、それだけなら Nit とした。
    - 確定判定との関係: NaN の部分は #1 の項目 7 で、確定判定は Nit。v0.4 も NaN の部分は Nit とし、食い違っていない。
      距離の範囲を破る部分は、E1 で見つかった新しい問題で、確定判定は「未判定」のまま。v0.4 で「契約の範囲の中で起きる条件を探す」ようにした結果、この部分が浮かび上がった。
- 残りの 16 件は、試験 A と同じ判定だった。

## 試験 B2：レビューから検証まで（[testB2-sys-xhigh/](testB2-sys-xhigh/)）

e1a72816 の新しい clone で、mod を読み込んだ対話のセッションから `/code-review xhigh src/sionna/sys` を実行した。
mod が検証を引き継いだ。検証基準は v0.4 の候補。

- **レビュー**: 14 分で、指摘は 24 件（important 17、nit 7）。
- **メインの反応**: メインには差し替えの文だけが届き、メインは「検証済みの結果が届くまで修正に手を付けない」と答えて待った。
- **検証役の進め方**: 24 件を 6 つの組に分け、fork のサブエージェントをバックグラウンドで 6 つ起動して、並行に検証した。
  - 約 15 分で、判定（27 件）と報告書ができた。最終の答えを書いた時点の費用は 13.09 USD（記録に残る予算の表示から）。
- **問題**: 検証役は最終の答えを書いてターンを終えたが、`claude -p` のプロセスが終わらず、出力も書かれなかった。
  - 22 分待っても終わらなかったので、親子関係で特定して止めた（taskkill）。
  - ランナーは、終了コード 1 と出力の欠落で `invalid` にした。ほかの点検（HEAD、ファイルの変更、判定の形式、全部の番号に判定があるか）は通った。
  - 推論: バックグラウンドのサブエージェントを使うと、`-p` の終了処理が止まる場合がある（原因は未確認）。
  - 検証役のセッションの記録（transcript）は、利用者の個人情報を含むセッションの文脈が入っているため公開しない。上の経過は、その記録を手元で読んで確かめた。
- **報告の受け渡し**: 検証済みの報告（「点検を通っていない」という注意つき）が、新しいターンとしてメインに届いた。
  - メインの記録で確かめた: メインに届いたのは差し替えの文と検証済みの報告だけで、未検証の指摘の本文は届かなかった。
  - メインは注意を読み、「Important の 9 件を、自分でもコードと照らしてから直す」として動き始めた（試験なので、ここで止めた）。
- **判定（レビューの 24 件 → Important 9・Nit 15。新しい問題 3 件はすべて Nit）**と、#1 の確定判定との照合:

| #1 の項目 | 確定判定 | B2 | 一致 |
|---|---|---|---|
| 1 wraparound | Important | #1 Important | ○ |
| 2 get_pathloss の対応付けの検査 | Nit | #11 Nit | ○ |
| 3 UL の並び順 | Important | #2 Important | ○ |
| 4 BLER 表の補間を作り直さない | Important | #4 Important | ○ |
| 5 EESM の MCS 28 で NaN | Nit | #18 Nit | ○ |
| 6 euclid2offset | Important | #3 Important | ○ |
| 7 HexGrid の NaN | Nit | #6 Important | ×（後述） |
| 8 new_bler_table で JSON が壊れる | Important | #7 Important | ○ |
| 9 追記モードで CBS が消える | Important | レビューが見つけていない | － |
| 10 batch_size に tuple | Nit | #5 Nit | ○ |
| 11 TransportBlockNR のサブクラス | Nit | #10 Nit | ○ |

  - レビューが見つけた #1 の項目 10 件のうち、9 件は確定判定と一致した。
  - 項目 7 に当たる #6 は、レビューが「最小距離より近くに UT を置く」（E1 で見つかった、未判定の部分）を主な問題として書いていた。v0.4 は、その部分を理由に Important とした（全件の試験の id 12 と同じ判断）。
  - **E4 で見つかった 4 件のうち、このレビューが挙げたのは HexGrid の配置の偏り（#12、Important）だけ**だった。EESM のアンダーフロー、PF の NaN、下りの電力制御は挙がらなかった。レビューの見つける力のばらつきで、検証の段階では補えない。
  - #1 にも E4 にもない Important が 2 件あった。どちらも確定判定はまだない。
    - #13: CBS が 1 つの BLER 表で、PHYAbstraction の構築が QhullError で止まる。E1 の新しい問題（未判定）と同じもの。試験 A と全件の試験では Nit だった。
    - #14: `center_loc_type='euclid'` の HexGrid で `cell_radius` や `isd` を変えると、グリッド全体が動く。

## 利用者の裁定と対応（2026-12-17）

1. **HexGrid が距離の範囲を静かに破る問題**（全件の試験の id 12、B2 の #6）: **Important**。data/findings.yaml に記録した。
2. **CBS が 1 つの BLER 表で構築が止まる問題**（B2 の #13）: **Important**。理由: 内部のエラー（QhullError）で止まり、原因がエラーから分からない。
   - 「標準的な使い方で例外停止する（Important）」と「例外で止まり、回避が容易（Nit）」の境目を決める規則は、例が集まるまで保留する。
3. **B2 の #14**（HexGrid の cell_radius・isd を変えるとグリッドが動く）: 手順 2（sionna の修正）の候補にする。直すときに再現して確かめる。findings.yaml には未判定として記録した。
4. **v0.4 を slop-verify の既定にした**（plugin の policy/REVIEW.md を v0.4 に差し替えた）。
5. **`claude -p` が終わらない問題**:
   - 外枠 v0.4 で、サブエージェントをバックグラウンドで使うことを禁じた（前景で並行に使うのは許す）。
   - ランナーに見張りを足した。判定と報告書が `--idle-min`（既定 10 分）変わらないのにプロセスが終わらなければ止める（通常の終了として扱い、注意を記録する）。全体が `--max-min`（既定 120 分）を過ぎたときも止める（`invalid` 扱い）。
   - 判定と報告書を書いたあと居座る偽の検証役で試し、止める動き・状態・片付け・報告の文を確かめた（[testWatchdog/](testWatchdog/)）。
6. **報告の組み立ての誤りを直した**（利用者の指摘から）:
   - 誤り: 未証明の指摘と契約不明の指摘を「Nit（直さなくてよい）」の節に入れ、「見送る理由に使える」と書いていた。研究の方針（未証明は誤りの証拠ではないので、消さずに未証明として残す）に反していた。
   - 対応: 報告を 4 つの節に分けた。「証明された Important」「Important（実害未証明・実行環境）」「**未証明・契約不明（人の判断が必要）**」「Nit（見送ってよい）」。
     未証明・契約不明は、Claude が自分で直すか見送るかを決めず、利用者に判断を求めるよう指示する。
   - 判定の形式に `contract_unknown` を加えた（外枠 v0.4）。

## 今後の検討（appendix）

### `claude -p` を使わず、Claude Code 本体の機能で検証役を実現できるか（利用者の指示、2026-12-17）

- **動機**: 試験 B2 で、検証役の `claude -p` が最終の答えを書いたあとも終わらなかった（上の 5）。
- **代用してよい条件**: 同様の機能が、犠牲なしに実現できること。少なくとも次を満たす。
  - 一時的な worktree で実行し、レビュー対象の作業ツリーを変えない。
  - プロジェクトのメモリを読まない（盲検）。
  - 権限モード（auto）と、予算の上限を指定できる。
  - モデルと effort（opus、xhigh）を指定できる。
  - 結果（report.md、verdicts.json、スクリプト）を回収し、点検できる。
  - 検証の途中経過や判断が、メインの文脈に入らない（未検証の指摘がメインに渡らない）。
  - 20〜40 分の実行に耐える。mod の再読み込みやセッションの終了への耐性が、今より悪くならない。
- **利用者の判断（2026-12-18）**: 予算の上限（USD）は条件から外す。確かめるのは **worktree** と **メモリ** の 2 点。
- **型定義とドキュメントで分かったこと**（机上。未実験）:
  - `$.agent.register` でサブエージェントの種類を定義できる（モデル、effort、権限モード、使えるツール、最大ターン数、`omitClaudeMd`、`memory`、`isolation: "worktree"`）。`$.agent.spawn` で、`cwd` を指定して起動できる。
  - `isolation: "worktree"` の worktree は、`worktree.baseRef`（`fresh`: 最新の main、`head`: 今の HEAD）から作られ、追跡されているファイルだけを含む。**未コミットの変更は入らない**（https://code.claude.com/docs/en/worktrees ）。
  - mod の `vcs.isolate`（または `WorktreeCreate` フック）で、mod が用意したフォルダを、その worktree として渡せる。未コミットの変更を含めて写した worktree を、プロジェクトの外（どのリポジトリの外）に置いて使える見込み。片付けは `vcs.release`（`WorktreeRemove`）。
  - worktree の中のサブエージェントには、main の checkout への編集やコマンドを止める検査がかかる（`claude -p` にはない安全策）。
  - worktree の中のサブエージェントは、指示のファイル（CLAUDE.md）をメインの会話から受け継ぐ。`omitClaudeMd` で外せる見込み。
  - **プロジェクトの auto memory がサブエージェントに入るかは、型定義にもドキュメントにも書かれていない。**
  - 経過は、ふつうのサブエージェントとしてタスクの一覧に出る見込み（利用者の「経過をのぞきたい」という要望を満たす）。
- **E7 の結果**（[E7](../E7-subagent-verifier-probe/)）: worktree の条件は `vcs.isolate` で満たせた（未コミットの変更を含む worktree をプロジェクトの外で使えた。main の checkout への書き込みはエンジンが拒否した）。メモリの条件は `omitClaudeMd: true` で満たせた（付けないとメモリも CLAUDE.md も入る）。
- **E7 で確かめたこと**:
  1. `vcs.isolate` で渡した、写した worktree（プロジェクトの外）で、サブエージェントの検証役が動けるか。
  2. その検証役の文脈に、プロジェクトの MEMORY.md や CLAUDE.md が入らないか（`omitClaudeMd` の効き目も含む）。

## 制約

- 試験 A は 1 回だけ。比べる相手の E4 も、同じモデル系列。
- id 11 の β=0.5 の再現は、追試（followup-id11-beta/）で確かめた。
