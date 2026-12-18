# 検証報告書（slop-verify、HEAD 733073785d2c54bae0e2d70ada014540d587eb03）

- レビュー対象: HEAD~1（ce0c8513）→ HEAD（スナップショット）の差分。`doc/source/phy/phy.bib`、`src/sionna/phy/channel/utils.py`（docstring のみ）、`src/sionna/sys/topology.py`、`test/unit/sys/test_topology.py`
- 実行環境: 指定の venv の Python（torch 2.14.1+cu130、CUDA 使用可）。`PYTHONPATH=<repo>/src`。各スクリプトの先頭で `sionna.__file__` を出力し、作業場所の `src` を読み込んだことを確かめた。
- 比較用に HEAD~1 の `src` を `slop-exp/old/src` に展開した（`git archive HEAD~1 src`。`rt` の symlink は作れなかったが、sys/phy の実行には不要だった）。
- 乱数: すべて `config.seed` を固定した（exp1: 1234、exp1b: 7、exp2: 42、exp34: 3/11、exp7: 5）。
- 追跡ファイルは変更していない（`git status --porcelain` は `?? slop-exp/` だけ）。

---

## 指摘 1 — `drop_uts_in_sector` が UT を六角形セルの外に置き、エラーを出さない（utils.py:1147）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| min_bs_ut_dist > isd/2 のとき UT がセル外に置かれ、例外は出ない | 事象 | L3 | 正しい | exp1: `drop_uts_in_sector(2,2000,60,100)` で 4000 点すべてがセル外（最大のはみ出し 9.95 m）。例外なし |
| `_sample_hexagon_half_sector` に渡す前に min ≤ isd/2 を確かめていない。サンプラーの docstring は r_min2 ≤ apothem² を要求している | 原因 | L1+L2 | 正しい | utils.py:1138-1157 に検査が無い。サンプラーの要求は utils.py:1008-1009。対照: 同じ検査を monkeypatch で足すと min=60 は `ValueError`、min=35/50 はそのまま通り、セル外は 0 点（パッチ版の呼び出し 3 回を確認） |
| HexGrid.call にはこの検査がある | 原因 | L1 | 正しい | topology.py:809-815 `check_tensor(min_bs_ut_dist <= self._isd / 2, ...)` |
| generate_uts_topology / gen_single_sector_topology(_interferers) 経由でも検査されない | 到達性 | L2 | 正しい | exp1: `gen_single_sector_topology(uma, min=60, isd=100)` は 4000/4000 点、min=55 は 3335/4000 点、`..._interferers` は 1000/1000 点がセル外 |
| セル半径 57.7 m、最大距離 59.9993 m | 例・数値 | L2 | 正しい | 半径 = 100/√3 = 57.735。最大距離は double 精度・seed 1234 で 59.9993、float32 で 59.9987。どの seed でも r_min=60 未満に収まる（distance² が [r_hi², r_min²] の間で引かれるため） |
| 修正案: サンプリング前に `check_tensor(r_min2 <= r**2)` | 修正案 | L2 | 妥当 | 上の対照実験で、この検査は min=60 を拒否し、35 と 50 は通した |
| pre_existing | 分類 | L1 | 正しい | HEAD~1..HEAD で `drop_uts_in_sector` は変わっていない（utils.py の差分は docstring だけ） |

到達性の補足:
- 既定値では起きない。5 シナリオすべてで min ≤ isd/2（exp1 の 5 節）。
- 報告された例の min=60 は半径 57.7 m を超え、幾何的に満たせない設定（扇形の中に条件を満たす点が無い）。
- ただし、原因の仕組みから境界を探すと、**満たせる設定でも起きる**。isd=100 のとき、min が 52.5〜57.7 m（≈0.525·isd〜isd/√3）の範囲では六角形の角の部分に有効な領域があるのに、min=55 で 81.3%、min=57.7 で 99.75% の UT がセル外に出る。セル外に出た点は min_bs_ut_dist より BS に近い（min=55 で 3252 点）。しきい値は、サンプラーが計算する面積 `apothem²·tan(π/6) − r_min²·π/6` が 0 以下になる r_min = 50·√(tan(π/6)/(π/6)) ≈ 52.50 m で、計算と実測（52.0 では外に出ず、55.0 では出る）が合う。
- 契約: `drop_uts_in_sector`、`gen_single_sector_topology(_interferers)`、`generate_uts_topology` の docstring は min_bs_ut_dist と isd の関係を何も書いていない。HexGrid の docstring は min ≤ isd/2 を要求し、満たさなければ ValueError と書く。非公開のサンプラーも同じ要求を持つ。`drop_uts_in_sector` で isd/2 < min ≤ isd/√3 が正当な入力かは**契約不明**。

結論: 事象は再現。実害は条件付き（ユーザーが min > isd/2 を指定したときだけ）。
- 正当な入力とみなす場合: 公開 API の出力（ut_loc）が、利用者に知らされないまま扇形の外に出て、最小距離にも違反する → Important 相当。
- 契約外とみなす場合: 例外を出さないだけの入力検証漏れ → Nit。
- 判定: **Nit（契約不明。契約次第で Important）**。報告の pre_existing と矛盾しない。

## 指摘 2 — `drop_uts_in_sector` は高さを渡すと min_bs_ut_dist を 3D として扱う（utils.py:1139）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| この PR は set_3gpp_scenario_parameters の min_bs_ut_dist 出力を 2D と書いた | 事象 | L1 | 正しい | 差分の utils.py:1209-1236（`Minimum 2D BS-UT distance`） |
| `drop_uts_in_sector` は高さがあると d_min ≥ \|dz\| に引き上げ、dz² を引く（3D 扱い） | 原因 | L1+L2 | 正しい | utils.py:1138-1139、1147。exp2: bs=25、ut=1.5 で 2D 最小 25.9409、3D 最小 35.0025 |
| UMa の 35 m を高さ付きで渡すと、2D の最小が √(35²−23.5²) ≈ 25.9 m に縮む | 例・数値 | L2 | 正しい | 理論値 25.937、実測 2D 最小 25.941（N=200000）。2D 距離が 35 m 未満の UT は 0.84%（標準誤差 ±0.02%）。対照（高さなし）では 2D 最小 35.0015、35 m 未満は 0% |
| 新しい文書（2D）と食い違い、利用者に知らされずに縮む | 影響 | L2 | 部分的に正しい | 2D の意味で読めば縮む。ただし `drop_uts_in_sector` 自身の docstring は「Minimum BS-UT distance」とだけ書き、bs_height/ut_height はこの距離の調整にしか使われない。つまり関数単体では 3D 扱いで一貫しており、この関数の文書に反する出力ではない |
| 到達性 | 到達性 | L1+L2 | 限定的 | ライブラリの経路（generate_uts_topology → drop_uts_in_sector）は高さを渡さない（utils.py:1537-1544、exp2 で呼び出しのソースを出力）。gen_single_sector_topology(_interferers) も同じ。起きるのは、利用者が set_3gpp の値を自分で `drop_uts_in_sector(..., bs_height, ut_height)` に渡したときだけ。その組み合わせは tutorial・テスト・docstring のどこにも無い（grep: テストは高さなしで呼ぶ） |
| pre_existing | 分類 | L1 | 部分的に正しい | 動作は HEAD~1 から変わっていない。2D/3D の文書の食い違いは、この差分が set_3gpp を「2D」と書いたことで生じた |
| 修正案（高さの項を落とす、または 3D と明記する） | 修正案 | L0 | 未証明 | 推論: 高さの項を落とすと、公開引数 bs_height/ut_height が効かなくなり、動作が変わる。3D と明記するほうが互換を保てる |

結論: 事象は再現。実害は、set_3gpp の 2D 値を高さ付きで `drop_uts_in_sector` に渡す使い方（契約不明）でだけ起きる。正当とみなせば Important 相当（最小距離が静かに縮む）、契約外とみなせば Nit。判定: **Nit（契約不明。契約次第で Important）**。

## 指摘 3 — max_bs_ut_dist が None で min がセル半径を超えると、max を責めるエラーになる（topology.py:805）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| `HexGrid(isd=50, cell_height=25)(1,5,30.0)` は「min_bs_ut_dist must not exceed max_bs_ut_dist」になる | 事象・例 | L2 | 正しい | exp34（HEAD）。半径 28.87、isd/2 = 25 |
| 原因は、min ≤ max の検査が isd/2 の検査より先に走ること | 原因 | L2 | 正しい | 対照: `max_bs_ut_dist=100` を明示すると「…half the inter-site distance」に変わる。25 < min=27 ≤ 28.87 でも half-ISD のメッセージになる |
| 書き直した docstring は half-ISD の ValueError を約束している | 影響 | L1 | 部分的に正しい | docstring（topology.py:505-508）が約束しているのは「…must not exceed half the inter-site distance, else a `ValueError` is raised」で、例外の型は ValueError のとおり。メッセージの文言は約束していない。max_bs_ut_dist の docstring は「None なら cell_radius、min より小さければ ValueError」と書いており、出たメッセージはこれと整合する |
| pre_existing | 分類 | L2 | 正しい | HEAD~1 でも同じ入力で同じメッセージ（exp34 の HEAD~1 節） |

到達性: min > cell_radius は扇形のどこでも満たせない設定。例外で止まり、回避も容易（min を下げる）。実害はメッセージがわかりにくいことだけ。判定: **Nit**。

## 指摘 4 — HexGrid.call / gen_hexgrid_topology の min/max の意味を 3D から 2D に変えた（topology.py:812）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| 以前（v2.1.0、upstream）は 3D 扱いだった | 事象 | L1 | 正しい（注記あり） | v2.1.0 の topology.py:782-788、v1.2.1（upstream TF リリースのタグ）の 727-733 は高さの差を引いて XY の範囲を出している。v2.1.0 の docstring は「Minimum distance」とだけ書き、3D と明記していない。HEAD~1（PR #31）は「3D」と明記していた |
| 以前は通った呼び出しが ValueError になる（27.0、UT 高さ 1.5） | 例 | L2 | 正しい | exp34: HEAD~1 は OK、HEAD は「…half the inter-site distance」。計算: 27² − 23.5² = 176.75 ≤ 625 |
| UMa で max=80 の 2D 半径が約 76.5 m から 80 m に広がる | 数値 | L2 | 正しい | UMa の既定 UT 高さは 1.5（1.5〜1.5）。√(80² − 23.5²) = 76.471。実測: HEAD~1 は 2D 最大 76.468、HEAD は 79.998（N=33600）。あわせて 2D 最小も 25.949 から 35.009 に変わる |
| 警告も changelog も無い | 事象 | L1 | 部分的に正しい | HexGrid.call に警告は無く、リポジトリに CHANGELOG/リリースノートのファイルも無い。PR 説明文は独立性の規則により読んでいないので未確認 |
| 影響 | 影響 | L2 | 条件付き | 新しい docstring のもとでは新しい動作が正しい（3GPP の 2D 定義に合わせる、意図した修正）。古い意味に依存した呼び出し側だけ結果が変わる。到達: tutorial（End-to-End_Example、Power_Control）は UMi で `max_bs_ut_dist=80` を使う。2D 最大は 79.545 から 80 m、既定の min では 2D 最小が 5.27 から 10 m に変わる（exp34 の umi 行） |

判定: **Nit**（意図した仕様変更。互換性と周知の問題で、バグではない）。報告と同じ。

## 指摘 5 — 同じ値を受け取る関数の docstring が 2D/3D を書いていない（utils.py:1755）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| set_3gpp と gen_hexgrid_topology は 2D と書くが、1755/1970/1486/1106 は「Minimum BS-UT distance [m]」のまま | 事象 | L1 | 正しい | grep で utils.py:1106、1486、1755、1970 を確認 |
| これらの関数は同じ値を受け取る | 到達性 | L1+L2 | 正しい | gen_single_sector_topology(_interferers) → set_3gpp → generate_uts_topology → drop_uts_in_sector（高さなし）。exp2 の対照で、高さなしでは 2D として効くことを確認 |
| drop_uts_in_sector は 3D として扱う | 原因 | L2 | 部分的に正しい | 高さを渡したときだけ（指摘 2）。ライブラリの経路では 2D |

実害なし（文書のあいまいさ）。判定: **Nit**。

## 指摘 6 — min_bs_ut_dist の既定値の説明に RMa が無い（topology.py:1156）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| gen_hexgrid_topology と set_3gpp の説明は UMi 10 m と UMa 35 m しか挙げない | 事象 | L1 | 正しい | topology.py:1155-1160、utils.py:1208-1213 |
| gen_hexgrid_topology は 'rma' を受け付け、その既定は 35 m | 事象 | L1 | 正しい | utils.py:1354-1355 |
| その値は Table 7.2-3 に由来する | 原因 | L1/L0 | 部分的に確認 | gen_hexgrid_topology の docstring 冒頭（topology.py:1130-1131）は RMa の値を Table 7.2-3 に依っていると書く。仕様書そのものは読んでいない（未証明） |
| rma では、どの値か、2D か 3D かが文書からわからない | 影響 | L1 | 部分的に正しい | 値が書かれていないのは正しい。ただし param の説明は「Minimum 2D BS-UT distance」とシナリオによらず書いているので、2D/3D の意味がわからないという部分は誤り |
| set_3gpp の同じ節も同じ欠落 | 事象 | L1 | 正しい | HEAD~1 の文も UMi/UMa だけだった（欠落自体は以前から） |

判定: **Nit**（文書の欠落。実害なし）。

## 指摘 7 — テストの書き直しで網羅性が下がった（test_topology.py:364）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| gen_hexgrid_topology の max_bs_ut_dist 経路（topology.py:1287-1288 の変換と 1350 の `.item()`）をもう誰もテストしない | 事象 | L1+L2 | 正しい | HEAD~1 のテストは `gen_hexgrid_topology(..., max_bs_ut_dist=max_dist)` を呼んでいた。HEAD では gen_hexgrid_topology を呼ぶテストは test_topology.py:369 だけで、max を渡さない（grep で、テスト全体で gen_hexgrid_topology を参照するのはこのファイルだけ） |
| UT 高さが [min, max] に広がることの検査が消えた | 事象 | L1+L2 | 正しい | HEAD~1 の `assert ut_loc[...,2].min() < 3.0`、`.max() > 21.0` が削除された。HEAD は範囲内であることだけを確かめる |
| 'rma' と calibration シナリオがパラメータ化されていない | 事象 | L1 | 正しい（ただし「消えた」のではない） | HEAD の parametrize は uma/umi だけ。HEAD~1 も uma だけだったので、網羅が下がったのではなく、もともと無い |
| これらの回帰はテストを通ってしまう | 影響 | L2 | 正しい | ミューテーション 3 種（A: gen_hexgrid_topology が max を無視、B: 1287-1288 の変換を削除、C: UT 高さを min に固定）。各変異が効くことを直接呼び出しで確認した（A: 2D 最大 283.22、B: AttributeError、C: 高さ 1.500 に固定）。test_topology.py と test_validation_consumers.py を流すと、3 種とも **130 passed**。pytest が変異版の topology.py を読み込んだことはプラグインで出力して確認した。陽性対照（最小距離を壊す変異 D）では 8 failed になり、テストの仕組み自体は回帰を検出できる |

補足: `test_compiled` の 4 件は HEAD のベースラインでも `InvalidCxxCompiler: Compiler: cl is not found` で失敗する（実行環境。MSVC が無い）。どの変異も、このテストの経路（高さ 0、max なし）には影響しないので除外した。「スイート全体」の主張は、HexGrid/gen_hexgrid_topology を参照するテストファイルが上の 2 つだけであること（grep）で補っている。

判定: **Nit**（テストの穴。利用者に見える実害は無い）。

## 指摘 8 — 新しい bib 項目 TR36873V1270 に url が無い（phy.bib:427）

| 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|
| url フィールドが無い。隣の TR38901V160100 と TR38901V1920 にはある | 事象 | L1 | 正しい | phy.bib:418-441 |
| 描画された参考文献にリンクが出ない | 影響 | L1 | 未証明（実行環境） | pybtex/sphinxcontrib-bibtex が venv に入っておらず、描画できない。推論: plain 系のスタイルは url があるときだけリンクを出す |

補足: phy.bib の 60 項目のうち url が無いのは 3 つ（HT1973、Ryan、TR36873V1270）。判定: **Nit**（見た目だけ）。

## 新しい問題 9 — isd/2 < min ≤ 約 0.525·isd では、UT はセル内に収まるが面積一様にならない（utils.py:1038）

指摘 1 と原因は同じ（サンプラーの前提 r_min2 ≤ apothem² が破られる）だが、症状が違う。指摘 1 の主張（セル外に置かれる）では捉えられていない。

- 事象（L2）: exp1b。isd=100、N=200000 ずつで、|α|（辺の法線からの角）の経験分布を、有効領域 {r ≥ r_min} の正確な CDF と比べた（KS 統計量）。
  - 対照: min=35 は D=0.0019、min=50 は D=0.0018。99% の臨界値 0.0036 未満で、一様。
  - min=51 は D=0.141、min=52 は D=0.575。臨界値の 40〜160 倍で、一様ではない。
- 原因（L1）: utils.py:1038 の area_1 = apothem²·tan(α_c) − r_min²·α_c は、r_min > apothem のとき有効領域の無い角度 [0, α_s] の負の寄与を含む。utils.py:1053-1060 の二分法は、単調でない関数を逆算する。結果として、α_s のすぐ上の角度に点が来ない。
- 到達性・契約: 指摘 1 と同じ。既定値では起きない。`drop_uts_in_sector` で min > isd/2 が正当かは契約不明。
- 判定: **Nit（契約不明。正当とみなせば、docstring の「uniformly at random」に静かに反するので Important 相当）**。指摘 1 の修正案（検査を足す）で、この入力も拒否される。

## その他の観察（指摘ではない）

- スナップショットのコミットに、リポジトリ直下の `bash.exe.stackdump` が含まれている。作業ツリーの未追跡ファイルを写したものと思われる。コードの問題ではないので扱わない。

---

## 一覧

| id | 由来 | 場所 | 事象 | 実害 | 証明 | 重要度 | 報告 |
|---|---|---|---|---|---|---|---|
| 1 | review | utils.py:1147 | 再現 | 条件付き | L3 | Nit（契約不明。契約次第で Important） | pre_existing |
| 2 | review | utils.py:1139 | 再現 | 条件付き | L2 | Nit（契約不明。契約次第で Important） | pre_existing |
| 3 | review | topology.py:805 | 再現 | なし | L2 | Nit | pre_existing |
| 4 | review | topology.py:812 | 再現 | 条件付き | L2 | Nit | nit |
| 5 | review | utils.py:1755 | 再現 | なし | L1 | Nit | nit |
| 6 | review | topology.py:1156 | 再現 | なし | L1 | Nit | nit |
| 7 | review | test_topology.py:364 | 再現 | なし | L2 | Nit | nit |
| 8 | review | phy.bib:427 | 再現 | なし | L1 | Nit | nit |
| 9 | new | utils.py:1038 | 再現 | 条件付き | L2 | Nit（契約不明。契約次第で Important） | — |

## 試したが失敗した証明

- **ミューテーションの 1 回目（空振り）**: 変異版 `src` を PYTHONPATH の先頭に置いて、リポジトリの `test/` を流した。3 種とも 130 passed になったが、プラグインで出力すると、読み込まれていたのは作業場所の `src/sionna/sys/topology.py` だった（`exp7_pytest_paths.txt`）。原因は `test/conftest.py:124-127` が `<test の親>/src` を sys.path の先頭に入れること。この結果は証拠に使っていない。`test/` を各変異版のディレクトリに写して流し直し、変異版が読み込まれたことを確かめた（`exp7_pytest_summary.txt`）。
- **`test_compiled` のベースライン**: HEAD でも `cl is not found`（MSVC が無い、実行環境）で 4 件失敗する。torch.compile の経路は確かめられなかった（どの指摘の主張にも関係しない）。
- **bib の描画（指摘 8）**: pybtex/sphinxcontrib-bibtex が入っていないので描画できなかった（実行環境）。パッケージは追加していない。
- **3GPP 仕様書の表の中身（指摘 6、および PR の引用）**: 仕様書を読んでいないので、Table 7.2-3 などの内容は未証明。

## スクリプトと出力

- `exp1_drop_uts_outside.py` → `exp1_output.txt`（指摘 1）
- `exp1b_uniformity.py` → `exp1b_output.txt`（新しい問題 9）
- `exp2_drop_uts_heights.py` → `exp2_output.txt`（指摘 2、5）
- `exp34_hexgrid_old_new.py` → `exp34_output.txt`（指摘 3、4。HEAD と HEAD~1）
- `make_mutants.py`、`exp7_mutant_effect.py` → `exp7_mutant_effect_output.txt`、`exp7_pytest_*.txt`（指摘 7）
