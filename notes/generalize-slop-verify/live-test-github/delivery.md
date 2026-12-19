[slop-verify] 直前の /code-review の指摘 2 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.5、2.3 分、0.45 USD（セッション全体の増分）、サンドボックス: MXC）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/tinystats/__init__.py:21（L3、事象: reproduced、実害: yes） — median() は要素数が偶数のとき、中央の 2 つの値の平均ではなく上側の値を返す。docstring と食い違い、結果が静かに誤る。例: median([1, 2, 3, 4]) は 2.5 のはずが 3 を返す。
  根拠: 公開APIのmedian([1,2,3,4])は3を返し(docstring :14とstatistics.medianでは2.5)、警告は0件。偶数長で中央2値が異なる948/948件で上側の値s[n//2]を返した(seed=12345、2000試行)。偶数分岐を足した写しでは食い違い0件。報告の:20はmidの計算で、誤った値を返すのは:21

## Nit（見送ってよい）
- #2 src/tinystats/__init__.py:8（L2、事象: not_reproduced、実害: none） — mean() は空のリストを渡すと ZeroDivisionError で落ちる。
  根拠: 主張は誤り。mean([])は:6-7のガードにより、docstringどおりのValueError('mean() of an empty list')を投げる。ZeroDivisionErrorになるのはガードを取り除いた写しだけ。list[float]の範囲でline 8に長さ0で到達する入力は、探した範囲では見つからなかった

検証の記録: D:/Workspace/tmp/cc-fresh2/plugins/data/slop-verify-shuntacurosu-plugins/runs/20261219-164534-0a3c/report.md
