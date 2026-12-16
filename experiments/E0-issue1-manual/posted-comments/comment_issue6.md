## 検証結果（#1 の項目 3）

**結論: 再現した。issue の例どおり `[PL0, PL2, PL1, PL3]` の順で返り、`open_loop_uplink_power_control` に渡すと UT1 と UT2 の送信電力が入れ替わった。ただし起きるのは UL で対応付けが「非連続」（BS ごとに UT 番号が飛び飛び）の場合だけで、tutorial のような連続した対応付けでは起きない。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし

### 結果（PL(rx i, tx j) = 10·(i+1) + (j+1) になるチャネルで確認）

| 対応付け | get_pathloss の出力 | UT 順の期待値 | |
|---|---|---|---|
| UL 連続 `[[1,1,0,0],[0,0,1,1]]`（tutorial、テストと同じ形） | [11, 12, 23, 24] | [11, 12, 23, 24] | OK |
| **UL 非連続 `[[1,0,1,0],[0,1,0,1]]`（issue の例）** | **[11, 13, 22, 24]** | **[11, 22, 13, 24]** | **UT1 と UT2 が入れ替わる** |
| DL 非連続 `[[1,0],[0,1],[1,0],[0,1]]` | [11, 22, 31, 42] | [11, 22, 31, 42] | OK（DL は RX＝UT なので問題なし） |

`open_loop_uplink_power_control` に渡した場合（UL 非連続、alpha=1、P0=-90 dBm）:
- get_pathloss 経由: `[16.43, 17.16, 19.44, 19.82]` dBm
- 正しい PL: `[16.43, 19.44, 17.16, 19.82]` dBm（UT1 と UT2 が入れ替わっている）

### 原因

- `utils.py:146` 以降で、リンクを受信側優先（RX-major）の平坦化インデックス順に集めている。
- UL では RX が BS なので、出力は「BS 順 → その BS の UT 順」になる。docstring は出力を `[..., num_ut, ...]`「Pathloss between each user and the associated base station」としており、UT のインデックスで並んでいると読める。
- コード内のコメントには「receiver-major order as Boolean indexing」と書かれており、この並び自体は意図したもの。テスト（`test_get_pathloss_rectangular_association`）も期待値を `pathloss_all[..., mask, :]`（同じ並び）で作っている。ただし UL のテストケースは連続した対応付けだけなので、UT 順とずれる場合は検証されていない。

### 現実性と実害

- `StreamManagement` は `[[1,0,1,0],[0,1,0,1]]` のような非連続の対応付けも受け付ける（各 BS の UT 数さえ揃っていればよい）。たとえば全リンクの PL から最良の BS を選ぶといった、幾何に基づく対応付けを自前で作れば、普通に非連続になる。
- その場合、UL の電力制御が他の UT のパスロスで計算され、例外も警告も出ない（静かに起きる）。
- tutorial（End-to-End_Example、Power_Control）は連続した対応付けを使い、そのうえ結果を `reshape` で BS ごとにまとめ直している。この形では 2 つの並び方が一致するので、影響しない。

### slop の分類（LLM レビューの評価用）

- 事象、例、影響はいずれも正確で、issue の例がそのまま再現した。
- 触れていない点: 並び順がコードの意図した仕様（RX-major）であること、発生が非連続の UL 対応付けに限られること。重要度の判断（important）は、静かに起きる誤りなので妥当な範囲。

<details><summary>再現スクリプト</summary>

```python
import torch
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import get_pathloss, open_loop_uplink_power_control
from sionna.phy.utils import watt_to_dbm

def h(nrx, ntx):
    # PL(rx i, tx j) = 10*(i+1) + (j+1)
    pw = torch.tensor([[1.0 / (10*(i+1) + (j+1)) for j in range(ntx)] for i in range(nrx)])
    return (pw.sqrt().reshape(1, nrx, 1, ntx, 1, 1, 1) * torch.ones(1, nrx, 1, ntx, 1, 1, 4)).to(torch.complex64)

def serving(a):
    a = torch.tensor(a, dtype=torch.int32)
    _, ps = get_pathloss(h(*a.shape), rx_tx_association=a)
    return ps[0, :, 0]

def expected(a, direction):
    a = torch.tensor(a)
    if direction == "UL":   # rx=BS, tx=UT: UT j の serving PL = PL(argmax_i a[i,j], j)
        return [10*(int(a[:, j].argmax())+1) + (j+1) for j in range(a.shape[1])]
    else:                   # rx=UT, tx=BS
        return [10*(i+1) + int(a[i].argmax())+1 for i in range(a.shape[0])]

for name, a, d in [
    ("UL 連続 [[1,1,0,0],[0,0,1,1]] (tutorial型)", [[1,1,0,0],[0,0,1,1]], "UL"),
    ("UL 非連続 [[1,0,1,0],[0,1,0,1]] (issue例)", [[1,0,1,0],[0,1,0,1]], "UL"),
    ("DL 非連続 [[1,0],[0,1],[1,0],[0,1]]", [[1,0],[0,1],[1,0],[0,1]], "DL"),
]:
    got = [round(v) for v in serving(a).tolist()]
    print(f"{name:45s} got={got} UT順の期待値={expected(a, d)} {'OK' if got == expected(a, d) else 'MISMATCH'}")

# 実害: open_loop_uplink_power_control に渡すと UT ごとの送信電力が入れ替わる
a = [[1,0,1,0],[0,1,0,1]]
pl_got = serving(a) * 1e9          # 見やすいよう dB 差を拡大 (PL 100..140 dB 相当)
pl_true = torch.tensor(expected(a, "UL"), dtype=torch.float32) * 1e9
n_sc = torch.full([4], 48)
p_got = watt_to_dbm(open_loop_uplink_power_control(pl_got, n_sc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0))
p_true = watt_to_dbm(open_loop_uplink_power_control(pl_true, n_sc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0))
print("UL 非連続: UT ごとの送信電力 [dBm] get_pathloss 経由 =", [round(x, 2) for x in p_got.tolist()])
print("UL 非連続: UT ごとの送信電力 [dBm] 正しい PL       =", [round(x, 2) for x in p_true.tolist()])
```

出力:
```
UL 連続 [[1,1,0,0],[0,0,1,1]] (tutorial型)       got=[11, 12, 23, 24] UT順の期待値=[11, 12, 23, 24] OK
UL 非連続 [[1,0,1,0],[0,1,0,1]] (issue例)         got=[11, 13, 22, 24] UT順の期待値=[11, 22, 13, 24] MISMATCH
DL 非連続 [[1,0],[0,1],[1,0],[0,1]]              got=[11, 22, 31, 42] UT順の期待値=[11, 22, 31, 42] OK
UL 非連続: UT ごとの送信電力 [dBm] get_pathloss 経由 = [16.43, 17.16, 19.44, 19.82]
UL 非連続: UT ごとの送信電力 [dBm] 正しい PL       = [16.43, 19.44, 17.16, 19.82]
```
</details>
