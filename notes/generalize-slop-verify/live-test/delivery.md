[slop-verify] 直前の /code-review の指摘 2 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.5、1.5 分、0.33 USD（セッション全体の増分）、サンドボックス: MXC）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/tinystats/__init__.py:21（L3、事象: reproduced、実害: yes） — median() は要素数が偶数のとき、中央の 2 つの値の平均ではなく上側の値を返す。docstring と食い違い、結果が静かに誤る。例: median([1, 2, 3, 4]) は 2.5 のはずが 3 を返す。
  根拠: median([1,2,3,4]) returns 3 (docstring line 14 / statistics.median: 2.5); 983/983 even-length random lists mismatch (seed 12345), patched version 0 mismatches; defect is return s[mid] at line 21 (reported line 20)

## Nit（見送ってよい）
- #2 src/tinystats/__init__.py:8（L2、事象: not_reproduced、実害: none） — mean() は空のリストを渡すと ZeroDivisionError で落ちる。
  根拠: Claim is wrong: mean([]) raises ValueError('mean() of an empty list') at line 7 as documented (line 5); guard at lines 6-7 prevents reaching line 8; ZeroDivisionError only appears when the guard is removed (control)

検証の記録: D:/Workspace/tmp/cc-fresh/plugins/data/slop-verify-shuntacurosu-plugins/runs/20261219-163249-13a5/report.md
