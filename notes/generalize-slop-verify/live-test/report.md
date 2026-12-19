# slop-verify 報告書

- 対象コミット: b9f56aded21953a821ba5c698579142730691133（`git rev-parse HEAD` で確認。738e977 との差分なし）
- Python: D:/Workspace/tmp/sv-fresh/.venv/Scripts/python.exe、PYTHONPATH=worktree/src
- import 元（両スクリプトで出力）: `D:\Workspace\tmp\cc-fresh\plugins\data\slop-verify-shuntacurosu-plugins\worktrees\20261219-163249-13a5\src\tinystats\__init__.py`
- スクリプトと出力: `slop-exp/check_1.py` / `check_1.out`、`slop-exp/check_2.py` / `check_2.out`

---

## 指摘 1: median() は偶数個のとき上側の中央値を返す（src/tinystats/__init__.py:20）

### 主張ごとの判定

| # | 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|------|------|-----------|------|------|
| 1a | 事象 | 偶数個のとき、中央 2 値の平均ではなく上側の値を返す | L3 | 正しい | check_1: `median([1,2,3,4]) = 3`、`median([10.0, 20.0]) = 20.0`。seed=12345 の 2000 件のランダム入力で、偶数長 983/983 件が `statistics.median` と不一致、奇数長 0/1017 件 |
| 1b | 原因 | `mid = len(s)//2` の後、偶奇を分けず `s[mid]` を返す | L2 | 正しい | `src/tinystats/__init__.py:20-21`（`mid = len(s) // 2` / `return s[mid]`）。対照実験で偶数時に `(s[mid-1]+s[mid])/2` を返す版に差し替えると不一致 0/2000、`median([1,2,3,4]) = 2.5` |
| 1c | 例 | `median([1, 2, 3, 4])` は 2.5 のはずが 3 | L3 | 正しい | check_1 出力: `median([1, 2, 3, 4]) = 3; docstring/statistics.median = 2.5` |
| 1d | 契約 | docstring と食い違う | L1 | 正しい | `src/tinystats/__init__.py:14` "For an even number of values, the median is the mean of the two middle values." |
| 1e | 影響 | 結果が静かに誤る | L3 | 正しい | 例外・警告なしで誤った戻り値を返す（check_1 の公開 API 呼び出し）。戻り値そのものが利用者に見える最終出力 |
| 1f | 位置 | line 20 | L1 | 部分的に正しい | 誤った値を返すのは line 21 `return s[mid]`。line 20 の `mid` 計算自体は奇数長では正しい。隣接行なので実質的な指摘位置としては問題なし |
| 1g | 重要度 | important | - | 正しい | 下記 |

### 証明の点検

- 対象コードの実行: `tinystats.__file__` が worktree の src を指すことを出力で確認。
- 対照実験: `tinystats.median` を修正版に差し替え（`tinystats.median is median_fixed` が True で差し替えが効いたことを確認）。不一致は 983 → 0、`[1,2,3,4]` は 3 → 2.5。復元後は再び 3。
- 最終的な使われ方: `median()` の戻り値はそのまま利用者に返る公開 API の出力。途中値ではない。
- 到達性: 公開 API・既定の呼び出し（引数 1 つ、オプションなし）で、型ヒント `list[float]` の範囲内の偶数長リストすべてが対象。症状が出ないのは中央 2 値が等しい場合だけ（`[1,2,2,3]`、`[5.0,5.0]` は一致）。奇数長は正しい。
- 数値: 「中央 2 値の平均」= `(s[n/2-1] + s[n/2]) / 2`。`[1,2,3,4]` → (2+3)/2 = 2.5、実装は `s[2]` = 3。誤差は (s[n/2] - s[n/2-1]) / 2 = 0.5。`statistics.median` でも 2.5。

### 指摘全体

- 事象: 再現
- 実害: あり（既定・標準の使い方で、戻り値が静かに誤る）
- 証明にもとづく重要度: **Important**（L3。既定の使い方で利用者に見える出力が静かに誤る。docstring の契約に明記された動作と異なる）
- 報告された重要度（important）との差: なし
- 補足（事実）: 既存テスト `tests/test_stats.py:8-9` は奇数長のみを確かめており、偶数長のケースがないため、このテストでは検出されない。

---

## 指摘 2: mean() は空のリストで ZeroDivisionError で落ちる（src/tinystats/__init__.py:8）

### 主張ごとの判定

| # | 属性 | 主張 | 証明レベル | 判定 | 根拠 |
|---|------|------|-----------|------|------|
| 2a | 事象 | `mean([])` が ZeroDivisionError を送出する | L2 | 誤り | check_2: `mean([]) raised ValueError: mean() of an empty list (at \tinystats\__init__.py:7)`、`is ZeroDivisionError: False`。`mean(())` も同じ |
| 2b | 原因 | line 8 の `sum(xs) / len(xs)` で 0 除算になる | L1 | 誤り | `src/tinystats/__init__.py:6-7` のガード `if not xs: raise ValueError(...)` が先に評価されるため、空入力では line 8 に到達しない |
| 2c | 位置 | line 8 | L1 | 誤り（到達しない行） | 空入力時に実行される最後の行は line 7 |
| 2d | 重要度 | nit | - | 指摘自体が誤り | 下記 |

### 証明の点検

- 対象コードの実行: `tinystats.__file__` が worktree の src を指すことを出力で確認。
- 対照実験: ガードを取り除いた版（`sum(xs)/len(xs)` のみ）に差し替えると（`tinystats.mean is mean_no_guard` が True）、`mean([])` は `ZeroDivisionError: division by zero`。つまりレビューの主張は、line 6-7 のガードがない場合にのみ成り立つ。実際のコードにはガードがある。
- 契約: docstring（line 5）は "Raise ValueError for an empty list." と明記しており、実装はこれに一致する。ValueError と文言 "mean() of an empty list" は、どの入力がなぜ受け付けられないかを示す、意図された検証。
- 到達性（ZeroDivisionError が出る別の条件の探索）: ZeroDivisionError が起きるのは `len(xs) == 0` のときだけ。型ヒント `list[float]` の範囲内で `len(xs) == 0` となるのは空リストだけで、空リストは line 6 の `not xs` で必ず捕まる。空のタプルも ValueError（check_2）。探した範囲では ZeroDivisionError に到達する入力はない。

### 指摘全体

- 事象: 不再現（L2。実行し、主張とは異なる ValueError が出ることを確認）
- 実害: なし（契約どおりの明確な ValueError）
- 証明にもとづく重要度: **Nit**（指摘の主張自体が誤り。実際の動作は docstring の契約どおり）
- 報告された重要度（nit）との差: 重要度の段階は同じだが、指摘の内容（ZeroDivisionError で落ちる）は誤り。推論: レビューは line 8 の除算だけを見て、line 6-7 のガードを見落とした可能性が高い。

---

## 新しい問題

なし（確かめている途中で、別の問題として報告すべきものは見つからなかった）。

---

## 一覧

| id | 由来 | 位置 | 事象 | 実害 | 証明 | 重要度（証明にもとづく） | 報告された重要度 |
|----|------|------|------|------|------|------------------------|----------------|
| 1 | review | src/tinystats/__init__.py:21（報告は :20） | 再現 | あり | L3 | Important | important |
| 2 | review | src/tinystats/__init__.py:8 | 不再現 | なし | L2 | Nit | nit |

## 試したが失敗した証明

- 指摘 2 について、ZeroDivisionError を公開 API 経由で起こす入力を探したが（空リスト、空タプル、および `len(xs)==0` となる契約内の入力の検討）、見つからなかった。ガードを除いた差し替え版でのみ ZeroDivisionError が出る。
