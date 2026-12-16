#1 から分割した指摘（#1 の項目 8）。

- 分類: B. データ消失・クラッシュ
- 場所: `src/sionna/sys/phy_abstraction.py:1209`

## 指摘内容
CB サイズや MCS を NumPy の整数で渡すと（docstring の例 `np.arange(...)` そのもの）、`json.dump` が TypeError で落ちる。このとき書き込み中のファイルは途中で切れた状態で残る。

## 修正案
キーを `int()`、値を `float()` に変換する。書き込みは一時ファイルに出してから `os.replace` で置き換える。

## 検証状況
未検証。`/code-review xhigh` のレビューエージェントの報告そのままで、人の手で再現・実害を確認していない。