## 検証結果（#1 の項目 4）

**結論: 再現した。issue に書かれた 2 つの症状（形が変わると範囲外インデックスのエラー、形が同じだと古い値のまま）も、`new_bler_table` のマージ後に補間テンソルが更新されない件も、すべて確認した。形が同じ場合は計算結果が静かに狂うので、分類 A は妥当。**

検証環境: commit e1a72816 / torch 2.14.1+cu130（CPU で実行）/ コード変更なし

### 結果

**(A) テーブルが大きくなる差し替え**（`PDSCH_table1` だけで初期化 → `bler_table_filenames` に既定の 6 ファイルを代入）
- `bler_table` は category {1: [1,2,3,4], 0: [1,2]} に更新されるが、`bler_table_interp` の形は `(2, 1, 29, 85, 351)` のまま。
- `mcs_table_index=2`: `` ValueError: `indices` are out of bounds for `shape` `` ← **issue のとおり**
- `mcs_category=0`（PUSCH）: 例外にならず `tbler = inf` が返る。補間テンソルの中では「データなし」扱いなので、ILLA はこの MCS を選ばず、常に NACK になる。**静かに起きる**。

**(B) 形が同じ差し替え**（既定のテーブルの SNR を全部 +10 dB ずらしたコピーに差し替え）
- `bler_table_interp` は差し替えの前後で `torch.equal` → True（作り直されていない）。
- MCS 15、SINR 10 dB の TBLER: 差し替え後も **0.0000**（古い値）。同じテーブルで新しく作った `PHYAbstraction` では **1.0000**。← **issue のとおり、古い値が静かに使われる**

**(C) `new_bler_table` によるマージ**
- 既定の `PHYAbstraction` で cat1/idx1/MCS15 を計算し直すと、`bler_table` の CBS は 5 本から 3 本に変わるが、`bler_table_interp` は前後で同一（作り直されていない）。新しく計算した結果は、PHYAbstraction の計算にも ILLA/OLLA にも使われない。

### 原因

- `bler_table_filenames` の setter（`phy_abstraction.py:340` 付近）は `_bler_table` を読み直すだけで、`_interpolate_bler` も `_interpolate_snr` も呼ばない。
- `new_bler_table` の末尾のマージ（`phy_abstraction.py:1243` 付近）も同様。
- 補間をやり直すのは `snr_db_interp_min_max_delta`、`cbs_interp_min_max_delta`、`bler_interp_delta` の各 setter だけ。`__init__` はこれらの setter を経由するので、初期化時には正しく作られる。

### 現実性と実害

- `bler_table_filenames` は docstring で「Get/set」と書かれた公開プロパティ。`new_bler_table` も docstring に「merged with the internal `self.bler_table`」とあり、計算後にそのまま使うのが自然な流れ。
- (B) と (C) は、利用者が「新しいテーブルで計算している」と思っていても、実際には古い表で計算されていて、例外も警告も出ない。
- 回避策は、`PHYAbstraction` を作り直すか、補間グリッドのプロパティを再代入して作り直させること（例: `phy.snr_db_interp_min_max_delta = phy.snr_db_interp_min_max_delta`）。

### 付記

issue #12 の付記（`new_bler_table` でメモリ上の `bler_table` が MCS 単位で置き換わる件）は、この件のせいで補間テンソルが古いまま残るため、現状では計算結果に表れない。この件だけを直すと、#12 の置き換えが計算結果に影響し始めるので、両方を合わせて直す必要がある。

### slop の分類（LLM レビューの評価用)

- 事象、原因、2 つの症状（形が変わる／同じ）はいずれも正確で、再現した。
- 書かれていない点: 形が変わっても、例外にならず inf（静かに NACK）になる場合がある（category 方向）。過剰ではなく、むしろ控えめ。

<details><summary>再現スクリプト</summary>

```python
import warnings, os, json, sys, copy
warnings.simplefilter("ignore")
import torch
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
dev = "cpu"
d = sys.argv[1]
base = os.path.join(os.path.dirname(sionna.sys.__file__), "bler_tables")
pdsch1 = os.path.join(base, "PDSCH_table1.json")
alls = [os.path.join(base, f) for f in sorted(os.listdir(base))]

def tbler(phy, mcs, table, cat, sinr_db=10.0):
    mcs = torch.tensor([mcs]); re_ = torch.tensor([2000])
    s = torch.tensor([10 ** (sinr_db / 10)])
    return phy(mcs, sinr_eff=s, num_allocated_re=re_, mcs_table_index=table, mcs_category=cat)[3].item()

# --- (A) shape grows: start with PDSCH table1 only, then switch to all tables ---
phy = PHYAbstraction(load_bler_tables_from=pdsch1, device=dev)
print("(A) init PDSCH_table1 only: interp shape", tuple(phy.bler_table_interp.shape))
phy.bler_table_filenames = alls
print("(A) after setting all files: bler_table categories/tables =",
      {c: sorted(v['index'].keys()) for c, v in phy.bler_table['category'].items()},
      " interp shape", tuple(phy.bler_table_interp.shape))
for args in [(15, 1, 1), (15, 2, 1), (15, 1, 0)]:
    try:
        print(f"    tbler(mcs={args[0]}, table={args[1]}, cat={args[2]}) =", tbler(phy, *args))
    except Exception as e:
        print(f"    tbler(mcs={args[0]}, table={args[1]}, cat={args[2]}) raised {type(e).__name__}: {str(e)[:90]}")

# --- (B) same shape, different values: modified copy of all default tables ---
mod = []
for f in alls:
    t = json.load(open(f, encoding="utf-8"))
    for c in t["category"].values():
        for ti in c["index"].values():
            for m in ti["MCS"].values():
                m["SNR_db"] = [x + 10.0 for x in m["SNR_db"]]   # 10 dB 悪い表
    p = os.path.join(d, "mod_" + os.path.basename(f)); json.dump(t, open(p, "w", encoding="utf-8")); mod.append(p)
phy = PHYAbstraction(device=dev)
before = phy.bler_table_interp.clone(); tb0 = tbler(phy, 15, 1, 1)
phy.bler_table_filenames = mod
print("(B) swap to tables shifted by +10 dB: interp tensor unchanged =", torch.equal(before, phy.bler_table_interp),
      f"; tbler(mcs15, 10 dB) before={tb0:.4f} after={tbler(phy, 15, 1, 1):.4f}")
fresh = PHYAbstraction(load_bler_tables_from=mod, device=dev)
print(f"    fresh PHYAbstraction(mod tables): tbler(mcs15, 10 dB)={tbler(fresh, 15, 1, 1):.4f}")

# --- (C) new_bler_table merge ---
phy = PHYAbstraction(device=dev)
before = phy.bler_table_interp.clone()
n_cbs_before = len(phy.bler_table['category'][1]['index'][1]['MCS'][15]['CBS'])
phy.new_bler_table([-5.0, 0.0, 5.0, 10.0], [1000, 3000, 6000], {'category': {1: {'index': {1: {'MCS': [15]}}}}}, max_mc_iter=1, batch_size=10, verbose=False)
print("(C) after new_bler_table(MCS15): bler_table CBS", n_cbs_before, "->", len(phy.bler_table['category'][1]['index'][1]['MCS'][15]['CBS']),
      "; interp tensor unchanged =", torch.equal(before, phy.bler_table_interp))
```

実行: `python repro.py <作業ディレクトリ>`

出力:
```
(A) init PDSCH_table1 only: interp shape (2, 1, 29, 85, 351)
(A) after setting all files: bler_table categories/tables = {1: [1, 2, 3, 4], 0: [1, 2]}  interp shape (2, 1, 29, 85, 351)
    tbler(mcs=15, table=1, cat=1) = 0.0
    tbler(mcs=15, table=2, cat=1) raised ValueError: `indices` are out of bounds for `shape`
    tbler(mcs=15, table=1, cat=0) = inf
(B) swap to tables shifted by +10 dB: interp tensor unchanged = True ; tbler(mcs15, 10 dB) before=0.0000 after=0.0000
    fresh PHYAbstraction(mod tables): tbler(mcs15, 10 dB)=1.0000
(C) after new_bler_table(MCS15): bler_table CBS 5 -> 3 ; interp tensor unchanged = True
```
</details>
