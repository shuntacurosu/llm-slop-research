#1 から分割した指摘（#1 の項目 7）。

- 分類: A. 計算結果が静かに狂うもの（優先度高）
- 場所: `src/sionna/sys/topology.py:788`

## 指摘内容
`r_max2 = max_bs_ut_dist² - cell_ut_max_dist_z²` が負になる入力を検査していない。例: `isd=500, cell_height=25, min/max_bs_ut_dist=10/20, max_ut_height=22.5`。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。