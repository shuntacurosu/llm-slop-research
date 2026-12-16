## 検証結果（#1 の項目 8）

**結論: 再現した。実害もある。特に `write_mode='a'` では、既存の正常な結果ファイルが JSON として読めない状態になる。指摘はおおむね正確で、slop は軽微。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし。`max_mc_iter=1, batch_size=10` の小さなシミュレーションで確認した。

### 主張ごとの判定

| 主張 | 判定 | 根拠 |
|---|---|---|
| CB サイズを NumPy の整数で渡すと `json.dump` が TypeError で落ちる | ✅ 再現 | `to_list` は `list(x)` なので、`np.arange` が `np.int64` のまま dict のキーになる → `TypeError: keys must be str, int, float, bool or None, not int64` |
| MCS を NumPy の整数で渡しても同様 | ✅ 再現 | `'MCS': list(np.arange(15, 16))` で同じ TypeError |
| 書き込み中のファイルが途中で切れて残る | ✅ 再現 | `open(filename, "w")` で先に中身を空にしてから `json.dump` が逐次書き込み、キーの位置で例外になる。283 バイトの不正な JSON が残った |
| docstring の例 `np.arange(...)` そのもの | △ 少し不正確 | docstring の例は `filename` を渡していないので、そのままなら正常に終わる。`filename` を足すと落ちる。型ヒントは `Union[List[int], np.ndarray]` で、NumPy 入力は正式に受け付ける扱い |

### 実害

1. **`write_mode='a'` で既存の結果が読めなくなる（最も深刻）。** 正常な結果ファイル（1337 バイト、valid JSON）に NumPy の `cb_sizes` で追記すると、1380 バイトの不正な JSON になった。`load_table` で読めなくなり、手作業で修復しない限り、それまでの結果は使えない。
2. **TypeError は捕捉されない。** `except (ValueError, RuntimeError)` に含まれないので、最初の (MCS, CBS) 点のシミュレーションが終わった直後に関数全体が落ちる。戻り値の `new_table` も得られず、`self.bler_table` へのマージも行われない。
3. 補足: 落ちるのは最初の点を書き込むときなので、新しく計算する分の損失は 1 点分で済む。issue #12（項目 9）の「数時間の結果が失われる」とは性質が違い、ここでの主な損失は既存ファイルの破損。

### 修正案について

issue の案（キーを `int()`、値を `float()` に変換し、一時ファイルに書いてから `os.replace` で置き換える）は妥当。1 も 2 も解消できる。

### slop の分類（LLM レビューの評価用）

- 事象、原因、修正案はいずれも正確。
- 軽微な不正確さ: 「docstring の例そのもの」は、docstring の例が `filename` を指定していない点を見落としている（入力の型としては正しい）。
- 実害の最も重い形（追記モードで既存ファイルが壊れる）は明記されていない。過剰ではなく、むしろ控えめ。

<details><summary>再現スクリプト</summary>

```python
import os, json, sys, numpy as np, torch
from sionna.sys import PHYAbstraction
d = sys.argv[1]
phy = PHYAbstraction()
kw = dict(max_mc_iter=1, batch_size=10, verbose=False)
sim_set = {'category': {0: {'index': {1: {'MCS': [15]}}}}}
snr = np.linspace(-5, 25, 2)

def show(fn):
    if not os.path.exists(fn): return "file not exists"
    t = open(fn, encoding="utf-8").read()
    try:
        json.loads(t); ok = "valid JSON"
    except Exception as e:
        ok = f"INVALID JSON ({type(e).__name__})"
    return f"{len(t)} bytes, {ok}, tail={t[-60:]!r}"

# (0) docstring example as written (np inputs, no filename)
try:
    phy.new_bler_table(snr, np.arange(24, 1100, 1000), sim_set, **kw)
    print("(0) docstring例（filename なし, np.arange）: OK")
except Exception as e:
    print("(0) raised", type(e).__name__, e)

# (1) np.arange cb_sizes + filename (new file)
f1 = os.path.join(d, "t1.json")
try:
    phy.new_bler_table(snr, np.arange(24, 1100, 1000), sim_set, filename=f1, **kw)
    print("(1) np cb_sizes + filename: OK")
except Exception as e:
    print("(1) np cb_sizes + filename raised", type(e).__name__, str(e)[:100])
print("    file:", show(f1))

# (2) control: python int list
f2 = os.path.join(d, "t2.json")
phy.new_bler_table(snr, [24, 1024], sim_set, filename=f2, **kw)
print("(2) python list + filename: OK; file:", show(f2))

# (3) np MCS (python cb_sizes)
f3 = os.path.join(d, "t3.json")
try:
    phy.new_bler_table(snr, [24], {'category': {0: {'index': {1: {'MCS': list(np.arange(15, 16))}}}}}, filename=f3, **kw)
    print("(3) np MCS + filename: OK")
except Exception as e:
    print("(3) np MCS + filename raised", type(e).__name__, str(e)[:100])
print("    file:", show(f3))

# (4) write_mode='a' onto existing valid file (copy of t2), np cb_sizes
f4 = os.path.join(d, "t4.json")
open(f4, "w", encoding="utf-8").write(open(f2, encoding="utf-8").read())
print("(4) before:", show(f4))
try:
    phy.new_bler_table(snr, np.arange(2024, 2100, 1000), {'category': {0: {'index': {1: {'MCS': [16]}}}}}, filename=f4, write_mode="a", **kw)
    print("(4) append np cb_sizes: OK")
except Exception as e:
    print("(4) append np cb_sizes raised", type(e).__name__, str(e)[:100])
print("    after:", show(f4))
```

実行: `python repro.py <作業ディレクトリ>`

出力:
```
(0) docstring例（filename なし, np.arange）: OK
(1) np cb_sizes + filename raised TypeError keys must be str, int, float, bool or None, not int64
    file: 283 bytes, INVALID JSON (JSONDecodeError), tail='   "CBS": {\n                                                '
(2) python list + filename: OK; file: 1337 bytes, valid JSON, tail='               }\n                  }\n            }\n      }\n}'
(3) np MCS + filename raised TypeError keys must be str, int, float, bool or None, not int64
    file: 176 bytes, INVALID JSON (JSONDecodeError), tail='               "MCS": {\n                                    '
(4) before: 1337 bytes, valid JSON, tail='               }\n                  }\n            }\n      }\n}'
(4) append np cb_sizes raised TypeError keys must be str, int, float, bool or None, not int64
    after: 1380 bytes, INVALID JSON (JSONDecodeError), tail='   "CBS": {\n                                                '
```
</details>
