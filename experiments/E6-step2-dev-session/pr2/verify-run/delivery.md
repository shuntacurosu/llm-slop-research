[slop-verify] 直前の /code-review の指摘 11 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、18.9 分、4.32 USD）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 証明された Important（直す対象）
- #1 src/sionna/sys/phy_abstraction.py:778（L3、事象: reproduced、実害: conditional） — After an append adds a CBS smaller than the ones already stored, that MCS quietly stops working: get_bler returns inf, so ILLA never picks it.
  根拠: CBS 24 を [100,2000] に追記すると、キーが [100,2000,24] になり RectBivariateSpline が失敗する。get_bler が 0.01→inf、ILLA の選択が 27→26 になり、崩れた順序はファイルにも残る。argsort で並べ替える対照では直る。主シナリオは変更で入ったもの。並べ替えていない入力の部分は、再読み込み時については既存（f1_out/f1_old_out）
- #3 src/sionna/sys/phy_abstraction.py:894（L3、事象: reproduced、実害: conditional） — new_bler_table, and now also the bler_table_filenames setter, can fail with scipy's QhullError once all simulations have finished.
  根拠: 実際の sim_ber で、1 つの SNR グリッドを共有する MCS [5,27] を回すと、MCS 27 が全 1 になり、全シミュレーションの後に QhullError で止まる（seed 5 回中 4 回）。セッターも新たに失敗し、bler の補間だけが更新される。旧版は正常に返る。RuntimeError も捕まえる対照では直る。「結果が失われる」は一部だけ正しい（bler_table には残る）
- #5 src/sionna/sys/phy_abstraction.py:784（L3、事象: reproduced、実害: conditional） — For a single-CBS table, snr_table_interp is not constant across CBS, which contradicts the new docstring.
  根拠: CBS が 1 つの表で、snr_table_interp の BLER 0.9 が -3/1 dB、[1,0,0] の例の BLER 0.01 が 9.9/19.8 dB と、行ごとに交互になる（参照値は 1.0 と 9.9）。Qhull が重複点 87 個を除外するのが原因で、「ランダム」ではなく決定的。get_bler と ILLA は影響を受けず、ライブラリ内でこの値を使うところは無い

## 未証明・契約不明（人の判断が必要）
- #6 src/sionna/sys/phy_abstraction.py:1202（L3、事象: reproduced、実害: conditional、契約不明） — Two jobs appending to the same file overwrite each other's results.
  根拠: 2 つのインスタンスの追記を交互に実行すると、ファイルが [3,5] になり MCS 4 が消える（逐次なら [3,4,5]）。旧版でも同じ。並行の書き込みは docstring に書かれていないので、契約次第で Important
- #8 src/sionna/sys/phy_abstraction.py:1366（L3、事象: reproduced、実害: conditional、契約不明） — The table returned by new_bler_table shares its CBS dicts and SNR_db lists with self.bler_table.
  根拠: 戻り値の CBS を clear() すると内部の CBS も {} になり、get_bler は古いまま。全 MCS が 1 つの SNR リストを共有する。旧版でも同じ。戻り値を変更してよいかは契約不明

## Nit（見送ってよい）
- #2 src/sionna/sys/phy_abstraction.py:1369（L3、事象: reproduced、実害: conditional） — new_bler_table now fails at the very end with `ValueError: max() iterable argument is empty` when every MCS of a new (category, table index) is skipped.
  根拠: 表に無い (cat,index) の MCS がすべて飛ばされる（無効な index、RuntimeError、実際の sim での PUSCH table3 の MCS0-8 = 符号化率 1/5 未満）と、最後に max([]) の ValueError になる。旧版は正常に返る。ただし結果はファイルと bler_table に残り、壊れた状態そのものは既存で、条件も狭い（f2*_out）
- #4 src/sionna/sys/phy_abstraction.py:369（L3、事象: reproduced、実害: conditional） — On Windows, a long new_bler_table run now stops with PermissionError [WinError 5] if any other process has the table file open when a CBS result is written.
  根拠: 別プロセスの Python が open(fn,'r') していると、new_bler_table が 3 つ中 2 つ目の CBS で PermissionError になり止まる（旧版は完走）。pwsh の Get-Content -Wait では起きず、エディタやアンチウイルスは未証明。symlink は Linux 上の処理の写しで、通常ファイルに置き換わることを確認。外部のハンドルという特殊な条件で、例外で止まり、やり直しも容易
- #7 src/sionna/sys/phy_abstraction.py:403（L3、事象: reproduced、実害: none） — The 'No BLER table found' warning never appears.
  根拠: {'category':{}} != {} なので、missing.json ではファイルごとの警告しか出ず、[] では警告が 0 件。条件を直した写しでは警告が出る。旧版の :358 も同じ。結果は変わらない
- #9 src/sionna/sys/phy_abstraction.py:368（L2、事象: reproduced、実害: conditional） — If the target file is read-only on Windows, _write_table leaves a stray '<file>.<uuid>.tmp' behind, and the error names the temp file instead of the real problem.
  根拠: 読み取り専用の t.json に書くと .tmp が残り、送出されるエラーは tmp を指す（元のエラーは __context__ に残る）。copymode を外しても os.replace は失敗するので、copymode が原因なのは後片付けの失敗だけ
- #10 test/unit/sys/test_phy_abstraction.py:542（L2、事象: reproduced、実害: none） — monkeypatch.undo() in test_new_bler_table_failed_write_keeps_file also removes the fast_sim_ber fixture's patch, because both use the same monkeypatch instance.
  根拠: テストの写しで、undo() の後に sim_ber が本物に戻り、後続の呼び出しで本物の sim_ber が 1 回走った。:532 では標準ライブラリの json.dump 自体が差し替わる。context() を使う対照では fixture の差し替えが残る。今は後続の呼び出しが無いので実害なし
- #11 src/sionna/sys/phy_abstraction.py:1190（L3、事象: reproduced、実害: conditional） — A non-integer MCS, table index or category in sim_set is silently rounded down, and the result overwrites the entry of that integer key.
  根拠: MCS 14.5 が警告なしに MCS 14 (4, 0.5400) として計算され、内部の MCS 14 を置き換える。旧版では飛ばされる。MCS の index は定義上整数なので、契約外の入力

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261218-004200-1e52/report.md
