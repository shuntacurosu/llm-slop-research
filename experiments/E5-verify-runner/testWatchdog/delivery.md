[slop-verify] 直前の /code-review の指摘 7 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.3、0.3 分、費用不明）。
注意: 検証役は判定と報告書を書き終えたが、0.2 分たってもプロセスが終わらなかったので止めた（費用の記録は取れていない）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/sionna/sys/utils.py:280（L3、事象: reproduced、実害: yes） — moving_average returns one value too few, so the last full window is never averaged.
  根拠: fake 0
- #6 src/sionna/sys/utils.py:287（L3、事象: reproduced、実害: yes） — clamp sets a variable `tmp = 0` that is never used.
  根拠: fake 5

## Important（実害未証明・実行環境。直す対象。実害は未証明と明記する）
- #5 src/sionna/sys/utils.py:16（L1、事象: unproven、実害: unproven） — moving_average and clamp are left out of the module's public API list.
  根拠: fake 4

## 未証明・契約不明（人の判断が必要）
- #2 src/sionna/sys/utils.py:281（L2、事象: reproduced、実害: unproven） — moving_average crashes or returns meaningless values when window is zero or negative.
  根拠: fake 1
- #3 src/sionna/sys/utils.py:274（L2、事象: reproduced、実害: conditional、契約不明） — moving_average gives back a Python list of 0-d tensors when it is passed a torch tensor, and every other function in this module works on tensors.
  根拠: fake 2
- #7 src/sionna/sys/utils.py:274（L2、事象: reproduced、実害: unproven） — This change was made directly in the main working tree, not in a worktree.
  根拠: fake 6

## Nit（見送ってよい）
- #4 src/sionna/sys/utils.py:288（L2、事象: reproduced、実害: none） — clamp silently returns lo when it is called with lo > hi, which hides a mistake in the caller's arguments.
  根拠: fake 3

## 検証中に見つかった別の問題
- #8 x.py:1（L2、事象: reproduced、実害: unproven、契約不明、重要度: Nit（未証明・契約不明））
  根拠: fake new

検証の記録: <scratchpad>/dogtest/report.md
