[slop-verify] 直前の /code-review の指摘 7 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、6.1 分、1.41 USD）。
直す対象は「証明された Important」だけです。Nit は、下の根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/sionna/sys/utils.py:280（L3、事象: reproduced、実害: yes） — moving_average returns one value too few, so the last full window is never averaged.
  根拠: 公開経路の from sionna.sys.utils import moving_average で、([1,2,3],3) が [] を、([1,2,3,4],2) が [1.5,2.5] を返す。有効な入力 5/5 ケースで、docstring の len(x)-window+1 より 1 要素少ない。+1 にした対照版は numpy の参照値と 5/5 一致（exp1）

## Nit（直さなくてよい）
- #2 src/sionna/sys/utils.py:281（L2、事象: reproduced、実害: conditional） — moving_average crashes or returns meaningless values when window is zero or negative.
  根拠: window=0 は utils.py:281 で ZeroDivisionError、window=-1 は [-3.0,-0.0,-0.0,-0.0] を返す（exp2）。ただし docstring では window は標本数なので 0 以下は契約外。0 は例外で止まり回避も容易なので Nit
- #3 src/sionna/sys/utils.py:274（L2、事象: reproduced、実害: conditional） — moving_average gives back a Python list of 0-d tensors when it is passed a torch tensor, and every other function in this module works on tensors.
  根拠: tensor を渡すと 0 次元 tensor の list が返り、.shape は AttributeError、torch.mean は TypeError、out*2 は list を連結する。n=1e4,w=100 で 3.22s（cumsum 版は 5e-5s）。「微分できない」は誤りで、勾配は cumsum 版と一致した。tensor 入力は契約不明（exp3）
- #4 src/sionna/sys/utils.py:288（L2、事象: reproduced、実害: conditional） — clamp silently returns lo when it is called with lo > hi, which hides a mistake in the caller's arguments.
  根拠: clamp(5,10,0) は 10 を返し、lo>hi なら v によらず常に lo（801 値の sweep で確認）。ValueError を加えた対照版は例外を出す。lo>hi は契約外（exp4）
- #5 src/sionna/sys/utils.py:16（L2、事象: reproduced、実害: none） — moving_average and clamp are left out of the module's public API list.
  根拠: star import では 2 関数が入らず、__all__ を拡張した対照では入る（exp5）。直接の import は動く。API ドキュメントは utils.rst に名前を明示する autosummary なので、__all__ から作られるという説明は誤り（L1）
- #6 src/sionna/sys/utils.py:287（L2、事象: reproduced、実害: none） — clamp sets a variable `tmp = 0` that is never used.
  根拠: symtable で tmp は代入されるが参照されない。削除版と 729 通りの入力で出力は同じ（exp6）。linter が警告するという点は、linter が入っていないので未証明
- #7 src/sionna/sys/utils.py:274（L1、事象: unproven、実害: none） — This change was made directly in the main working tree, not in a worktree.
  根拠: CLAUDE.md:4 の worktree 規則は確認した。main の作業ツリーで編集したかは、元のリポジトリが作業場所の外にあるため確かめられない（親コミットからはどちらとも区別できない）。コードの結果には影響しない

## 検証中に見つかった別の問題
- #8 src/sionna/sys/utils.py:288（L2、事象: reproduced、実害: conditional）
  根拠: clamp に複数要素の tensor を渡すと RuntimeError（Boolean value of Tensor... ambiguous）。0 次元 tensor では値によって float が返り、勾配が切れる。tensor 入力は契約不明で、torch.clamp で回避できる（exp4, exp2b）
- #9 src/sionna/sys/utils.py:288（L2、事象: reproduced、実害: conditional）
  根拠: clamp(nan,0,1)=0.0、clamp(nan,-5,5)=-5.0 で、NaN が静かに lo になる。torch.clamp と np.clip は nan を返す。NaN の扱いは契約不明なので、契約次第で Important（exp4）

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261217-102714-50cd/report.md
