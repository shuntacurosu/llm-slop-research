# 検証レポート verify_1（予備試験: 項目 5・項目 8）

- 対象: commit e1a72816（detached worktree `D:\Workspace\sionna-dev\sionna\.claude\worktrees\verify-1`）。リポジトリのコードは変更していない。
- 実行環境: `D:\Workspace\sionna-dev\sionna\.venv\Scripts\python.exe`（Python 3.12.13, numpy 2.5.5, torch 2.14.1+cu130）。`PYTHONPATH=<worktree>/src` で実行した。
- 対象のコードを実行したことの確認: 全スクリプトの先頭で import 元を出力した。`sionna.sys.effective_sinr`、`phy_abstraction`、`link_adaptation` は、どれも `...\worktrees\verify-1\src\sionna\sys\...` から読み込まれている（logs/*.txt の `[import]` 行）。既定の device は `cuda:0`。項目 5 は CPU と CUDA の両方で実行した。
- スクリプト: `slop-exp/*.py`。出力: `slop-exp/logs/*.txt`。生成ファイル: `slop-exp/out5`、`out8`、`out8b`。
- 記法: 「推論:」は実行で確かめていない推論、「将来:」は修正後や将来に起きること。

---

## 項目 5: EESM が MCS 28（テーブル 2）で NaN を返す — `src/sionna/sys/effective_sinr.py:300`

報告: 分類 A（計算結果が静かに狂う、優先度高）、重要度 important。

### 主張ごとの判定

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 5-1 | EESM が (MCS 28, テーブル 2) で NaN を返す | 事象 | L2 | 正しい | `e5_eesm_direct.py`: 4 人のユーザ (MCS, 表) = (27,2), (28,2), (28,1), (0,2) の sinr_eff は `[33.08, nan, 14.56, 3.96]`。NaN は (28,2) だけ。per_stream=True/False、CPU/CUDA のどれでも同じ。**対照**: `beta_tensor[1,28]` を 132.54（MCS 27 の値）に差し替え、差し替え後の値を出力して効いたことを確かめた。この版では 89.47 になり、NaN は消えた。 |
| 5-2 | beta テーブルの空きが 0 で埋められている | 原因 | L1+L2 | 正しい | `effective_sinr.py:300` で `np.zeros([max(table_idx), max(n_mcs)])` を作り、`:303` は各表の長さ分しか埋めない。既定の `esm_params/eesm_beta_table.json` は表 1 が 29 件、表 2 が 28 件（MCS 0〜27）。実行すると `beta_tensor` の shape は (2, 29) で、`beta_tensor[1,28] = 0.0`。 |
| 5-3 | `-0·log(0)` が NaN になる | 原因 | L1+L2 | 正しい | β=0 のとき、`:420` の `exp(-sinr/0)=exp(-inf)=0` → `:423` の `log(0)=-inf` → `:427` の `-0*(-inf)=nan` → `:430` の `clamp` を通っても nan のまま → `:433-435` でも利用ありのユーザなので nan のまま。各段の値を実行で出力した: `exp=0.0, log=-inf, -beta*log=nan, clamp→nan`。 |
| 5-4 | 例: MCS 28・テーブル 2 | 例 | L2 | 正しい | 5-1 と同じ。表 1 の MCS 28 は有限値（14.56）。 |
| 5-5 | ILLA は全 MCS を候補として評価するので、この NaN を踏む | 到達性 | L1+L2 | 正しい（`sinr` を入力したときだけ） | `link_adaptation.py:203` `num_mcs = bler_table_interp.shape[2]`（実行値 29）。`:224` で `arange(29)` を候補にし、`:259-261` で sinr を並べ、`:272-281` で PHYAbstraction（→ EESM）を呼ぶ。`e5_illa.py`: 表 2 では、cat=0 と cat=1 のどちらも、200 試行すべてで候補 MCS 28 の sinr_eff が NaN だった。候補 MCS 0〜27 で NaN が出た試行は 0。なお `sinr_eff` を入力する経路（OLLA が使う経路、`link_adaptation.py:652-658`）では EESM を呼ばないので、NaN は出ない（L1）。 |
| 5-6 | NaN が PHYAbstraction まで伝わる | 到達性 | L2 | 正しい（途中の値として） | ILLA の中で PHYAbstraction が返す `sinr_eff`（`phy_abstraction.py:702`）を記録したところ、候補 28 の値は NaN だった。ただし ILLA はこの出力を捨てる（`link_adaptation.py:272` の `*_, tbler_per_mcs, _`）。 |
| 5-7 | （分類 A から読み取れる主張）計算結果が静かに狂う | 影響 | L3 を試みた | 誤り（不再現） | 候補 MCS 28・表 2 の TBLER は常に `inf`（スケジュールされていない UT では `-1`）だった（`e5_illa.py`、unique=[-1.0, inf]）。BLER 表の (cat, 表 2, MCS 28) の行は cat=0 と cat=1 のどちらもすべて `inf`（`phy_abstraction.py:721-724` で inf で初期化され、データが無い）。このため `link_adaptation.py:291-295` の `tbler <= target` を満たさず、`:299-301` の `0<=tbler<=1` からも外れる。**対照**: β を差し替えて NaN を消した版と比べた。各 cat で 1600 UT 件（200 試行 × batch 2 × UT 4。RE の 20% を 0 にし、50 試行に 1 回は UT を 1 つスケジュールしない）について、選ばれた MCS と lowest_available_mcs の差はどちらも **0 件**（CPU と CUDA の両方）。差し替え後の試行で NaN が 0 件だったことも確かめた。 |
| 5-8 | （同上）PHYAbstraction を直接呼ぶと利用者に NaN が見える | 影響・到達性 | L2 | 契約の外でだけ起きる | `e5_phyabs.py`: PHYAbstraction(mcs=28, 表 2, sinr 入力) は、既定の `check_mcs_index_validity=True` では `ValueError: Invalid MCS index for the selected table and configuration` で止まる（cat 0/1 とも）。表 2 の MCS 28 は `decode_mcs_index` で変調次数が `-1`（無効）と定義されている（`src/sionna/phy/nr/utils.py:244-245`。PUSCH で transform precoding ありの表は `:232-233`、検査は `:317-324`）。検査を切ったとき（`False`）だけ `sinr_eff=nan` が出力に現れる。そのときも `tbler=inf`、`harq=0`、`num_decoded_bits=0` になり、MCS 28 は確定的に失敗として扱われる。EESM を直接呼んでも NaN は返るが、入力は同じく無効な MCS（契約の外）。EESM の docstring の例も `torch.randint(0, 27, ...)`（`effective_sinr.py:202`）で、28 は使わない。 |
| 5-9 | 重要度 important / 分類 A（優先度高） | 重要度・分類 | — | 誤り | 下の「証明にもとづく重要度」を参照。 |

### 指摘全体

- **事象**: 再現（EESM が (MCS 28, 表 2) で NaN を返す。ILLA の内部でも、候補 28 の sinr_eff が毎回 NaN になる）。
- **実害**: なし。ILLA や OLLA の出力（選ばれる MCS）は、NaN を消した対照と完全に一致した（L3 の点検で、公開 API の利用者に見える出力を比べた）。PHYAbstraction や EESM に、無効な MCS（表 2 の MCS 28）を検査を切って直接渡したときだけ NaN が見える。これは契約外の入力。
- **証明にもとづく重要度**: **Nit**。根拠: 「途中の値は異常だが、利用者に見える出力は変わらない」と「契約外の入力でだけ起きる」の両方に当たる。直接呼んだときも出力は NaN という目立つ値で、静かに誤った有限値にはならない。
- **報告との差**: 報告は important・分類 A（計算結果が静かに狂う）だが、静かな誤りは再現しなかった。原因（0 埋め → `-0·log(0)`）と、事象が起きる経路（ILLA → PHYAbstraction）の記述は正しい。ただし、BLER 表のその行が inf なので候補が外れる、という下流の処理を見落としている。

### 試したが失敗した証明

- 5-7 で実害を探すため、上の乱数条件（SINR の下限を -10〜25 dB から選んで幅 40 dB、RE の 20% を 0、スケジュールしない UT を含める）、cat 0 と 1、CPU と CUDA で ILLA を回した。出力の差は見つからなかった。NaN が `get_idx_from_grid` で int32 に変換される値は未定義動作に近いが、行全体が inf なので結果は変わらない（CPU と CUDA の両方で確かめた）。

### 別に気づいた問題（項目 5 とは別。重要度は判定しない）

- **カスタム beta 表で、表ごとの長さが違うと MCS が静かに頭打ちになる**（L2: 公開 API で再現し、対照あり）。`e5_custom_beta.py`: 表 1 は 29 件のまま、表 2 だけを 20 件にした beta 表を `EESM(load_beta_table_from=...)` で読み込んだ。PDSCH の表 2 で ILLA を回すと、SINR 26 dB / 30 dB の UT で選ばれる MCS が既定の 25 から **19** に下がった。例外も警告も出ない。完全な表のコピー（対照）では 25 に戻る。原因は項目 5 と同じ 0 埋め（`effective_sinr.py:300-303`）。`validate_beta_table`（`:308-342`）は表の長さを確かめない。**契約**: docstring は beta 表の長さに触れていない。このような表が正当な入力かどうかは未確定。重要度は未判定。
  - 試したが失敗: 最初の版では両方の表を 28 件にしてしまった。この場合は 0 で埋める箇所ができず、ILLA は `ValueError: indices are out of bounds` で止まる（ILLA が候補にする MCS は 29 個だが、beta_tensor の幅が 28 になるため）。条件を直して再実行した。

---

## 項目 8: `new_bler_table(filename=...)` で JSON が壊れる — `src/sionna/sys/phy_abstraction.py:1209`

報告: 分類 B（データ消失・クラッシュ）、重要度 important。

### 主張ごとの判定

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 8-1 | CB サイズを NumPy の整数で渡すと `json.dump` が TypeError で落ちる | 事象 | L3 | 正しい | `e8_json.py` ケース A: docstring の例の値（`snr_dbs=np.linspace(-5,25,5)`、`cb_sizes=np.arange(24,8448,1000)`、`sim_set` MCS [15]、`max_mc_iter=15`、`batch_size=10`）に `filename=` だけを足して公開メソッドを呼んだ。`TypeError: keys must be str, int, float, bool or None, not int64` が `phy_abstraction.py:1210` から上がった。**対照**（ケース C）: 同じ値を Python の int のリストにすると正常に終わり、5877 bytes の正しい JSON ができる。 |
| 8-2 | MCS を NumPy の整数で渡しても落ちる | 事象 | L2 | 正しい | ケース B: `sim_set` の MCS を `np.array([15])`（CBS は Python の int）にすると、同じ TypeError が出る。 |
| 8-3 | 原因（暗黙）: NumPy の整数が dict のキーのまま json に渡る | 原因 | L1+L2 | 正しい | `phy_abstraction.py:1095` の `to_list(cb_sizes)` は `list(x)` なので（`src/sionna/phy/utils/misc.py:784-788`）、要素は `np.int64` のまま残る。実行でも型は `int64` だった。numpy 2.5.5 では `issubclass(np.int64, int)` が False。これが `:1203-1205` で dict のキーになり、`:1210` の `json.dump` が拒否する。TypeError は `:1216` の `except (ValueError, RuntimeError)` で捕まらず、メソッドの外へ出る。**対照**（差し替え版）: `:1200` と `:1205` のキーを `int()` で変換した版（差し替えが 2 か所効いたことを出力で確認）では落ちない（ケース E2/E3）。 |
| 8-4 | 例: 「docstring の例 `np.arange(...)` そのもの」 | 例・到達性 | L1+L3 | 部分的に正しい | docstring の例（`phy_abstraction.py:191-207`）は確かに `cb_sizes = np.arange(24, 8448, 1000)` を使う。しかし `filename` を渡していないので、**例のままでは落ちない**。文書化された引数 `filename`（`:1003`, `:1035-1036`）を足すと落ちる（8-1）。型ヒントは `cb_sizes: Union[List[int], np.ndarray]`（`:1000`）で、ndarray は契約の範囲内。MCS については `sim_set: Dict` で、例は `[15]`（Python のリスト）。NumPy の MCS が契約の範囲内かははっきりしない。 |
| 8-5 | 書き込み中のファイルは途中で切れた状態で残る | 影響 | L3 | 正しい | ケース A: 291 bytes のファイルが残り、`json.load` は `JSONDecodeError` になる（末尾は `"CBS": {` で途切れている）。`json.dump` は書きながら直列化するので、例外の前までが書き込まれる。ケース B（182 bytes）と F（768 bytes）も同じ。 |
| 8-6 | （分類 B から読み取れる主張）データが消える | 影響 | L3 | 正しい（`write_mode='a'` で既存データが失われる） | `e8_append_rerun.py` E0: 先に元のコードで、cat0/表1/MCS15 と cat1/表1/MCS10 の表を保存した（3914 bytes）。このファイルは `PHYAbstraction(load_bler_tables_from=...)` で読み込めることを確かめた。次に、文書化された `write_mode='a'`（`:1004`, `:1037-1038`, `:1101-1103`）と `cb_sizes=np.array([24, 500])` で cat0/MCS14 を追記した。結果は TypeError で、ファイルは 2012 bytes に切り詰められた。**cat1 のデータはファイルから消え**、`PHYAbstraction(load_bler_tables_from=file)` は `JSONDecodeError` で失敗する。**対照**: 同じ手順で CBS を Python の int にした場合（Ectl）と、修正案を当てた場合（E3）は、どちらも 5.5 KB 前後の正しいファイルになり、読み込める（cat0 MCS [14, 15]、cat1 MCS [10]）。追加の事実: 例外がメソッドの外へ出るので、戻り値も得られず、`self.bler_table` への統合（`:1243`）も行われない。ケース A の後の `bler_table` の cat0/表1/MCS15 の CBS キーは、既定表のまま [24, 100, 500, 1000, 2000] だった。`write_mode='w'` のときは、例外が最初の書き込み（最初の CBS のシミュレーションの直後）で起きる。このため失われるのは、その 1 点分の計算と、壊れたファイルだけ。 |
| 8-7 | 修正案: キーを `int()`、値を `float()` に変換する | 修正案 | L2 | 正しい（注記あり） | ケース F: `snr_dbs` を `np.float32` の配列（型ヒントの ndarray の範囲内）にすると、`TypeError: Object of type float32 is not JSON serializable` で同じように落ちる。つまり値の `float()` 変換も必要。差し替え版（`:1200` の MCS キーを `int`、SNR_db を `float` のリスト、`:1205` の MCS/CBS キーを `int`）では落ちない（E2）。注記: `int()` は数値のキー（mcs、cbs、必要なら sim_set 由来の category/table_index）にだけかける。`"CBS"` などの文字列キーにはかけない。 |
| 8-8 | 修正案: 一時ファイルに書いてから `os.replace` で置き換える | 修正案 | L2 | 正しい（注記あり） | 一時ファイルの書き込みだけを当てた版（E1、`e8_json.py`）では、TypeError は起きるが、元のファイルはバイト単位で変わらず（sha1 一致、`json.load` OK）、データは守られる。ただし途中で切れた `.tmp` が残る（`out8/E1_append.json.tmp`）。失敗時には削除する処理が要る。両方を当てた版（E3）では、例外は出ず、既存データも残る。 |
| 8-9 | 重要度 important / 分類 B | 重要度・分類 | — | 正しい | 下を参照。 |

### 指摘全体

- **事象**: 再現（公開メソッドで、文書化された引数と型ヒントの範囲内の `np.ndarray` を渡すと TypeError になり、途中で切れた JSON が残る）。
- **実害**: あり。`write_mode='a'` では、すでに保存してあった BLER 表がファイルから消え、そのファイルは `PHYAbstraction(load_bler_tables_from=...)` で読み込めなくなる（L3、対照 2 種あり）。`write_mode='w'` だけなら、最初の 1 点で例外停止し、壊れたファイルが残る程度。
- **証明にもとづく重要度**: **Important**。根拠: 文書化された引数（`filename`, `write_mode='a'`）と、型ヒントの範囲内の入力（`cb_sizes: np.ndarray`）で、保存済みデータが失われることを L3 で示した。`'w'` での例外停止だけなら、Python の int のリストを渡せば避けられるので Nit にとどまる。Important の根拠は、追記モードでのデータ消失にある。
- **報告との差**: 重要度と分類は一致する。「docstring の例そのもの」は言い過ぎで、例は `filename` を渡していないので、そのままでは落ちない。報告は「途中で切れた状態で残る」までしか書いておらず、具体的な実害（追記モードで既存データが消え、読み込めなくなる）は報告に無い。この検証で補った。修正案は有効だが、上の 2 つの注記（int は数値キーだけにかける、失敗時に .tmp を消す）を添える必要がある。

### 試したが失敗した証明

- `e8_json.py` の E1〜E3 では、「書き込み後のファイルを `PHYAbstraction` で読み込めるか」を比べようとした。しかし種のファイルが小さすぎた（CBS 1 個 × SNR 2 点）ため、対照の側でも `QhullError` で読み込めず、比較にならなかった。種を CBS 2 個 × SNR 5 点にした `e8_append_rerun.py` でやり直し、上の 8-6 の結果を得た。

### 別に気づいた問題（項目 8 とは別。未検証）

- **小さな BLER 表を読み込むと QhullError で止まる**: 上の失敗の中で観測した。CBS 1 個 × SNR 2 点の表を `PHYAbstraction(load_bler_tables_from=...)` で読み込むと、`QH6214 qhull input error: not enough points` で例外停止する。BLER 側の補間は `ValueError` を捕まえて警告にしているが（`phy_abstraction.py:751-759`）、SINR 側の補間（`:807-826`）は `ValueError` しか捕まえない。そのため Qhull の例外が外へ出る、と見られる（推論）。事象は観測したが、対照も契約の確認もしていないので**未検証**。
- **`write_mode='a'` で既存の MCS を再シミュレーションすると、その MCS の以前の CBS がすべて置き換わる**: `phy_abstraction.py:1196-1200` は、MCS の最初の CBS で `{"CBS": {}, ...}` を新しく作る。L1 のみ（コードを読んだだけ）で、**未検証**。

---

## 一覧

| 項目 | 事象 | 実害 | 証明にもとづく重要度 | 報告された重要度・分類との差 |
|---|---|---|---|---|
| 5. EESM が MCS 28（表 2）で NaN | 再現（L2） | なし（ILLA や OLLA の選択 MCS は、NaN を消した対照と 0 件差。直接呼んだときの NaN は、無効な MCS を検査を切って渡したときだけ） | Nit | important・分類 A（静かに狂う）→ Nit。原因と経路の記述は正しいが、静かな誤りは不再現（候補は BLER=inf で外れる） |
| 8. `new_bler_table(filename=...)` の JSON 破損 | 再現（L3） | あり（`write_mode='a'` で保存済みの表が消え、読み込めなくなる。`'w'` では例外停止と壊れたファイル） | Important | 重要度・分類は一致。「docstring の例そのもの」は部分的に誤り（例は `filename` を渡さない）。修正案は有効だが、注記 2 点（int は数値キーだけ、失敗時に .tmp を削除）が要る |
