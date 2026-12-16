## 検証結果（#1 の項目 11）

**結論: 再現した。`call` を上書きしても一度も呼ばれず、警告も出ない。指摘は正確。分類も「C. API の挙動」で妥当。ただし「高速パス」という呼び方は、この分岐の目的を少し取り違えている。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 結果

| transport_block_fun | 上書きした `call` の呼び出し回数 | num_decoded_bits | 警告 |
|---|---|---|---|
| 既定の `TransportBlockNR` | ― | [9992, 9992] | なし |
| `TransportBlockNR` を継承し、`call` を上書き（CB 数を 1 に制限） | **0 回** | **[9992, 9992]**（既定と同じ＝上書きが無視された） | **なし** |
| 抽象基底 `TransportBlock` を継承し、同じ `call` を実装 | 1 回 | [5032, 5032]（上書きが効いた） | なし |

### 原因

- `phy_abstraction.py:275` で `isinstance(transport_block_fun, TransportBlockNR)` が真になると、`transport_block_fun.transport_block_size` を直接使う。
- `TransportBlockNR.transport_block_size` は `calculate_tb_size` を直接呼ぶだけで、`call` を経由しない（`phy/nr/utils.py:989`）。
- そのため、サブクラスで `call` を上書きしても経路に乗らない。一方、`transport_block_size` を上書きした場合は効く。

### 「高速パス」という表現について

コード内のコメント（`phy_abstraction.py:273-274`）と docstring（`phy_abstraction.py:70-73`）を見ると、この分岐の目的は速度ではなく次の 2 点にある。

- `TransportBlockNR` から CRC を除いた情報ビット数（`tb_size`）を得て、スループットを正確に数える
- コンパイルされた経路から isinstance の判定を外す

独自フックは `(cb_size, num_cb)` しか返さないので、`cb_size * num_cb`（CRC を含む）にフォールバックする。上の表で 9992 と 5032 の差が出ているのは、CB 数の制限に加えてこの数え方の違いによる。素朴に「サブクラスなら `call` を使う」と直すと `tb_size` の精度が落ちるので、修正の方針は次のどちらかになる。

- 上書きの有無を判定する（`type(fun).call is not TransportBlockNR.call` なら警告、または `call` 経由に切り替える）
- 拡張点は `transport_block_size` だと明記する

### 実害

- 黙って上書きが無視されるので、独自のセグメンテーションを試したつもりでも結果は既定のままになる（静かに起きる）。
- ただし発生するのは「`TransportBlockNR` を継承し、`call` を上書きする」使い方に限られる。抽象基底を継承した独自実装は正しく動く。重要度は低〜中。

### slop の分類（LLM レビューの評価用）

- 事象、場所、原因はいずれも正確で、再現した。
- 軽微な不正確さ: 分岐を「高速パス」と呼んでいるが、実際の目的は `tb_size` を正確に数えることとコンパイル対応。修正の方向に影響する点（`tb_size` の精度）に触れていない。

<details><summary>再現スクリプト</summary>

```python
import torch, warnings
from sionna.sys import PHYAbstraction
from sionna.phy.nr.utils import TransportBlockNR
from sionna.phy.utils import TransportBlock

calls = {"nr_sub": 0, "plain": 0}

class MyTBNR(TransportBlockNR):           # TransportBlockNR を継承し call を上書き
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["nr_sub"] += 1
        cb, n = super().call(modulation_order, target_coderate, num_coded_bits, **kw)
        return cb, n * 0 + 1               # 例: 常に CB 1 個に制限する独自仕様

class MyTBPlain(TransportBlock):          # 抽象基底を直接継承（NR の実装を委譲）
    def __init__(self, **kw):
        super().__init__(**kw); self._nr = TransportBlockNR(**kw)
    def call(self, modulation_order, target_coderate, num_coded_bits, **kw):
        calls["plain"] += 1
        cb, n = self._nr(modulation_order, target_coderate, num_coded_bits, **kw)
        return cb, n * 0 + 1

mcs = torch.tensor([20, 20])
re_ = torch.tensor([3000, 3000])
sinr_eff = torch.tensor([1e4, 1e4])     # 高 SINR → ACK
torch.manual_seed(0)
for name, tb in [("default TransportBlockNR", None), ("MyTBNR (NR継承, call上書き)", MyTBNR()), ("MyTBPlain (抽象基底継承)", MyTBPlain())]:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        phy = PHYAbstraction(transport_block_fun=tb) if tb is not None else PHYAbstraction()
        out = phy(mcs, sinr_eff=sinr_eff, num_allocated_re=re_, mcs_table_index=1)
    print(f"{name:30s} num_decoded_bits={out[0].tolist()} harq={out[1].tolist()} warnings={len(w)}")
print("override call counts:", calls)
```

出力:
```
default TransportBlockNR       num_decoded_bits=[9992, 9992] harq=[1, 1] warnings=0
MyTBNR (NR継承, call上書き)         num_decoded_bits=[9992, 9992] harq=[1, 1] warnings=0
MyTBPlain (抽象基底継承)             num_decoded_bits=[5032, 5032] harq=[1, 1] warnings=0
override call counts: {'nr_sub': 0, 'plain': 1}
```
</details>
