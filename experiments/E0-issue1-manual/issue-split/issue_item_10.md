#1 から分割した指摘（#1 の項目 10）。

- 分類: B. データ消失・クラッシュ
- 場所: `src/sionna/sys/scheduling.py:120` / `src/sionna/sys/link_adaptation.py:438`

## 指摘内容
`PFSchedulerSUMIMO` と `OuterLoopLinkAdaptation` の両方で起きる。ドキュメント上は "batch size or shape" として受け付けることになっている。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。