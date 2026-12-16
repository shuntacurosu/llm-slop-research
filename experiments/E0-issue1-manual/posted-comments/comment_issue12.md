## 検証結果（#1 の項目 9）

**結論: 再現した。実害もある。既存の MCS に別の CBS を追記すると、その MCS の既存の CBS 結果がファイルから消える。ただしこれは `SNR_db` を MCS ごとに 1 本で持つデータ構造からくる意図的な「MCS 単位の置き換え」で、修正は単純ではない（下記）。**

検証環境: commit e1a72816 / torch 2.14.1+cu130 / コード変更なし。`max_mc_iter=1, batch_size=10` の小さなシミュレーションで確認した。

### 結果（ファイルに残る CBS、category 0 / index 1）

| 操作 | ファイル内の CBS |
|---|---|
| (1) 初回: MCS 15, 16 × CBS 24（`write_mode='w'`） | `{15: [24], 16: [24]}` |
| (2) 追記: MCS 15 × CBS 1024、SNR は同じ（`write_mode='a'`） | `{15: [1024], 16: [24]}` ← **MCS 15 の CBS 24 が消えた** |
| (3) 追記: MCS 17 × CBS 2024（新しい MCS） | `{15: [1024], 16: [24], 17: [2024]}` ← 新しい MCS なら問題なし |

### 原因

- MCS の最初の CBS が成功した時点で、`new_table[...]["MCS"][mcs] = {"CBS": {}, "SNR_db": snr_dbs}` が実行され、ファイルから読み込んだ既存のエントリを丸ごと置き換える（`phy_abstraction.py:1196` 付近。issue の行番号どおり）。
- 内部テーブルへのマージも `deep_update(new_table, stop_at_keys=("CBS", "SNR_db"))` なので、MCS 単位で置き換わる。

### 意図的な設計である可能性と、修正の難しさ

- BLER の値は `SNR_db` の並びに揃えた配列で、`SNR_db` は CBS ごとではなく **MCS ごとに 1 本**しかない。前回と今回で `snr_dbs` が違うと、既存の CBS を残したままでは BLER と SNR の対応が崩れる。`stop_at_keys` で CBS と SNR_db をまとめて置き換えているのは、この整合を守るためと読める。
- そのため「既存の CBS を残す」だけの修正は誤りになる。`SNR_db` が一致するときだけ CBS をマージし、一致しないときはエラーまたは警告を出す（あるいは補間する）、といった分岐が要る。
- ただし docstring は `write_mode='a'` を「produced results are appended to filename」と書いているだけで、MCS 単位で置き換わることには触れていない。利用者が CBS を少しずつ追加していく使い方は自然なので、**ドキュメントと挙動の食い違いとして実害がある**。

### 付記（issue の範囲外で、検証中に気づいたもの）

同じ仕組みで、**メモリ上の `bler_table` も MCS 単位で置き換わる**。`filename` なし（ファイルを書かない）で既定のテーブルに含まれる MCS を計算し直すと、既定テーブルの cat0/idx1/MCS15 が CBS 5 本・SNR 15 点から CBS 1 本・SNR 2 点に置き換わった。`write_mode` とは関係なく起きる（ファイルは変わらないので、読み込み直せば元に戻る）。

### slop の分類（LLM レビューの評価用）

- 事象、場所、影響（既存結果の消失）はいずれも正確で、再現した。
- 調査が浅い点: 置き換えが `SNR_db` との整合を守るための設計である点に触れていない。修正案はないが、素朴に直すと別のバグ（BLER と SNR のずれ）を生む。
- 「数時間かかる結果が失われうる」は、追記で CBS を増やす使い方では現実に起こりうるので、過剰ではない。

<details><summary>再現スクリプト</summary>

```python
import os, json, sys, numpy as np
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
d = sys.argv[1]
kw = dict(max_mc_iter=1, batch_size=10, verbose=False)
snr = [-5.0, 25.0]
def cbs_in_file(fn):
    t = json.load(open(fn, encoding="utf-8"))
    return {m: sorted(v["CBS"].keys()) for m, v in t["category"]["0"]["index"]["1"]["MCS"].items()}

f = os.path.join(d, "append.json")
if os.path.exists(f): os.remove(f)
phy = PHYAbstraction()
phy.new_bler_table(snr, [24], {'category': {0: {'index': {1: {'MCS': [15, 16]}}}}}, filename=f, **kw)
print("(1) 初回 MCS15,16 x CBS24            :", cbs_in_file(f))
phy.new_bler_table(snr, [1024], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, filename=f, write_mode="a", **kw)
print("(2) 追記 MCS15 x CBS1024（同じ SNR） :", cbs_in_file(f))
phy.new_bler_table(snr, [2024], {'category': {0: {'index': {1: {'MCS': [17]}}}}}, filename=f, write_mode="a", **kw)
print("(3) 追記 MCS17 x CBS2024（新規 MCS）  :", cbs_in_file(f))
```

実行: `python repro.py <作業ディレクトリ>`

出力（補間に関する RuntimeWarning は、点数の少ない検証用テーブルが原因なので省略）:
```
(1) 初回 MCS15,16 x CBS24            : {'15': ['24'], '16': ['24']}
(2) 追記 MCS15 x CBS1024（同じ SNR） : {'15': ['1024'], '16': ['24']}
(3) 追記 MCS17 x CBS2024（新規 MCS）  : {'15': ['1024'], '16': ['24'], '17': ['2024']}
```
</details>
