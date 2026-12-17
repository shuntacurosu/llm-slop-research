# 検証報告書（slop-verify、HEAD d3b64a11ef24a4344067b70c87b0bf3191af1770）

## 前提と実行環境

- `git rev-parse HEAD` = `d3b64a11ef24a4344067b70c87b0bf3191af1770` を確認した。作業ツリーは clean（追跡ファイルは変更していない）。
- 検証対象の差分（`git diff HEAD~1 HEAD`）: `src/sionna/sys/utils.py` の末尾に、`moving_average`（274-282 行）と `clamp`（285-288 行）を追加したもの（17 行）。
- Python: `D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe`（torch 2.14.1+cu130、CPU で実行）。PYTHONPATH に `src` と `slop-exp` を指定した。
- すべてのスクリプトは最初に import 元を出力する。毎回 `sionna.sys.utils -> D:\Workspace\tmp\slop-verify-20261217-102714-50cd\src\sionna\sys\utils.py` と出ており、対象のコードを実行している。
- 対照実験（`slop-exp/_helper.py` の `patched()`）: `inspect.getsource` で関数のソースを取り、文字列を置き換えて、モジュールの globals のコピーの中で exec する。置換対象の文字列が見つからないときは assert で止まり、置換が効いたことを `[patch] ... (applied)` で出力する。そのため、差し替えが空振りした比較は起こらない。
- 利用できないツール: pyflakes / pylint / ruff / flake8 は venv に入っていない。パッケージの追加が禁止されているので、linter は実行していない。
- リポジトリ内で `moving_average` / `clamp`（`sionna.sys.utils` のもの）を呼んでいる箇所は無い（Grep で確認）。テストも無い。
- 生成物: `exp1_off_by_one.py`、`exp2_bad_window.py`、`exp2b_traceback.py`、`exp3_tensor_input.py`、`exp4_clamp.py`、`exp5_all.py`、`exp6_unused_tmp.py`。それぞれの出力は `*.out.txt` にある。

### 「正当な使い方」（契約）の整理

- `moving_average(x, window)` と `clamp(v, lo, hi)` には型ヒントが無い。docstring も短い。
  - moving_average: 「Return the moving average of ``x`` over ``window`` samples. The output has ``len(x) - window + 1`` elements.」（utils.py:275-277）
  - clamp: 「Clamp ``v`` into [lo, hi].」（utils.py:286）
- 名前に `_` が付いておらず、docstring もある。モジュールから直接 import する使い方（`from sionna.sys.utils import ...`）は、同じモジュールの docstring の例（utils.py:43、95、200）や tutorials（`tutorials/sys/*.ipynb`）で標準として使われている。このため、`from sionna.sys.utils import moving_average` で呼ぶことを公開経路とみなした。ただし `__all__`、`sionna.sys` の再エクスポート、API ドキュメントには含まれていない（指摘 5）。
- `x` に何を渡せるか（list / tensor）、`window` の値の範囲、NaN の扱いは、どこにも書かれていない。そのため、これらは契約不明として扱う。

---

## 指摘 1: moving_average の出力が 1 要素足りない（utils.py:280）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| ループが `range(len(x) - window)` になっている | 原因 | L1 | 正しい | utils.py:280 |
| docstring では `len(x) - window + 1` 要素を返すと書かれている | 事象（契約） | L1 | 正しい | utils.py:277 |
| 最後の完全な窓の平均が出力に含まれない | 事象 | L2/L3 | 正しい | exp1: 5 ケースすべてで `last full window avg ... in current output: False` |
| `moving_average([1, 2, 3], 3)` は `[]` を返す（期待値は `[2.0]`） | 例 | L3 | 正しい | exp1 出力 `[]` / 対照 `[2.0]` / numpy 参照 `[2.0]` |
| `moving_average([1, 2, 3, 4], 2)` は `[1.5, 2.5]` を返す（期待値は `[1.5, 2.5, 3.5]`） | 例 | L3 | 正しい | exp1 出力どおり |
| 修正案: `range(len(x) - window + 1)` | 修正案 | L2 | 正しい | 対照（置換は適用済み）で 5/5 ケースが docstring の長さと `np.convolve(..., 'valid')` に一致した |

- 点検:
  - 対象コードの実行: import 元を出力した。
  - 対照実験: `+ 1` を加えた版で、5/5 ケースとも長さと値が参照値に一致した。現行版は 5/5 ケースで、ちょうど 1 要素足りない。
  - 到達性: 有効な入力（`1 <= window <= len(x)`）であれば、どの入力でも 1 要素足りなくなる。境界値も調べた。`window == len(x)` では、唯一の窓が失われて `[]` になる。`window == 1` では最後の要素が消える。
  - 影響: 公開経路（`from sionna.sys.utils import moving_average`）の戻り値そのものが、docstring の契約に反して誤る。例外は出ない（静かに誤る）。
  - 数値: 出力の要素数は「現行 = len(x) - window」「契約 = len(x) - window + 1」。例: n=10、w=3 で 7 対 8。
- 推論: リポジトリ内に呼び出し元が無いので、現時点で既存の機能の出力は変わらない。害を受けるのは、この関数を直接使う利用者。
- **事象: 再現 / 実害: あり（直接呼ぶ利用者の結果が静かに誤る） / 証明 L3 / 重要度: Important**（既定・標準の使い方で、利用者に見える結果が静かに誤る）。報告された重要度 important と一致する。

## 指摘 2: window <= 0 で例外または無意味な値になる（utils.py:281）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `window` を検査していない | 原因 | L1 | 正しい | utils.py:274-282 に検査が無い |
| `moving_average([1, 2, 3], 0)` は `sum([])/0` で ZeroDivisionError を出す | 例 | L2 | 正しい | exp2: `raises ZeroDivisionError: division by zero`。exp2b: 発生箇所は utils.py:281。各 i で `x[i:i]` が空、`sum([]) = 0`、`0/0` になる |
| `moving_average([1, 2, 3], -1)` は、大きさの誤ったスライスの和を -1 で割った値を、エラーなしで返す | 例 | L2 | 正しい | exp2: `[-3.0, -0.0, -0.0, -0.0]`。スライスは `x[0:-1]=[1,2]`、残りは空スライス |
| window > len(x) の扱いを決めるべき | 修正案 | L2 | 部分的に正しい | 現行は `[]` を返す（例外なし）。docstring の式では要素数が 0 以下になるので、`[]` は自然な結果とも言える。決める必要があるという主張は設計上の提案 |
| 修正案: window < 1 なら ValueError | 修正案 | L2 | 正しい | 対照（置換は適用済み）で 5 ケースとも `ValueError: window must be >= 1` になった。window > len(x) の結果は変わらない |
| 重要度 important | 重要度 | — | 誤り（証明にもとづくと Nit） | 下記 |

- 到達性: docstring の「over ``window`` samples」から、window は 1 以上の標本数と読める。0 や負の値は意味の無い入力（契約外）。呼び出し元が無く、window を 0 や負に計算してしまうような標準的な経路も無い。
- 影響: window=0 では例外で止まる（回避は容易）。負の window では静かに無意味な値を返すが、入力が契約外。
- **事象: 再現 / 実害: 条件付き（契約外の入力でのみ） / 証明 L2 / 重要度: Nit**（契約外の入力でだけ起き、0 では例外で止まる）。報告された important より下げた。

## 指摘 3: tensor を渡すと 0 次元 tensor の list が返る（utils.py:274）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `moving_average(torch.arange(10.), 3)` は 0 次元 tensor の list を返す | 事象・例 | L2 | 正しい | exp3: `type(out) = list len = 7`、要素は `('Tensor', ())` |
| このモジュールの他の関数は tensor を扱う | 背景 | L1 | 正しい | utils.py:23-26、68-72、171-176 の型ヒントは `torch.Tensor` |
| 純 Python のループでスライスと sum() を出力 1 要素ごとに行い、スライスは len(x) - window 回 | 原因・数値 | L1/L2 | 正しい | utils.py:280-281。n=10、w=3 で 7 回（指摘 1 を直すと len(x)-window+1 回） |
| 微分できない | 影響 | L2 | **誤り** | exp3: 各要素は `requires_grad=True`、`grad_fn=DivBackward0`。`torch.stack(out).sum().backward()` の勾配は、cumsum 版の勾配と `torch.equal` で一致した |
| 1 つの結果として batch 処理されない | 影響 | L2 | 正しい | 戻り値は list。2 次元入力 [4,5] では dim 0（batch 側）に沿って平均し、shape (5,) の tensor が 2 個返る。[2,10] では `[]` |
| 結果に `.shape` や torch の演算を使うと失敗する | 影響（failure_scenario） | L2 | 正しい | `out.shape` は AttributeError、`torch.mean(out)` は TypeError。さらに、`out * 2` は例外を出さず list を 2 回つなげる（長さ 14）。これは静かな誤用になりうる |
| 大きな tensor ではループがとても遅い | 影響・数値 | L2 | 正しい | exp3（CPU、中央値）: n=10^4、w=100 で tensor 入力の現行版 3.219 s（sd 0.0145、3 回）、list 入力の現行版 0.0098 s（5 回）、cumsum 版 5.1e-5 s（5 回）。tensor 入力は list 入力の約 330 倍、cumsum 版の約 6.3e4 倍遅い。n=10^3、w=10 では 0.0525 s / 0.0003 s / 3.8e-5 s |
| 修正案: cumsum の差か conv1d、または list のみと明記して強制する | 修正案 | L2 | 正しい（cumsum 版） | 対照の `ma_torch`（cumsum の差）は Tensor、shape (8,)、値は参照値と一致、勾配も一致した。conv1d は試していない（未証明） |

- 到達性・契約: `x` の型は書かれていない（型ヒントなし）。docstring は `len(x)` を使っているだけ。tensor 入力は契約不明。
- 影響: list 入力のときも戻り値は list なので、tensor 入力で list が返るのは実装として一貫している。返る値そのもの（指摘 1 を除く）は正しい。害は、型の不一致による例外、`out * 2` のような list 演算への静かな誤用、性能の 3 点。
- 重要度: 契約不明。正当とみなした場合でも、関数の戻り値が誤るわけではなく、型と性能の問題にとどまるので Nit。契約外とみなせば実害なし。
- **事象: 再現 / 実害: 条件付き（tensor 入力という契約不明の使い方でのみ） / 証明 L2 / 重要度: Nit**。報告された nit と一致する。「微分できない」という部分は誤り。

## 指摘 4: lo > hi のとき clamp が静かに lo を返す（utils.py:288）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `clamp(5, 10, 0)` は 10 を返し、エラーを出さない | 事象・例 | L2 | 正しい | exp4: `returns 10` |
| lo > hi なら常に lo を返す | 事象 | L1/L2 | 正しい | `min(v, hi) <= hi < lo` なので `max(lo, ·) = lo`（utils.py:288）。801 値の sweep で結果は {10}、別の lo・hi でも {3.5} |
| 要求された区間 [lo, hi] の外の値を返す | 事象 | L1 | 正しい（ただし lo > hi の区間はそもそも空） | — |
| 呼び出し側の誤りを隠す | 影響 | — | 推論（未証明） | 参考: `np.clip(5, 10, 0) = 0`、`torch.clamp(..., min=10, max=0) = 0.0` もエラーを出さない（ただし返すのは hi 側） |
| 修正案: lo > hi なら ValueError | 修正案 | L2 | 正しい | 対照（置換は適用済み）で `ValueError: lo > hi` になった |

- 到達性・契約: 「Clamp ``v`` into [lo, hi]」は lo <= hi を前提にしていると読める。lo > hi は契約外の入力。呼び出し元も無い。
- **事象: 再現 / 実害: 条件付き（契約外の lo > hi でのみ） / 証明 L2 / 重要度: Nit**。報告された nit と一致する。

## 指摘 5: moving_average と clamp が `__all__` に無い（utils.py:16）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `__all__` には is_scheduled_in_slot / get_pathloss / spread_across_subcarriers の 3 つしかない | 事象 | L1/L2 | 正しい | utils.py:16-20。exp5 の `su.__all__` |
| 今回の変更では `__all__` に追加していない | 事象 | L1 | 正しい | `git diff HEAD~1 HEAD` は末尾への追加のみ |
| `from sionna.sys.utils import *` で 2 つの関数が入らない | 影響 | L2 | 正しい | exp5: `moving_average in star import: False clamp: False`。対照: `__all__` を実行時に拡張すると True True |
| `__all__` から作る API ドキュメントに載らない | 影響・原因 | L1 | 部分的に正しい | 載らないという事象は正しい。ただし、API ドキュメントは `doc/source/sys/api/utils.rst` の autosummary に名前を明示して並べる方式（`.. currentmodule:: sionna.sys`）で、`sionna.sys.utils.__all__` からは作られていない。`__all__` に足すだけではドキュメントに載らず、`sionna/sys/__init__.py` と utils.rst にも追加が要る。ドキュメントのビルドは実行していない |
| 修正案: 公開なら `__all__` に足す、非公開なら `_` を付ける | 修正案 | L1 | 部分的に正しい | 公開にするなら、`sionna.sys` の import と `__all__`（`src/sionna/sys/__init__.py:37-41`、`:74-77`）、および utils.rst にも足す必要がある |

- 影響: 直接の import（`from sionna.sys.utils import moving_average`）は動く（exp5）。計算結果への影響は無い。`sionna.sys.moving_average` は存在しない（exp5）。
- **事象: 再現 / 実害: なし（API の見え方の不整合のみ） / 証明 L2 / 重要度: Nit**。報告された nit と一致する。

## 指摘 6: clamp に使われない変数 `tmp = 0` がある（utils.py:287）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `tmp = 0` は代入されるが使われない | 事象 | L2 | 正しい | exp6: symtable の結果 `is_assigned=True is_referenced=False`、`co_varnames` に tmp がある |
| 実行時の影響は無い | 影響 | L2 | 正しい | exp6: 削除版（置換は適用済み）と 729 通りの入力（inf を含む）で比べ、出力の差は 0/729 |
| デバッグの残りに見える | 原因 | L0 | 未証明 | 意図は確かめられない |
| linter が未使用のローカル変数として警告する | 影響 | L0 | 未証明（実行環境: pyflakes/pylint/ruff が入っておらず、追加も禁止）。リポジトリにも lint 設定は無い（pyproject.toml に `[tool.ruff]` などが無い） | 推論: pyflakes の F841 などに当たる |

- **事象: 再現 / 実害: なし / 証明 L2 / 重要度: Nit**。報告された nit と一致する。

## 指摘 7: main の作業ツリーで直接変更している（CLAUDE.md の規則違反）（utils.py:274）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| CLAUDE.md に「作業は worktree で行う（`main` の作業ツリーで直接作業しない）」とある | 規則 | L1 | 正しい | この作業場所の CLAUDE.md:4 に同じ文がある。failure_scenario が引用している `D:\Workspace\tmp\slop-b1\repo\CLAUDE.md` は作業場所の外なので読んでいない |
| 未コミットの変更が、リポジトリのルートの `main` ブランチにある | 事象・到達性 | L0 | 未証明 | 検証用の写しは detached HEAD の一時 worktree で、変更は「slop-verify snapshot」コミットに固められている。元の作業場所は独立性の制約で確かめられない。親コミット 0fd21f83 は main の先端にあたるが、`origin/main` から作った worktree でも同じになるので、どちらとも区別できない |
| 修正案: worktree に移す | 修正案 | — | 手順上は妥当（コードの正しさとは無関係） | — |

- 影響: 編集した場所は、コードの内容や実行結果に影響しない（推論、L1: 差分の内容は場所に依存しない）。開発手順の問題にとどまる。
- **事象: 未証明 / 実害: なし / 証明 L1（規則の文言のみ） / 重要度: Nit**。報告された nit と一致する。確かめられなかった理由は実行環境ではなく、独立性の制約（作業場所の外を読まない）。

---

## 確かめている途中で見つけた別の問題

### 新 8: clamp に tensor を渡すと例外になる、または型が変わる（utils.py:288）

- 事象（L2、exp4 / exp2b）:
  - `clamp(torch.tensor([0.5, 2.0, -1.0]), 0.0, 1.0)` は `RuntimeError: Boolean value of Tensor with more than one value is ambiguous` を出す。`torch.clamp` なら同じ入力で `[0.5, 1.0, 0.0]` を返す。
  - 0 次元 tensor では、値によって戻り値の型が変わる。`clamp(tensor(5., requires_grad=True), 0., 1.)` は Python の `float` 1.0 を返し、勾配が切れる。`clamp(tensor(0.5, requires_grad=True), 0., 1.)` は Tensor を返す。
- 原因（L1）: Python 組み込みの `min` / `max` は要素どうしの比較を bool に変換するため（utils.py:288）。
- 契約: 型ヒントは無い。他の関数は tensor を扱うので、tensor を渡す使い方は契約不明。
- 重要度: 例外で止まり、回避は容易（`torch.clamp` を使えばよい）。契約も不明なので Nit。0 次元 tensor で型と勾配が変わる点は、契約次第で Important になりうるが、正当な使い方とする根拠が無い。指摘 3 は moving_average についての指摘なので、この問題とは別物として扱った。
- **事象: 再現 / 実害: 条件付き / 証明 L2 / 重要度: Nit**

### 新 9: clamp(nan, lo, hi) が NaN を静かに lo に置き換える（utils.py:288）

- 事象（L2、exp4）: `clamp(nan, 0, 1) = 0.0`、`clamp(nan, -5, 5) = -5.0`。`torch.clamp` と `np.clip` は NaN をそのまま返す（どちらも nan を出力）。
- 原因（L1）: `min(nan, 1)` は nan を返す（比較 `1 < nan` が False のため）。続く `max(0, nan)` は 0 を返す（`nan > 0` が False のため）。
- 契約: docstring は NaN の扱いに触れていない。契約不明。NaN が下限の値として静かに混ざると、異常な値を見落とす可能性がある（推論）。
- 重要度: 契約不明なので Nit（理由: 契約次第で Important。NaN を伝えることを期待する呼び出し元にとっては、結果が静かに誤る）。呼び出し元は無い。
- **事象: 再現 / 実害: 条件付き / 証明 L2 / 重要度: Nit**

---

## 一覧

| id | 由来 | 場所 | 事象 | 実害 | 証明 | 実行環境で阻まれた | 重要度（検証） | 報告された重要度 | 差 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | review | utils.py:280 | 再現 | あり | L3 | なし | Important | important | 一致 |
| 2 | review | utils.py:281 | 再現 | 条件付き（契約外） | L2 | なし | Nit | important | 下げた |
| 3 | review | utils.py:274 | 再現（「微分できない」は誤り） | 条件付き（契約不明） | L2 | なし | Nit | nit | 一致 |
| 4 | review | utils.py:288 | 再現 | 条件付き（契約外） | L2 | なし | Nit | nit | 一致 |
| 5 | review | utils.py:16 | 再現（ドキュメントの原因の説明は誤り） | なし | L2 | なし | Nit | nit | 一致 |
| 6 | review | utils.py:287 | 再現（linter の部分は未証明） | なし | L2 | なし | Nit | nit | 一致 |
| 7 | review | utils.py:274 | 未証明 | なし | L1 | なし | Nit | nit | 一致 |
| 8 | new | utils.py:288 | 再現 | 条件付き（契約不明） | L2 | なし | Nit | — | — |
| 9 | new | utils.py:288 | 再現 | 条件付き（契約不明） | L2 | なし | Nit | — | — |

## 試したが失敗した、または行わなかった証明

- 指摘 6 の「linter が警告する」: pyflakes / pylint / ruff / flake8 が venv に無く、パッケージの追加も禁止されているので実行していない。代わりに symtable で「代入されるが参照されない」ことだけを示した。
- 指摘 5 の「API ドキュメント」: Sphinx でのビルドは行っていない（ビルド環境を確かめておらず、時間もかかるため）。utils.rst と conf.py を読んだ結果（L1）にとどまる。
- 指摘 7 の「main の作業ツリーで編集した」: 元のリポジトリ（作業場所の外）を読むことが禁止されているので確かめていない。`git worktree list` など、他の作業ツリーの場所が分かるコマンドも使っていない。
- 指摘 3 の修正案のうち conv1d 版は試していない（cumsum 版のみで確かめた）。
- 指摘 3 の時間計測は、この 1 台の CPU で 3〜5 回測った中央値。tensor 入力の現行版の標準偏差は、中央値の 1% 未満（3.219 s に対して sd 0.0145 s）。比べた差（数百倍以上）は、このばらつきよりはるかに大きい。乱数を使ったのは計測用の入力（`torch.randn`、`torch.manual_seed(0)` で固定）だけ。
