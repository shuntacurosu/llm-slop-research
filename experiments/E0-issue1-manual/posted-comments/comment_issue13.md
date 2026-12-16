## 検証結果（#1 の項目 10）

**結論: 再現した（どちらのクラスもクラッシュする）。ただし例外で止まるだけで、計算結果が狂ったりデータが失われたりはしない。`list()` で包めば回避できる。指摘は正確で、slop は軽微。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 結果

| batch_size | `PFSchedulerSUMIMO` | `OuterLoopLinkAdaptation` |
|---|---|---|
| `2`（int） | OK | OK |
| `[2, 3]`（list） | OK | OK |
| `(2, 3)`（tuple） | **最初の call で TypeError**（`can only concatenate tuple (not "list") to tuple`） | **init で TypeError**（`full(): argument 'size' ... must be tuple of ints`） |
| `torch.Size([2, 3])` | **最初の call で TypeError** | **init で TypeError** |
| `(2,)` | **最初の call で TypeError** | **init で TypeError** |

### 原因（issue の記述どおり）

- `scheduling.py:119-121`: list 以外で長さが 0 でないもの（tuple や torch.Size）は変換されずにそのまま残る。init の中のバッファ生成は `list(batch_size)` で通るので、init は成功してしまう。その後、call の中の `self._batch_size + [self._num_ut]`（`scheduling.py:189`）で落ちる。
- `link_adaptation.py:438-439`: list 以外を一律に `[batch_size]` で包むので、`[(2, 3)]` になり、init の中のテンソル生成で落ちる。

### ドキュメントとの関係

- docstring は「Batch size or shape」と書いている（`scheduling.py:52`、`link_adaptation.py:352`）。
- 一方、型ヒントは `Union[List[int], int]` と `Union[int, list]` で、tuple や torch.Size は型ヒントの上では対象外。
- issue の「ドキュメント上受け付けることになっている」は、docstring についてはそのとおりだが、型ヒントとは食い違う。ただ、`x.shape[:-1]` をそのまま渡すのは自然な使い方なので、直す価値はある。

### 実害

- 例外で止まるだけ。計算結果が静かに狂うことも、データが失われることもない。`list(batch_size)` で回避できる。
- `PFSchedulerSUMIMO` は init が成功し、最初の call で落ちる。そのためエラーの位置が原因から離れる。この点は少し不親切。

### 付記（issue の範囲外で、検証中に気づいたもの）

`PFSchedulerSUMIMO(batch_size=np.int64(2))` は init で `TypeError: object of type 'numpy.int64' has no len()` になる（`isinstance(np.int64, int)` が False なので `len()` に進む）。`OuterLoopLinkAdaptation` では同じ入力が通る。

### slop の分類（LLM レビューの評価用）

- 事象、場所、原因はいずれも正確。
- 軽微な不正確さ: 「ドキュメント上受け付ける」は docstring の文言だけを根拠にしており、型ヒントとの食い違いに触れていない。
- 分類「B. データ消失・クラッシュ」の「クラッシュ」には当てはまる。ただし重要度は important より低い（回避が簡単で、副作用がない）。

<details><summary>再現スクリプト</summary>

```python
import torch, numpy as np, traceback
from sionna.sys import PFSchedulerSUMIMO, OuterLoopLinkAdaptation, PHYAbstraction

num_ut, nf, ns = 4, 6, 2
def sched(bs, call_shape):
    try:
        s = PFSchedulerSUMIMO(num_ut, nf, ns, batch_size=bs)
    except Exception as e:
        return f"init {type(e).__name__}: {str(e)[:70]}"
    try:
        out = s(torch.rand(*call_shape, num_ut), torch.rand(*call_shape, ns, nf, num_ut))
        return f"OK out={tuple(out.shape)}"
    except Exception as e:
        return f"call {type(e).__name__}: {str(e)[:70]}"

phy = PHYAbstraction()
def olla(bs, call_shape):
    try:
        o = OuterLoopLinkAdaptation(phy, num_ut, batch_size=bs)
    except Exception as e:
        return f"init {type(e).__name__}: {str(e)[:70]}"
    try:
        m = o(num_allocated_re=torch.full((*call_shape, num_ut), 100), harq_feedback=torch.ones((*call_shape, num_ut), dtype=torch.int32))
        return f"OK out={tuple(m.shape)}"
    except Exception as e:
        return f"call {type(e).__name__}: {str(e)[:70]}"

cases = [("int 2", 2, (2,)), ("list [2,3]", [2,3], (2,3)), ("tuple (2,3)", (2,3), (2,3)),
         ("torch.Size([2,3])", torch.Size([2,3]), (2,3)), ("tuple (2,)", (2,), (2,)), ("np.int64(2)", np.int64(2), (2,))]
for name, bs, cs in cases:
    print(f"PFSchedulerSUMIMO batch_size={name:18s}: {sched(bs, cs)}")
for name, bs, cs in cases:
    print(f"OuterLoopLinkAdaptation batch_size={name:18s}: {olla(bs, cs)}")
```

出力:
```
PFSchedulerSUMIMO batch_size=int 2             : OK out=(2, 2, 6, 4, 1)
PFSchedulerSUMIMO batch_size=list [2,3]        : OK out=(2, 3, 2, 6, 4, 1)
PFSchedulerSUMIMO batch_size=tuple (2,3)       : call TypeError: can only concatenate tuple (not "list") to tuple
PFSchedulerSUMIMO batch_size=torch.Size([2,3]) : call TypeError: can only concatenate tuple (not list) to torch.Size
PFSchedulerSUMIMO batch_size=tuple (2,)        : call TypeError: can only concatenate tuple (not "list") to tuple
PFSchedulerSUMIMO batch_size=np.int64(2)       : init TypeError: object of type 'numpy.int64' has no len()
OuterLoopLinkAdaptation batch_size=int 2             : OK out=(2, 4)
OuterLoopLinkAdaptation batch_size=list [2,3]        : OK out=(2, 3, 4)
OuterLoopLinkAdaptation batch_size=tuple (2,3)       : init TypeError: full(): argument 'size' (position 1) must be tuple of ints, but found 
OuterLoopLinkAdaptation batch_size=torch.Size([2,3]) : init TypeError: full(): argument 'size' (position 1) must be tuple of ints, but found 
OuterLoopLinkAdaptation batch_size=tuple (2,)        : init TypeError: full(): argument 'size' (position 1) must be tuple of ints, but found 
OuterLoopLinkAdaptation batch_size=np.int64(2)       : OK out=(2, 4)
```
</details>
