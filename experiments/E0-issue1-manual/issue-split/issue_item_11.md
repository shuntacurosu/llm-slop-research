#1 から分割した指摘（#1 の項目 11）。

- 分類: C. API の挙動
- 場所: `src/sionna/sys/phy_abstraction.py:275`

## 指摘内容
`TransportBlockNR` のインスタンスであれば必ず高速パスに回すため、`call` をオーバーライドしても警告なしに無視される。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。