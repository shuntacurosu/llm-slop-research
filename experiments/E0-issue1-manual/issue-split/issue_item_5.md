#1 から分割した指摘（#1 の項目 5）。

- 分類: A. 計算結果が静かに狂うもの（優先度高）
- 場所: `src/sionna/sys/effective_sinr.py:300`

## 指摘内容
beta テーブルの空きが 0 で埋められているため `-0·log(0)` が NaN になる。ILLA は全 MCS を候補として評価するので、この NaN を踏み、PHYAbstraction まで伝わる。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。