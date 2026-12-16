#1 から分割した指摘（#1 の項目 4）。

- 分類: A. 計算結果が静かに狂うもの（優先度高）
- 場所: `src/sionna/sys/phy_abstraction.py:339`（マージ処理は 1243 行目付近）

## 指摘内容
`bler_table_filenames` を再代入したときも、`new_bler_table` でマージしたときも、`_interpolate_bler` / `_interpolate_snr` が呼ばれない。テーブルの形が変わると範囲外インデックスのエラーになり、形が同じだと古い値がそのまま使われる。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。