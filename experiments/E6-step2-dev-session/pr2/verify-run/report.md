# slop-verify 報告書（09f8323d、`src/sionna/sys/phy_abstraction.py` ほか）

- HEAD 確認: `git rev-parse HEAD` = `09f8323df87b796658b0add836997968597462fd`（一致）
- 実行環境: Windows 11、Python 3.12.13、torch 2.14.1+cu130、scipy 1.18.1、numpy 2.5.5。device はすべて `cpu`
- import 元: 各スクリプトの先頭で `phy_abstraction.__file__` を出力し、PYTHONPATH の先頭と一致することを assert した（`common.py: banner()`）
  - 新版 = `D:\Workspace\tmp\slop-verify-20261218-004200-1e52\src\...`
  - 旧版（対照）= `slop-exp/old/src/...`（`git archive HEAD~1 src` を展開したもの。`phy_abstraction.py` が `git show HEAD~1:` と一致することを確認済み。`old_phy_abstraction_HEAD~1.py` に写しを置いた）
- 追跡ファイルは変更していない（`git status --short` は `?? slop-exp/` のみ）。関係する既存テスト 5 件は新版で通る（`pytest test/unit/sys/test_phy_abstraction.py -k "new_bler_table or single_cbs" --device=cpu` → 5 passed）
- `sim_ber` の差し替えは `common.make_fake_sim_ber`（リポジトリのテスト用 fixture と同じ曲線: 1 から SNR 点ごとに 1/10）。実際のモンテカルロを使った実験は名前に「real」と書いた。乱数は `config.seed` と `torch.manual_seed` で固定した

---

## 指摘 1: 小さい CBS を追記すると CBS キーの順序が崩れ、その MCS が inf になる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 追記マージで、新しい CBS キーが既存キーの後ろに入る | 原因 | L2 | 正しい | `phy_abstraction.py:1325-1329`。`f1_out.txt`: `[100, 2000]` に 24 を追記すると `[100, 2000, 24]` |
| `_get_bler_curves` が並べ替えずに `RectBivariateSpline` に渡し、`x must be strictly increasing` になる | 原因 | L2 | 正しい | `:778`、`misc.py:1061`。RuntimeWarning `x must be strictly increasing` を観測 |
| `_interpolate_bler` が例外を警告に変え、その MCS は inf のまま | 事象 | L3 | 正しい | `:831-839`。`get_bler(27,1,0,500,10**0.5)` が 0.01 → inf |
| ILLA がその MCS を選ばなくなる | 影響 | L3 | 正しい | `InnerLoopLinkAdaptation`（30 dB）の選択が 27 → 26 |
| 崩れた順序がファイルにも保存される | 影響 | L3 | 正しい | ファイルの CBS 順序は `[100, 2000, 24]`。新しい `PHYAbstraction(load_bler_tables_from=file)` でも get_bler = inf |
| 例の数値（0.01 → inf） | 数値 | L2 | 正しい | 5 dB は 3 番目の SNR 点で、偽の曲線の値は 1e-2 |
| 並べ替えていない `cb_sizes` / `snr_dbs` の入力でも同じく失敗する | 事象 | L2 | 正しい（一部は既存） | `cb_sizes=[2000,100]` → `x must be strictly increasing`、SNR を逆順にすると `y must be ...`。どちらも get_bler = inf。旧版でも、ファイルを読み直すと同じく inf になる（`f1_old_out.txt`）。昇順が必要かどうかは docstring に書かれていない（契約不明） |
| 修正案（`np.argsort` で並べ替える） | 修正案 | L2 | 有効 | 対照: `_get_bler_curves` の戻り値を argsort で並べ替える差し替え（848 回呼ばれ、効いたことを確認）で、get_bler = 0.01、ILLA = 27、再読み込みも正常 |

- 到達性: `write_mode` の docstring（`:1116-1123`）に、同じ MCS に CBS 曲線を足していく使い方が書かれている。追記する CBS が既存の最大値より大きくない場合はすべて起きる（間の値でも起きる）。
- 旧版との比較: 旧版の追記は MCS の項目を丸ごと置き換えていた（`f1_old_out.txt`: CBS キーは `[24]` だけ）。主シナリオは今回の変更で入ったもの。
- 補足: RuntimeWarning は出るので完全に無言ではない。ただし処理は止まらず、ILLA の選択や get_bler の値が誤り、ファイルも以後ずっと失敗する状態で保存される。
- **全体**: 事象 = 再現、実害 = 条件付き（文書化された追記で、既存より小さい CBS を足したとき）、L3。重要度 = **Important**（正当な使い方で公開 API の結果が誤る）。報告の重要度と同じ。

## 指摘 2: 新しい (category, index) の MCS がすべて飛ばされると、最後に `max()` が空で ValueError（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `new_bler_table` が最後に `ValueError: max() iterable argument is empty` で止まる | 事象 | L3 | 正しい | `f2_out.txt`: (0,7,[3])、(5,7,[3])、(5,1,[3]) のすべてで再現。スタックは `:1369 → :760 → :800 → :426` |
| 空の dict がシミュレーション前に作られる（`:1254-1260`） | 原因 | L1/L2 | 正しい（既存） | 旧版 `:1129,:1133` にも同じコードがある。例外の後、`bler_table` に `7: []` が残る |
| deep_update で `self._bler_table` に入り、`_get_batch_size_interp_mat` の `max([])`（`:421/:426`）で落ちる | 原因 | L2 | 正しい | 対照: 空の dict を飛ばす `_get_batch_size_interp_mat` に差し替えると正常に返る（4 回呼ばれた） |
| MCS decoder が拒否した MCS も飛ばされる | 到達性 | L2 | 正しい | `MCSDecoderNR(7 番の表)` は ValueError → `:1274` で飛ばされる |
| ValueError/RuntimeError（CUDA OOM など）を投げたシミュレーションも飛ばされる | 到達性 | L2/L3 | 正しい | `f2b_out.txt`: RuntimeError を投げる偽の sim で再現（新しい表 index 2）。さらに正当な入力でも起きる: 実際の sim_ber で PUSCH table 3 の MCS 0〜8（符号化率 < 1/5 → `Unsupported coderate`）だけを指定すると、新版は ValueError、旧版は正常に返る（`f2c_*_out.txt`） |
| 例外のとき内部の表はすでに変わっていて、filename は一覧に加わらない | 影響 | L3 | 正しい | `f2b_out.txt`: `bler_table` は `{0: {1: [3, 4], 2: []}}`、`filename appended: False` |
| 「新たに」止まる（変更による） | 分類 | L2 | 正しい | 旧版では同じ入力で `returned OK`。ただし旧版でも、その後の get_bler（範囲外）とセッター（`max()` が空）は同じく失敗する（`f2b_old_out.txt`）。壊れた状態そのものは既存で、変更は失敗を表に出す時点を早めた |
| 修正案 | 修正案 | L2（一部） | 有効そう | `_get_batch_size_interp_mat` で空を飛ばす対照で症状が消えた。`_set_mcs_entry` を使う案は試していない |

- 実害: 例外は全シミュレーションの後に出る。結果は `self.bler_table` と（filename があれば）ファイルに残る（`file has MCS4: True`）。失われるのは戻り値と、filename の登録。
- 条件: 「表にまだ無い (category, index) の MCS が、すべて飛ばされる」ときだけ起きる。無効な index・category は契約外の入力。OOM は実行環境による。符号化率 < 1/5 の MCS だけを選ぶのは正当だが狭い使い方。
- **全体**: 事象 = 再現、実害 = 条件付き（例外で止まるが、データは残り、回避も容易）、L3。重要度 = **Nit**（特殊な条件でだけ起き、例外で止まる。壊れた状態は既存）。報告の重要度（important）より下げた。

## 指摘 3: 縮退した BLER 曲線で QhullError（RuntimeError）が捕まらない（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 全 BLER が等しい（全 1）と QhullError `all points have the same x coordinate` になる | 事象 | L3 | 正しい | `f3_out.txt`（偽の sim）と `f3_real_out.txt`（**実際の sim_ber**、MCS 27、SNR [-5,0]、CBS [24,100]）で再現。スタックは `:1369 → :762 → :886` |
| SNR が 1 点で CBS が 2 つだと `not enough points` | 事象 | L2 | 正しい | `QH6214 ... not enough points(2)`。BLER 側は `my must be > ky` の警告で inf |
| QhullError は RuntimeError で、`except ValueError`（`:894`、`:831`）を通り抜ける | 原因 | L2 | 正しい | `issubclass(QhullError, RuntimeError)=True`、`ValueError=False` |
| `bler_table_filenames` のセッターも新たに失敗する | 事象 | L3 | 正しい | 新版のセッターは QhullError、旧版のセッターは OK（`f3_old_out.txt`） |
| 旧版の `new_bler_table` では起きなかった | 分類 | L2 | 正しい | 旧版は 3 つの例ですべて `returned OK`。ただし旧版でもコンストラクタで同じファイルを読むと QhullError になる（既存） |
| filename が None なら結果が失われる | 影響 | L2 | 部分的に正しい | 戻り値は失われる。しかし結果は `self.bler_table` に残っている（`f3_out.txt`: MCS 27 の SNR_db は [-5,0]） |
| BLER 表と SINR 表が別々の更新から来た状態になる | 影響 | L2 | 正しい | NaN を考慮して比べると、`bler_table_interp changed: True`、`snr_table_interp changed: False` |
| 修正案（`(ValueError, RuntimeError)` を捕まえる） | 修正案 | L2 | 有効 | 対照: unstruct の RuntimeError を ValueError に変える差し替え（1 回変換）で、警告を出して正常に返る |

- 到達性（標準的な使い方で起きるか）: `new_bler_table` では sim_set のすべての MCS が 1 つの `snr_dbs` を共有する。`f3b_out.txt`/`f3c_out.txt`: 実際の sim_ber で `snr=linspace(-5,5,5)`、MCS [5, 27]、CBS [24,200]、batch 100×5 とすると、MCS 27 の曲線が全 1 になり、**seed 0〜4 のうち 4 回**で全シミュレーションの後に QhullError で止まった（seed 0 では CBS 24 の -5 dB が 0.998 になり、縮退しなかった）。early_stop（既定 True）により、グリッドがウォーターフォールより上にあると全 0 にもなる。
- 実害: 例外が出るのはすべてのシミュレーションの後。オブジェクトはその後も、補間を伴う操作（セッターや次の `new_bler_table`）のたびに失敗する。データは `self.bler_table` とファイルに残る。
- **全体**: 事象 = 再現、実害 = 条件付き（ある MCS の曲線がグリッド全体で一定になったとき）、既定の sim 経路で L3。重要度 = **Important**（同じ SNR グリッドで複数の MCS を回すという標準的な使い方で、正当な入力でも例外で止まる。旧版は正常に返っていた）。報告の重要度と同じ。「結果が失われる」は一部だけ正しい。

## 指摘 4: Windows で別のハンドルが開いていると `os.replace` が PermissionError になり、実行が止まる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 読み取りのハンドルが開いていると `_write_table` が `PermissionError [WinError 5]` になる | 事象 | L2 | 正しい | `f4_f9_out.txt` F4a（同じプロセス） |
| 公開 API の `new_bler_table` が途中で止まる（except は (ValueError, RuntimeError) だけ） | 事象・影響 | L3 | 正しい | F4b: 2 つ目の CBS を計算している間に**別プロセス**の Python が `open(fn,'r')` する → 3 つ中 2 つ目の書き込みで PermissionError。ファイルには CBS [24] だけが残る。スタックは `:1333 → :369` |
| 旧版の `open(filename,'w')` は同じ状況で動く | 分類 | L2/L3 | 正しい | 対照: 同じ処理を旧版で流すと `new_bler_table OK`、CBS は [24,100,200]（`f4_controls_old_out.txt`）。新版で単純に `open(fn,'w')` しても OK |
| 原因は delete-share（FILE_SHARE_DELETE）が無いこと | 原因 | L2（間接） | おそらく正しい | Python の `open` では起きるが、PowerShell の `Get-Content -Wait`（tail -f 相当）では新版でも起きなかった。共有モードは直接は測っていない |
| エディタやアンチウイルスでも起きる | 到達性 | L0 | 未証明 | 試していない。tail 型の読み手（pwsh）では起きなかった |
| symlink の filename は通常ファイルに置き換わる | 事象 | L2 | 正しい（Linux） | `f4_symlink_out.txt`: Linux（WSL）上で `_write_table` と同じ処理の写しを実行すると、`islink=False` になり、リンク先は古い内容のまま。対照の `open(link,'w')` はリンク先に書く。Windows では symlink を作る特権が無く試せなかった（WinError 1314、実行環境） |

- 到達性: 別プロセスが FILE_SHARE_DELETE なしでハンドルを持っている瞬間に書き込みが重なったときだけ起きる。既定の状態では起きない。
- 実害: 例外で止まり、残りのシミュレーションが無駄になる。書き込み済みの分はファイルに残り、`write_mode='a'` でやり直せる（追記は今回の変更で CBS 単位にマージされる）。symlink の場合は、リンク先が更新されない（Linux で確認）。filename に symlink を使ってよいかは docstring に書かれていない。
- **全体**: 事象 = 再現、実害 = 条件付き、L3。重要度 = **Nit**（外部のプロセスがハンドルを持つという特殊な条件でだけ起き、例外で止まり、やり直しも容易）。報告の重要度（important）より下げた。旧版から見ると Windows での退行であることは事実。

## 指摘 5: CBS が 1 つの表で `snr_table_interp` が CBS ごとに変わる（報告: important）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| CBS が 1 つで、BLER に同じ値が繰り返されると、`snr_table_interp` が CBS の行ごとに異なる | 事象 | L3 | 正しい | `f5_out.txt`。公開のコンストラクタでファイルを読み、公開の property で確認 |
| 例 A（SNR [-5..20]、BLER [1,1,0.5,0.01,0,0]）で、BLER 0.9 の値が -3〜1 dB | 数値 | L2 | 正しい | 87 行中、-3.0 と 1.0 の 2 通り。1D の区分線形曲線から逆算した参照値は 1.0 dB（(0,1)–(5,0.5) の区間）。-3 dB は曲線上に無い点 |
| 例 B（[1,0,0]、SNR [0,10,20]）で、BLER 0.01 の行 0 が 9.9 dB、行 1 が 19.8 dB | 数値 | L2 | 正しい | 行 0..3 = [9.9, 19.8, 9.9, 19.8]。参照値は 9.9 dB。BLER 0.5 でも 5/10 dB が交互に出る |
| 約 86 行にコピーされる | 数値 | L1/L2 | ほぼ正しい | `union1d(arange(24,8448,100) [85 点], [100,101])` = 87 行（点の数 261 = 87×3） |
| griddata/Qhull が重複点の片方を「ランダムに」残す | 原因 | L2 | 部分的に正しい | `f5b_new_out.txt`: Delaunay では重複・同一平面上の点 87 個が除外され、残る SNR（10 か 20）は CBS ごとに変わる。ただし 2 回の実行で同じ結果になり、**決定的**である（「ランダム」は誤り） |
| 新しい docstring（とテスト）に反する | 契約 | L1 | 正しい | `_get_bler_curves` の docstring（`:768-770`）は「どの CBS にも同じ曲線」としている。`test_single_cbs_table` も CBS 方向に一定であることを assert している（単調な曲線のとき） |
| 修正案（重複を除く・1D で計算する） | 修正案 | L2（近似） | 有効そう | 対照: 重複を除いた曲線（1@0, 0.5, 0.01, 0@15）では全行が参照値と一致 |

- 影響の範囲: `get_bler`、`PHYAbstraction` の呼び出し、ILLA は `bler_table_interp` を使うので影響を受けない（get_bler は CBS 24/100/8000 で一致）。`snr_table_interp` はリポジトリの src・tutorials の中では、どこからも読まれていない（grep で確認）。影響を受けるのは、公開の property を直接読む利用者。
- 旧版との比較: CBS が 1 つのファイルは、旧版ではコンストラクタで QhullError になり読み込めなかった（`f5b_old_out.txt`）。CBS が 1 つの表への対応は今回の変更で入った機能で、この不具合はその中のもの。なお、複数の CBS に同じ曲線がある場合（既存の経路、例 D）でも、BLER 0.9 は -3 dB になる。平らな区間（同じ BLER が続く部分）を扱えない griddata の性質自体は既存のもの。
- **全体**: 事象 = 再現、実害 = 条件付き（`snr_table_interp` を直接読む利用者に、CBS が 1 つで同じ BLER が繰り返される表を渡したとき。early_stop による末尾の 0 などで現実的に起きる）、L3。重要度 = **Important**（テストで示された正当な入力で、公開 property が警告なしに最大 9.9 dB ずれる）。報告の重要度と同じ。ただし、ライブラリ内でこの値を使うところは無い。

## 指摘 6: 同じファイルへの並行の追記で、互いの結果を上書きする（報告: pre_existing）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 追記ではファイルを最初に 1 回読み、CBS ごとに表全体を書き直すので、最後に書いた方が勝つ | 原因・事象 | L3 | 正しい | `:1202`、`:1333`。`f6_7_8_11_new_out.txt`: ジョブ A（MCS 3）の実行中にジョブ B（MCS 4）が完了するよう、2 つのインスタンスの実行を決定的に交互にした → 最終的なファイルは [3,5] で、MCS 4 が消えた。対照の逐次実行では [3,4,5] |
| アトミックな置換では防げない | 原因 | L2 | 正しい | 新版の `os.replace` でも同じ結果 |
| 既存の問題 | 分類 | L2 | 正しい | 旧版でも同じ結果（`f6_7_8_11_old_out.txt`） |
| 「よくある構成（MCS ごとに 1 プロセス）」 | 到達性 | L0 | 未証明 | docstring に並行の書き込みについての記述は無い |

- **全体**: 事象 = 再現（同じプロセス内の 2 つのインスタンスで交互実行を模した）、実害 = 条件付き（並行に書き込むとき、データが失われる）、L3。並行の利用が契約に入るかは不明 → 重要度 = **Nit**（契約次第で Important）。既存の問題。報告の分類と同じ。

## 指摘 7: 「No BLER table found」の警告が出ない（報告: pre_existing）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `self._bler_table` は常に `{"category": {}}` で、`== {}` は常に偽 | 原因 | L2 | 正しい | `:388`、`:403`。`bler_table == {}: False` |
| `load_bler_tables_from='missing.json'` ではファイルごとの警告しか出ない | 事象 | L3 | 正しい | 警告は `BLER table file ... does not exist` の 1 件だけ。`[]` を渡すと警告は 0 件 |
| 修正案（`not self._bler_table['category']`） | 修正案 | L2 | 有効 | 対照: セッターの写しで条件だけを変えると、2 件目の警告が出る |
| 既存の問題 | 分類 | L2 | 正しい | 旧版 `:358` も同じで、結果も同じ |

- **全体**: 事象 = 再現、実害 = なし（結果は変わらず、診断用の警告が出ないだけ）、L3。重要度 = **Nit**。既存の問題。

## 指摘 8: 戻り値の表が `self.bler_table` と CBS の dict や SNR のリストを共有する（報告: pre_existing）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| CBS の dict と SNR_db のリストを共有する | 事象 | L2 | 正しい | `is` で比べると True（新旧とも） |
| 戻り値を変更すると内部の表も変わり、補間は古いまま | 影響 | L3 | 正しい | `t[...]['CBS'].clear()` の後、内部の CBS は `{}`。get_bler は変更の前後で同じ 1.0 |
| 新しい MCS の項目すべてが 1 つの snr_dbs リストを共有する | 事象 | L2 | 正しい | MCS 4 の SNR リストに追加すると、内部の MCS 3 の SNR_db も変わる |
| 既存の問題 | 分類 | L2 | 正しい | 旧版でも同じ |

- 契約: 戻り値（`:output new_table:`）がコピーかどうかは書かれていない。`bler_table` は read-only と書かれている → 戻り値を変更してよいかは契約不明。
- **全体**: 事象 = 再現、実害 = 条件付き（呼び出し側が戻り値を変更したとき）、L3。重要度 = **Nit**（契約次第で Important）。既存の問題。

## 指摘 9: 読み取り専用のファイルで .tmp が残り、エラーが一時ファイルを指す（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `<file>.<uuid>.tmp` が残る | 事象 | L2 | 正しい | `f4_f9_out.txt` F9: listdir に `t.json` と `t.json.<uuid>.tmp` |
| 送出されるエラーが一時ファイルを指す | 事象 | L2 | 部分的に正しい | 送出されるのは `os.remove(tmp)` の PermissionError。元の replace のエラーは `__context__` として残り、traceback にも出る（完全に置き換わるわけではない） |
| copymode で tmp が読み取り専用になるので os.replace が失敗する | 原因 | L2 | 部分的に正しい | 対照: copymode を無効にしても os.replace は失敗する（読み取り専用なのは置換先）。ただし tmp は消え、エラーは `t.json` を指す。copymode が原因なのは「後片付けの失敗」のほう |
| 修正案 | 修正案 | L2（一部） | 有効そう | copymode を外すと、tmp が残らないことを確認 |

- 旧版も PermissionError で止まる（`open(fn,'w')`、`t.json` を指す）。
- **全体**: 事象 = 再現、実害 = 条件付き（読み取り専用のファイルで、ごみファイルが残り、エラーがわかりにくい）、L2。重要度 = **Nit**。報告の重要度と同じ。

## 指摘 10: テストの `monkeypatch.undo()` が fixture の差し替えも戻す（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `undo()` の後、`sim_ber` は本物に戻る | 事象 | L2 | 正しい | `f10_out.txt`: テストの写しで `sim_ber is REAL: True` |
| この後に `new_bler_table` を呼ぶと本物のモンテカルロが走る | 影響 | L2 | 正しい | 本物の sim_ber が 1 回呼ばれた（小さな batch で 0.46 s。既定の batch 1000×100 ならもっと遅い） |
| `:532` は標準ライブラリの `json.dump` 自体を差し替える | 事象 | L2 | 正しい | 差し替え中は `json.dump is failing_dump: True` |
| `monkeypatch.context()` を使えば fixture の差し替えは残る | 修正案 | L2 | 正しい | 対照テストで fake が残ることを確認 |

- 今のテストには undo の後の呼び出しが無いので、現時点での実害は無い（リポジトリのテストは pass）。
- **全体**: 事象 = 再現、実害 = なし、L2。重要度 = **Nit**。報告の重要度と同じ。

## 指摘 11: 整数でない MCS・table index・category が黙って切り捨てられる（報告: nit）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| MCS 14.5 が、何も表示されずに MCS 14 として計算される | 事象 | L3 | 正しい | `f6_7_8_11_new_out.txt`: sim のパラメータ (4, 0.540039) = `MCSDecoderNR(14,1,0)`。警告は 0 件 |
| write_mode='w' で内部の MCS 14 の項目を置き換える | 影響 | L3 | 正しい | MCS 14 の SNR_db が既定の [-5,-3.21,…] から [0,10] に変わる |
| cb_sizes には検査がある（`:1183`）が、キーと MCS には無い（`:1190,1253,1258,1263`） | 原因 | L1 | 正しい | コードを読んで確認 |
| 変更で入った挙動 | 分類 | L2 | 正しい | 旧版では同じ入力で sim が呼ばれず、項目も作られない（decoder が拒否して飛ばされる） |

- 契約: sim_set は「list of MCS indices」。MCS の index は定義上整数なので、14.5 は契約の外。
- **全体**: 事象 = 再現、実害 = 条件付き（契約外の入力のとき）、L3。重要度 = **Nit**。報告の重要度と同じ。

---

## 一覧

| id | 場所 | 事象 | 実害 | 証明 | 重要度（証明にもとづく） | 報告 | 差 |
|---|---|---|---|---|---|---|---|
| 1 | phy_abstraction.py:778 | 再現 | 条件付き | L3 | Important | important | 同じ |
| 2 | phy_abstraction.py:1369 | 再現 | 条件付き | L3 | Nit | important | 下げた（特殊な条件、例外で止まる、データは残る） |
| 3 | phy_abstraction.py:894 | 再現 | 条件付き | L3 | Important | important | 同じ（「結果が失われる」は一部だけ正しい） |
| 4 | phy_abstraction.py:369 | 再現 | 条件付き | L3 | Nit | important | 下げた（外部のハンドルという特殊な条件、例外で止まる） |
| 5 | phy_abstraction.py:784 | 再現 | 条件付き | L3 | Important | important | 同じ（「ランダム」は誤りで、決定的。ライブラリ内に利用箇所は無い） |
| 6 | phy_abstraction.py:1202 | 再現 | 条件付き | L3 | Nit（契約不明） | pre_existing | 既存の問題 |
| 7 | phy_abstraction.py:403 | 再現 | なし | L3 | Nit | pre_existing | 既存の問題 |
| 8 | phy_abstraction.py:1366 | 再現 | 条件付き | L3 | Nit（契約不明） | pre_existing | 既存の問題 |
| 9 | phy_abstraction.py:368 | 再現 | 条件付き | L2 | Nit | nit | 同じ（原因の一部は誤り） |
| 10 | test_phy_abstraction.py:542 | 再現 | なし | L2 | Nit | nit | 同じ |
| 11 | phy_abstraction.py:1190 | 再現 | 条件付き | L3 | Nit | nit | 同じ |

新しい問題: なし（verdicts.json には加えていない）。
観察（問題かどうか判断していない、未検証）: `f3c` の seed 0 で、MCS 27（64QAM、高い符号化率）、CBS 24 が -5 dB で BLER 0.998 になった（500 ブロック中 1 ブロックが成功）。今回の変更とは関係なく、原因も調べていない。

## 試したが失敗した証明・うまくいかなかった試み

- 指摘 4 の symlink（Windows）: `os.symlink` が WinError 1314（特権が無い）で作れなかった（実行環境）。代わりに WSL（Linux）上で `_write_table` と同じ処理の写し（`f4_symlink_linux.py`）を実行して確かめた。Windows 上の実コードでは未確認。
- 指摘 4 の「エディタ・アンチウイルス」: tail 型の読み手（`pwsh Get-Content -Wait`）では再現しなかった。エディタとアンチウイルスは試していない（未証明）。
- 指摘 2 の最初の OOM 再現（`f2_empty_max.py` の後半）: 偽の sim の判定条件（変調次数 2）を間違え、例外が発火しなかった。`f2b_runtime_error.py` で直して再現した。
- 指摘 3 の最初の複数 MCS の実シミュレーション（`f3b`、verbose=False）: MCS 27 の CBS 24 に 0.998 が出て縮退せず、正常に返った。seed を固定した `f3c` で 5 回中 4 回の再現を確かめた。
- 指摘 3 の最初の比較: `torch.equal` を使ったので、NaN（NaN≠NaN）のせいで旧版でも「snr_table_interp changed: True」と誤って出た。`allclose(equal_nan=True)` に直して比べ直した。
- 指摘 5 の旧版での実行（`f5_single_cbs_snr.py`）: 旧版には `_get_bler_curves` が無く AttributeError になった。旧版の挙動は `f5b_cause_old.py` で確かめた。
- `git archive HEAD~1 src | tar -x` で、`src/sionna/rt` の symlink（submodule 先）を作れないエラーが出た。sys の検証には関係しない（旧版の import と動作は確認済み）。
