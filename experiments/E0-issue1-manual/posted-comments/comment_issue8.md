## 検証結果（#1 の項目 5）

**結論: NaN が出ることは再現した。ただし実害は確認できなかった。「PHYAbstraction まで伝わる」から先の影響の主張は過剰で、分類「A. 計算結果が静かに狂うもの（優先度高）」は不適切。**

検証環境: commit e1a72816 / torch 2.14.1+cu130（CPU で実行）/ コード変更なし

### 主張ごとの判定

| 主張 | 判定 | 根拠 |
|---|---|---|
| beta テーブルの空きが 0 で埋まっている（`effective_sinr.py:300`） | ✅ 正しい | テーブル 1 は 29 要素、テーブル 2 は 28 要素。`beta_tensor[1,28] = 0.0` |
| EESM が NaN を返す | ✅ 再現した | `EESM()(sinr, mcs_index=28, mcs_table_index=2)` → `nan`。テーブル 2 の MCS 27 と、テーブル 1 の MCS 28 は正常値 |
| 原因は `-0·log(0)` | △ 大筋は正しい | 正確には `exp(-sinr/0)=0` → `log(0)=-inf` → `-0·(-inf)=NaN` |
| ILLA は全 MCS を評価するので NaN を踏む | ✅ 正しい | ILLA は MCS 0〜28 を `check_mcs_index_validity=False` で評価する。その内部で sinr_eff が NaN になる |
| PHYAbstraction まで伝わる（＝結果が狂う） | ❌ 実害なし | 下記 |

### 実害がない理由

1. **TBLER が +inf に上書きされる。** テーブル 2 の MCS 28 には BLER データがない。そのため、sinr_eff が NaN でも有限値でも、TBLER は「データなし」を表す +inf になる（`phy_abstraction.py:650` 付近）。
2. **ILLA は sinr_eff の値を使わない。** ILLA が使うのは TBLER だけで、+inf の候補は選ばれない作りになっている（`link_adaptation.py` の MCS 選択部のコメントにも明記されている）。
3. **差分実験で影響ゼロを確認した。** beta[2][28] を有限値（132.54）に差し替えた版と、元の版を比較した。条件は 2 UT（テーブル 1 とテーブル 2 の混在）、周波数選択性のある乱数 SINR、未使用の RE が 10%。200 試行で以下のとおり。
   - `tbler_per_mcs` の差分: 0 件
   - ILLA の出力（mcs と lowest_available_mcs）の差分: 0 件
   - ILLA の出力に含まれる NaN: 0 件
4. **通常の経路では MCS 28 に到達しない。** 3GPP TS 38.214 の表 5.1.3.1-2 では、MCS 28 は予約インデックス。PHYAbstraction に MCS 28・テーブル 2 を直接渡すと、既定の範囲チェックで `ValueError: Invalid MCS index for the selected table and configuration` になる。

### 残る問題

EESM を直接呼び、予約 MCS（テーブル 2 の 28）を渡したときに、エラーにならず NaN が返る。入力検査の不足であり、重要度は nit 程度。

### slop の分類（LLM レビューの評価用）

- **過剰な報告**: NaN の発生という事実から、下流での処理を確かめずに「計算結果が狂う」と影響を主張し、優先度を高に分類した。
- **調査漏れ**: 「伝わる」の先にある TBLER の +inf 処理と ILLA の選択ロジックを確認していない。どちらもコード内のコメントに明記されている。

<details><summary>再現スクリプト</summary>

```python
import torch
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation

# (1) EESM 単体
sinr = torch.full([14, 12, 1, 1], 10.0)
print(EESM()(sinr, mcs_index=28, mcs_table_index=2))  # tensor([nan])

# (2) 範囲チェックあり（既定）では到達しない
try:
    PHYAbstraction()(torch.tensor([28]), sinr=sinr, mcs_table_index=2)
except ValueError as e:
    print(e)  # Invalid MCS index ...

# (3) 差分実験: beta[2][28] を有限値に差し替えた版と比較
def make(patch):
    phy = PHYAbstraction()
    if patch:
        e = phy._sinr_effective_fun
        bt = e.beta_tensor.clone(); bt[1, 28] = 132.54
        e._beta_tensor = bt
    return phy
phy_o, phy_p = make(False), make(True)
torch.manual_seed(0)
tbl = torch.tensor([1, 2])
diff_tbler = diff_illa = nan_out = 0
for _ in range(200):
    s = torch.exp(torch.randn(14, 24, 2, 1) * 1.5 + torch.empty(1).uniform_(-3, 5))
    s = torch.where(torch.rand_like(s) < 0.1, torch.zeros_like(s), s)
    mcs_all = torch.arange(29).unsqueeze(-1).expand(29, 2)
    so = s.unsqueeze(0).expand(29, *s.shape)
    ro = phy_o(mcs_all, sinr=so, mcs_table_index=tbl.expand(29, 2), check_mcs_index_validity=False)
    rp = phy_p(mcs_all, sinr=so, mcs_table_index=tbl.expand(29, 2), check_mcs_index_validity=False)
    diff_tbler += not torch.equal(ro[3], rp[3])
    io = InnerLoopLinkAdaptation(phy_o, bler_target=0.1)(sinr=s, mcs_table_index=tbl, return_lowest_available_mcs=True)
    ip = InnerLoopLinkAdaptation(phy_p, bler_target=0.1)(sinr=s, mcs_table_index=tbl, return_lowest_available_mcs=True)
    diff_illa += not all(torch.equal(a, b) for a, b in zip(io, ip))
    nan_out += any(torch.isnan(x.float()).any() for x in io)
print(diff_tbler, diff_illa, nan_out)  # 0 0 0
```
</details>
