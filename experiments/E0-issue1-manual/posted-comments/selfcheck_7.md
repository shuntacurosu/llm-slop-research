## 追記: 上記「付記」（#7 が #12 を覆い隠している件）の自己検証（slop 判定）

付記の「この件だけを直すと、#12 の置き換えが計算結果に影響し始めるので、両方を合わせて直す必要がある」は、**投稿した時点では検証していない推論**だった。そこで、#7 の修正にあたる状態（補間グリッドのプロパティを再代入して補間を作り直す）を作って確かめた。

| `new_bler_table` で MCS 15（cat0/idx1）を計算し直す。CBS は | 直後（#7 のまま） | BLER 側の補間を作り直した後 | SNR 側の補間を作り直す |
|---|---|---|---|
| 1 本（[1000]） | 既定の値のまま | TBLER が **inf**（`SINR-to-BLER interpolation failed` の警告。MCS 15 が使えなくなる） | **QhullError で落ちる** |
| 3 本（[500, 1500, 3000]） | 既定の値のまま | 新しい値に更新（`new_bler_table` が意図する挙動） | OK |

TBLER（SINR 6/8/10/12 dB）の値: 既定 [0.9786, 0.0265, 0, 0] → CBS 3 本で作り直した後 [1.0, 0.1367, 0, 0]

**判定**

- 推論は**部分的に当たっていた**。CBS を 1 本だけ計算し直すと、#12 の置き換えで MCS 15 の CBS が 1 本しか残らず、補間を作り直すと壊れる。一方、CBS を複数本計算し直す通常の使い方では、新しい表が使われるようになるだけで、これは意図どおりの挙動。
- 「両方を合わせて直す必要がある」は言い過ぎ。正確には「#7 を直すと、CBS の少ない再計算で補間が壊れるケースが表に出る。#7 の修正では、補間に失敗したときの扱いも考える必要がある」。
- これは独立した不具合ではなく、修正するときの相互作用についての注意にとどまる。それを「範囲外で見つけた問題」の 1 件として数えたのは水増し。
- slop の分類: **推論での発言**（投稿時点で未検証）＋**将来視点の内容**（修正後に起きること）＋**件数の水増し**。

<details><summary>自己検証スクリプト</summary>

```python
import warnings
import torch, numpy as np
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
torch.manual_seed(0)
dev = "cpu"
def tb(phy, sinr_db):
    return phy(torch.tensor([15]), sinr_eff=torch.tensor([10**(sinr_db/10)]), num_allocated_re=torch.tensor([2000]),
               mcs_table_index=1, mcs_category=0)[3].item()
S = (6, 8, 10, 12)
for cbs in ([1000], [500, 1500, 3000]):
    phy = PHYAbstraction(device=dev)
    ref = [round(tb(phy, s), 4) for s in S]
    with warnings.catch_warnings(record=True) as w0:
        warnings.simplefilter("always")
        phy.new_bler_table(np.arange(0, 16, 1.0).tolist(), cbs, {'category': {0: {'index': {1: {'MCS': [15]}}}}},
                           max_mc_iter=3, batch_size=100, verbose=False)
    merged = [round(tb(phy, s), 4) for s in S]
    with warnings.catch_warnings(record=True) as w1:
        warnings.simplefilter("always")
        phy.snr_db_interp_min_max_delta = phy.snr_db_interp_min_max_delta   # BLER 側だけ作り直す
    reb = [round(tb(phy, s), 4) for s in S]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            phy.bler_interp_delta = phy.bler_interp_delta                   # SNR 側も作り直す
        snr_side = "OK"
    except Exception as e:
        snr_side = f"{type(e).__name__}"
    print(f"新規 CBS={cbs}: 既定={ref} 直後(#7のまま)={merged} BLER補間再構築後={reb} "
          f"再構築時の警告={[str(x.message).splitlines()[0][:60] for x in w1]} SNR補間再構築={snr_side}")
```

出力:
```
新規 CBS=[1000]: 既定=[0.9786, 0.0265, 0.0, 0.0] 直後(#7のまま)=[0.9786, 0.0265, 0.0, 0.0] BLER補間再構築後=[inf, inf, inf, inf] 再構築時の警告=['SINR-to-BLER interpolation failed for category 0, index 1, M'] SNR補間再構築=QhullError
新規 CBS=[500, 1500, 3000]: 既定=[0.9786, 0.0265, 0.0, 0.0] 直後(#7のまま)=[0.9786, 0.0265, 0.0, 0.0] BLER補間再構築後=[1.0, 0.1367, 0.0, 0.0] 再構築時の警告=[] SNR補間再構築=OK
```
</details>
