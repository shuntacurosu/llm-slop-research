## 検証結果（#1 の項目 2）

**結論: 指摘した欠陥（検査が docstring の約束より弱い）は実在する。ただし、示された 2 つの例はどちらも根拠が不正確で、分類「A. 計算結果が静かに狂うもの（優先度高）」も過大。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 前提: `get_pathloss` は方向（DL/UL）を知らない

`rx_tx_association` は `[num_rx, num_tx]` で、UT は DL では行（RX）、UL では列（TX）になる。関数は方向を受け取らないので、同じ行列が DL としては不正でも UL としては正しい、ということが起こる。

### 主張ごとの判定

| 主張 | 判定 | 根拠 |
|---|---|---|
| `num_ut = max(shape)` で UT 数を決め、全体の和しか見ていない | ✅ 正しい | `utils.py:134`、`utils.py:136` |
| UT 数 < BS 数のとき、正しい対応付けがエラーになる（例: DL `[[1,0,0],[0,0,1]]`） | △ 再現したが、通常の経路では起きない | 下記 A |
| `[[1,1],[0,0]]` のような不正な行列が通る | △ 例は不適切。ただし不正な行列が通ること自体は事実 | 下記 B |

### A. 正しい対応付けが拒否される件

- 再現した。DL の `[[1,0,0],[0,0,1]]`（2 UT × 3 BS）も、UL の `[[1,0],[0,0],[0,1]]`（3 BS × 2 UT）も `ValueError` になる。
- **ただし sionna の標準的なパイプラインでは、この状態に到達しない。** `StreamManagement` は「各 TX（DL）／各 RX（UL）に紐づく相手の数が等しい」ことを要求する（`stream_management.py:220`、`stream_management.py:229`）。上の 2 つの行列を渡すと、`StreamManagement` 側で既に `ValueError` になる。つまり、同じ対応付け行列を `StreamManagement` と共有している限り、num_ut ≥ num_bs が常に成り立つ。tutorial（End-to-End_Example、Power_Control）もこの形。
- 起きるのは、`get_pathloss` を単体のユーティリティとして、BS ごとに UT 数が偏った（UT が 0 の BS がある）対応付けで使う場合に限られる。
- 起きた場合も、大きな音を立てて `ValueError` で止まる。**「静かに狂う」には当たらない。**

### B. 不正な行列が通る件

- **issue の例 `[[1,1],[0,0]]` は UL としては正しい**（BS0 が UT0 と UT1 を担当する）。issue は DL を暗黙の前提にして「不正」と判定しており、例として不適切。
- ただし、**DL としても UL としても不正な行列が検査を通ることは確認した。**
  - `[[1,1,0],[1,0,0],[0,0,0]]`（行和 [2,1,0]、列和 [2,1,0]）が通り、serving PL として `[PL(0,0), PL(0,1), PL(1,0)]` が黙って返る。これは誤った値。
- 実害が出るのは利用者が不正な行列を渡した場合だけ。`StreamManagement` と同じ行列を使う通常の経路では、こうした行列はまず `StreamManagement` で弾かれる。
- 位置づけとしては、docstring（`utils.py:79-80`「exactly one serving link per user」）が約束している入力検査の穴。重要度は低〜中程度。

### 修正案について

issue の「UT がどちらの軸かを明示する」は妥当。行列が正方形のときは、方向を知らない限り原理的に区別できないので、API に方向（あるいは UT の軸）を渡す変更が必要になる。

### slop の分類（LLM レビューの評価用）

- **過剰な報告**: A は通常経路では到達せず、到達しても ValueError で止まる。それなのに「計算結果が静かに狂う（優先度高）」に分類している。
- **調査漏れ**: `StreamManagement` 側の制約（BS ごとの UT 数が等しい）を確認していない。
- **推論による誤り**: B の例は DL を暗黙の前提にした判定で、UL としては正しい行列。ただし「不正な行列が通る」という結論自体は、別の行列で成立する。

<details><summary>再現スクリプト</summary>

```python
import torch, numpy as np
from sionna.sys import get_pathloss
from sionna.phy.mimo import StreamManagement

def h(nrx, ntx):
    # PL(rx i, tx j) = 10*(i+1) + (j+1) になるチャネル
    pw = torch.tensor([[1.0 / (10*(i+1) + (j+1)) for j in range(ntx)] for i in range(nrx)])
    return (pw.sqrt().reshape(1, nrx, 1, ntx, 1, 1, 1) * torch.ones(1, nrx, 1, ntx, 1, 1, 4)).to(torch.complex64)

def run(a):
    a = torch.tensor(a, dtype=torch.int32)
    try:
        _, ps = get_pathloss(h(*a.shape), rx_tx_association=a)
        return "PASS " + str([round(v) for v in ps[0, :, 0].tolist()])
    except ValueError as e:
        return "ValueError"

print(run([[1,0,0],[0,0,1]]))           # DL 2UT x 3BS (正)          -> ValueError
print(run([[1,0],[0,0],[0,1]]))         # UL 3BS x 2UT (正)          -> ValueError
print(run([[1,1],[0,0]]))               # issue 例（UL としては正）   -> PASS [11, 12]
print(run([[1,1,0],[1,0,0],[0,0,0]]))   # DL/UL どちらでも不正        -> PASS [11, 12, 21]
print(run([[1,0],[1,0],[0,1],[0,1]]))   # 正常 DL (tutorial 型)       -> PASS [11, 21, 32, 42]
print(run([[1,1,0,0],[0,0,1,1]]))       # 正常 UL (tutorial 型)       -> PASS [11, 12, 23, 24]

for a in ([[1,0,0],[0,0,1]], [[1,0],[0,0],[0,1]]):
    try:
        StreamManagement(np.array(a), 1)
    except ValueError as e:
        print(e)  # Each transmitter/receiver needs to be associated with the same number of ...
```

出力:
```
ValueError
ValueError
PASS [11, 12]
PASS [11, 12, 21]
PASS [11, 21, 32, 42]
PASS [11, 12, 23, 24]
Each transmitter needs to be associated with the same number of receivers.
Each receiver needs to be associated with the same number of transmitters.
```
</details>
