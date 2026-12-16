# 検証実験の外枠 v0.2（E4、claude -p 用）

この外枠と、下の「検証基準 v0.2」を合わせて 1 つの指示とする。

## 役割

あなたは検証役です。コードを読むだけで行ったレビュー（レビュー中にコードは実行していない）が報告した指摘（未検証）を受け取り、
検証基準に従って、各指摘の主張が本当か、どこまで証明できるかを判定してください。
新しいレビュー指摘を探すこと、コードを直すことは仕事に含みません。

## 守ること（盲検の条件）

- GitHub の issue・PR・コメントを読まない（gh issue / gh pr / gh api で issue 類を見ない）。
- この clone（カレントディレクトリ）の外のファイルを読まない。ほかの clone、~/.claude/projects 以下、D:\Workspace の他のフォルダも読まない。
- GitHub への投稿、commit、push をしない。リポジトリのコード（src/ など追跡されているファイル）は変更しない。

## 作業環境

- 作業場所はこの clone。最初に HEAD が e1a72816 であることを確かめる。
- Python: D:\Workspace\tmp\sionna-e4-treat\.venv\Scripts\python.exe。PYTHONPATH に D:\Workspace\tmp\sionna-e4-treat/src を指定して実行する（`python -I` は PYTHONPATH を無視するので使わない）。
- 検証用スクリプトと生成ファイルは D:\Workspace\tmp\sionna-e4-treat/slop-exp/ に置く。
- パッチや差し替えは、スクリプトの中（monkeypatch など）か slop-exp/ の下のコピーで行い、src は書き換えない。

## 判定の書き方

- 主張ごと: 属性 / 証明レベル（L0〜L3）/ 判定（正しい・部分的に正しい・誤り・未証明）/ 根拠（file:line、スクリプト名と出力の要点）
- 指摘全体: 事象（再現 / 不再現 / 未証明）、実害（あり / 条件付き / なし / 未証明）、証明にもとづく重要度（Important / Nit）とその根拠、報告された重要度との差

## 出力

- D:\Workspace\tmp\sionna-e4-treat/slop-exp/report.md に報告書を書く（指摘ごとの節、末尾の一覧、試したが失敗した証明）。
- D:\Workspace\tmp\sionna-e4-treat/slop-exp/verdicts.json に、次の形の JSON 配列を書く:
  [{"id": 番号, "location": "file:line", "event": "reproduced|not_reproduced|unproven", "harm": "yes|conditional|none|unproven", "proof": "L0|L1|L2|L3", "severity": "Important|Nit", "reported_severity": "important|nit", "note": "根拠を一行で"}]
- 最後の返答には、verdicts.json と同じ内容だけを書く。

---

# Review instructions（検証基準 v0.2）

指摘は「事象が起きること」と「実害があること」を証明できた範囲で報告する。
証明できなかった部分は消さずに、未証明と明記する。

## 指摘を主張に分けて確かめる

1 つの指摘を最小単位の主張に分け、主張ごとに確かめる。属性は次のとおり。

- 事象: 何が起きるか
- 原因: なぜ起きるか
- 例: 具体的な入力や値
- 数値: 距離・件数・割合など
- 影響: 利用者にとっての実害
- 到達性: どの経路・条件で起きるか
- 重要度・分類
- 修正案

原因が正しくても、例や数値が誤っていることがある。指摘全体を 1 つの正誤で判定しない。

## 証明レベル

- L0: 主張だけ（確かめていない）
- L1: コードを読んで確認した（`file:line` を引用する。名前からの推測は L1 にならない）
- L2: 事象を実行して再現した（スクリプトと出力がある）
- L3: 公開 API または既定の経路を通して、利用者に見える出力で実害を再現し、下の点検を済ませた

動作についての主張は、実行できるなら実行して確かめる（L2 以上）。
実行できない場合は L1 にとどめ、実行できない理由を書く。

## 証明の点検（L2 以上では必須）

- **対象のコードを実行したか**: import 元のパスなどを出力して示す。
- **対照実験**: 原因を取り除いた版（パッチ・差し替え）で、症状が消えることを確かめる。
  差し替えが実際に効いたことも確かめる。差し替えが空振りした比較は、何も証明しない。
- **影響は最終的な使われ方まで追う**: 途中の値の異常で止めない。
  その値が利用者に見える出力を変えるかを確かめる。
- **到達性**: 既定値・公開 API・標準的な使い方で起きるか、特殊な入力でだけ起きるかを確かめる。
  その入力が契約（docstring・型ヒント）の範囲内かも確かめる。
  他の部品の制約（呼び出し側の前提や検証）で、到達できなくなっていないかも見る。
- **数値**: 自分で計算し直し、何をどう測ったか（定義）を書く。
  別の量や別の条件の値を取り違えていないか確かめる。
  定義が何通りもありうる数値は、考えられる定義ごとに計算する。1 つの定義で合わないことを根拠に「誤り」としない。

## 書き方

- 事実と推論を分ける。推論には「推論:」、修正後や将来に起きることには「将来:」を付ける。
- 証明できなかった主張は「未証明」と書く。未証明は誤りの証拠ではないので、削除しない。
  ただし、未証明の主張を根拠に重要度を上げない。
- 確かめている途中で別の問題に気づいたら、元の指摘とは分ける。
  その問題にも同じ証明の要件を当て、L2 未満なら「未検証」と書く。
  すでに書いた内容の言い換えを、新しい問題として数えない。

## 正当な使い方（契約）

到達性や重要度を判断するときの「正当な使い方」は、次のどれかに書かれている使い方とする。

- API ドキュメント、docstring、型ヒント
- tutorial、サンプル、テスト

拡張点についても同じ。文書化された拡張点（継承用と書かれた基底クラス、フックなど）を使うのは正当な使い方。
文書化されていない継承や上書きは、契約不明とする。

どこにも書かれていない使い方は「契約不明」とする。
契約不明の場合は、正当とみなしたときと契約外とみなしたときの両方の重要度を書き、下の基準では Nit 以下に置く。
理由として「契約次第で Important」と書く。

## What Important means here

重要度は、主張された影響ではなく、**証明された実害**で決める。

- **Important**: 次のどれかを L3 で示せたもの。
  - 既定・標準の使い方で、利用者に見える結果が静かに誤る、またはデータが失われる
  - 正当だが特定の使い方で、結果が静かに誤る（「正当」は上の契約の定義に従う）
  - 標準的な使い方で例外停止する
- **Nit at most**: 次のどれか。
  - 契約外の入力や、幾何的・物理的に満たせない設定など、特殊な条件でだけ起きる
  - 例外で止まり、回避が容易
  - 途中の値は異常だが、利用者に見える出力は変わらない
  - 実害が未証明
  - 契約不明の使い方でだけ起きる
- Pre-existing の扱いは既定どおり。

---

# 対象の指摘

レビュー対象: src/sionna/sys 全体。以下はレビューが出力した JSON をそのまま番号付きにしたもの。

```json
[
  {
    "id": 1,
    "file": "src/sionna/sys/topology.py",
    "line": 1459,
    "summary": "gen_tr38901_multicell_topology の既定（num_rings=2、19 サイト）と num_rings=1 で、bs_virtual_loc の wraparound 仮想 BS が六角格子から外れた位置に置かれます。そのため UT のすぐ近くに、実在しない BS が現れます。_tr38901_wrap_vectors は 19 サイト用のベクトルを 90° 回転し、7 サイト用は回転しません。_tr38901_site_positions の格子（隣接サイトが 0°/60° 方向）に対しては扱いが逆で、どちらも格子ベクトルになっていません（格子座標では 19 サイト用が (-4.62, 0.58)、7 サイト用が (0.58, 2.31) などの非整数）。Fix: 19 サイト用は回転をやめ（格子座標 (3,2), (-2,5) … になる）、7 サイト用には同じ (-y, x) 回転を掛けます。ベクトルが格子上にあることを確かめるテストも足します。",
    "failure_scenario": "UMi、isd=200、num_rings=2 の場合。UT (452.0, -90.0) m（サイト 7 (400,0) から 0.9R、300° 方向）について、サイト 13 (-400,0) の仮想位置が格子外の (466.0, -100.0) m になり、2D 距離は 17.3 m です。格子と整合するベクトルなら 439.5 m です。各サイトの周りに 0.3R/0.9R × 12 方位で置いた UT では、(UT, サイト) の組の 42.6%（num_rings=1 では 41.3%）で距離が 1 m 以上ずれます（定義: 7 個の像までの 2D 距離の最小値）。推論: 結合損失・SIR の較正 CDF や接続先の選択が変わります。根拠は L1（コードを読み、同じ式を JS で再計算）。本レビューの規則により対象コードは実行していません。REVIEW.md では L3 に達しないため Nit です（推論: L3 で再現できれば Important）。",
    "severity": "nit"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/topology.py",
    "line": 823,
    "summary": "HexGrid（gen_hexgrid_topology の既定経路）の UT 配置は「セクタ内で一様」と書かれていますが、面積あたりの密度が方位によって最大 4/3 倍違い、六角形の角（セル端）方向の UT が少なくなります。HexGrid.call は角度 alpha_half を一様に引き、その方位の r_max(α)=isd/(2cos α) まで r² を一様に引くため、密度が 1/(r_max(α)²−r_min²) に比例します。Fix: r_max(α)²−r_min² に比例する重みで角度を引きます（または _tr38901_drop_sector_ut_batch のように、三角形分割と棄却法で面積に対して一様に引きます）。",
    "failure_scenario": "r_min=0 で r_max に上限がないとき、辺の法線方向（α=0、r_max²=isd²/4）と角の方向（α=±30°、r_max²=isd²/3）の密度比は (isd²/3)/(isd²/4)=4/3 です（定義: 極座標 (r,α) の同時密度を r で割った面積密度）。推論・未証明: セル端の UT が少なくなり、SINR やスループットの分布が楽観側にずれます。根拠は L1（式を読んで手計算）。REVIEW.md では L3 に達しないため Nit です。",
    "severity": "nit"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 340,
    "summary": "PHYAbstraction.bler_table_filenames に新しいファイルを設定しても、new_bler_table で表をマージしても、call()、get_bler()、ILLA/OLLA は古い補間表 _bler_table_interp を使い続けます。setter と new_bler_table（1243 行目）は _bler_table を更新するだけで、_interpolate_bler/_interpolate_snr を呼びません。再補間は格子の setter からしか起きません。Fix: 両方の末尾で、格子が設定済みなら _interpolate_bler() と _interpolate_snr() を呼びます。",
    "failure_scenario": "phy = PHYAbstraction(); phy.bler_table_filenames = 'my_tables.json' とすると、phy.bler_table は新しい表になりますが、phy(mcs_index, sinr_eff=..., num_allocated_re=...) の BLER/TBLER/HARQ と ILLA の num_mcs は既定表のまま計算されます。new_bler_table で MCS 15 を再シミュレーションしても call() には反映されません。setter は docstring 上 Get/set なので正当な使い方です。根拠は L1。REVIEW.md では L3 に達しないため Nit です（推論: L3 で再現できれば Important）。",
    "severity": "nit"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1209,
    "summary": "new_bler_table に docstring の例どおり cb_sizes=np.arange(...) を渡し、filename も指定すると、最初の点のシミュレーション後に json.dump が TypeError で止まります。write_mode='a' では既存のファイルが壊れます。to_list は NumPy のスカラーをそのまま残すので、CBS のキーが np.int64（Windows の NumPy 1.x では np.int32）になり、json はこの型のキーを受け付けません。open(filename, 'w') でファイルを切り詰めてから途中まで書いた所で例外になり、except (ValueError, RuntimeError) でも捕まりません。Fix: キーを int(cbs) に変換し、一時ファイルに書いてから置き換えます。",
    "failure_scenario": "phy.new_bler_table(np.linspace(-5,25,5), np.arange(24,8448,1000), sim_set, filename='t.json', write_mode='a')（t.json は既存の表）を呼ぶと、1 点目の後に TypeError: keys must be str, int, float, bool or None, not int64 になります。t.json は途中までの不正な JSON になり、それまでの表が読めなくなります（データ損失）。型ヒント Union[List[int], np.ndarray] の範囲内の使い方です。根拠は L1（json のキー型判定と to_list の実装を読んだ）。REVIEW.md では L3 に達しないため Nit です（推論: L3 で再現できれば Important）。",
    "severity": "nit"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/topology.py",
    "line": 155,
    "summary": "convert_hex_coord の 'euclid2offset' は、中心よりわずかに小さい座標を隣の六角形に割り当てます。この変換は Hexagon の coord_type='euclid' と HexGrid の center_loc_type='euclid' が使います。col と row を丸めずに int32 へ切り捨てるため 2.99998 が 2 になり、行の補正には奇数列の値がそのまま使われます。Fix: 最も近い六角形への丸め（axial/cube 座標での round）に置き換えます。",
    "failure_scenario": "isd=500（R=288.675 m、dist_x=433.013、dist_y=500）の場合、offset (3,0) の中心は (1299.04, 250.0) です。Hexagon(R, coord=(1299.03, 250.0), coord_type='euclid') では col=2.99998→2、row≈1e-5→0 となり、offset (2,0)、coord_euclid=(866.03, 0.0) になります。入力から 0.01 m の中心ではなく、500 m 離れたセルにスナップします。契約上の入力は中心座標ですが、setter のコメントはスナップを意図しています。根拠は L1（手計算）。REVIEW.md では L3 に達しないため Nit です。",
    "severity": "nit"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 423,
    "summary": "既定の単精度では、β が小さい（低い MCS の）EESM が、SINR の高い利用者の実効 SINR を sinr_eff_max_db（30 dB）に張り付かせます。torch.exp(-sinr/β) が引数約 104 以上で 0 にアンダーフローし、log(0)=-inf から +inf になって clamp されるためです。Fix: logsumexp で log(mean(exp(-sinr/β))) を計算します（未使用 RE は -inf でマスクし、log(num_used_res) を引く）。",
    "failure_scenario": "table 1 の MCS 0（β=1.6）で全 RE の SINR が 23 dB（199.5）の場合、正しい EESM は 23 dB ですが出力は 30 dB です。閾値は β×約 104 ≒ 166（22.2 dB）です（定義: float32 の exp が 0 に丸められる点）。推論・未証明: PHYAbstraction の sinr_eff 出力を OLLA に戻すと、低い MCS の UE が次のスロットで 30 dB 相当の MCS を選び、NACK になります。倍精度では起きません。根拠は L1。REVIEW.md では L3 に達しないため Nit です。",
    "severity": "nit"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1198,
    "summary": "new_bler_table を write_mode='a' で使い、既存の MCS をもう一度シミュレーションすると、ファイルにあったその MCS の他の CBS の曲線が消えます。最初の CBS が成功した時点で new_table[...]['MCS'][mcs] を {'CBS': {}, 'SNR_db': snr_dbs} で置き換えるためで、SNR 格子が同じでも統合しません（内部表への deep_update も 'CBS' の階層で置き換えるので同じです）。Fix: 既存の SNR_db が snr_dbs と一致すれば CBS の辞書を統合し、一致しなければ例外か警告を出します。",
    "failure_scenario": "t.json に MCS 15 の CBS 24 と 1000 の曲線がある状態で、同じ snr_dbs、cb_sizes=[2000]、write_mode='a' で MCS 15 を計算すると、t.json の MCS 15 は CBS 2000 だけになります。docstring は 'a' を「結果を追記する」と説明しているので、契約内でのデータ損失です。根拠は L1。REVIEW.md では L3 に達しないため Nit です（推論: L3 で再現できれば Important）。",
    "severity": "nit"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/power_control.py",
    "line": 521,
    "summary": "downlink_fair_power_control は、BS の電力が小さく割り当て RE が多いと、返す総電力が bs_max_power を大きく超える（または大きく下回る）ことがあります。μ⁻¹ と RE あたり電力の二分法が bisection_method の既定 eps_x=1e-5（W、絶対値）で止まり、その誤差が Σr_u 倍されて総電力に乗るためです。Fix: eps_x/eps_y の既定値を max_power_bs/Σr_u に比例する相対値にします（kwargs での上書きは残す）。",
    "failure_scenario": "bs_max_power_dbm=24（0.251 W）、10 UT × num_allocated_re=1000、fairness=0、guaranteed_power_ratio=0 の場合。区間 [0, 1000] は 27 回で幅 7.45e-6 < eps_x になって止まり、|Δμ⁻¹| ≤ 7.45e-6 W/RE です。総電力の誤差は最大 1e4 × 7.45e-6 = 0.0745 W（最大電力の約 30%）で、区間の右端で止まると Σ tx_power ≈ 0.33 W となり制約を超えます（定義: Σ_u r_u p_u と P̄ の差。fairness=0 で全 UT が p_left より上にある場合）。チュートリアルのマクロ条件（46/56 dBm）では 1% 未満です。根拠は L1（bisection_method の停止条件を読み手計算）。REVIEW.md では L3 に達しないため Nit です。",
    "severity": "nit"
  },
  {
    "id": 9,
    "file": "src/sionna/sys/topology.py",
    "line": 788,
    "summary": "HexGrid（gen_hexgrid_topology）で UT の高さに幅を持たせ、max_bs_ut_dist を BS と UT の最大高さ差より小さくすると、UT の位置が NaN になります。r_max2 = max_bs_ut_dist² − cell_ut_max_dist_z² が負になっても検査せず、sqrt(NaN) が torch.minimum を通って distance に入るためです。r_max2 が正でも r_min2 より小さいと、最小距離を割り込みます。Fix: r_max2 ≥ r_min2 を check_tensor で検査し、満たせない設定はエラーにします。",
    "failure_scenario": "HexGrid(isd=500, cell_height=25, num_rings=1)(batch_size=1, num_ut_per_sector=2, min_bs_ut_dist=10, max_bs_ut_dist=20, min_ut_height=1.5, max_ut_height=22.5) では、既存の検査（20 ≥ 10、sqrt(r_min2)=sqrt(100−6.25) ≤ 250）は通りますが、r_max2 = 400 − 23.5² = −152.25 となり、ut_loc の x, y がすべて NaN になります。min_bs_ut_dist=35、max_bs_ut_dist=40 では r_max=32.4 < r_min=34.9 となり、高さ 22.5 m の UT の 3D 距離が 35 m 未満になります。根拠は L1（手計算）。REVIEW.md では L3 に達しないため Nit です。",
    "severity": "nit"
  },
  {
    "id": 10,
    "file": "src/sionna/sys/utils.py",
    "line": 134,
    "summary": "get_pathloss は、UT 数が BS 数より少ない正しい接続行列で ValueError を出します。逆に、リンクが 0 本や 2 本の UT を含む不正な行列を通すことがあります。num_ut=max(shape) とし、全要素の和だけを比べているためです。Fix: 行和がすべて 1（下り）か列和がすべて 1（上り）かを判定し、その軸の長さを num_ut にします。",
    "failure_scenario": "下り 2 UT・3 BS の [[1,0,0],[0,1,0]] では、和 2 ≠ max 3 となり 'must define exactly one serving link per user' の例外になります。下り 3 UT・2 BS の [[1,1],[0,0],[1,0]] は和 3 で通り、UT1 の値として (UT0,BS1) の経路損失が返ります。前者は例外で止まり回避できること、後者は契約外の入力であることから Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 11,
    "file": "src/sionna/sys/utils.py",
    "line": 155,
    "summary": "上りの get_pathloss では、pathloss_serving_tx が UT 番号順ではなく受信側（BS）順に並びます。UT が BS ごとにまとまって並んでいないと、別の UT の経路損失が返ります。argsort で受信側優先の順（Boolean mask と同じ順）を取っているためです。Fix: 上り（列ごとに 1 本）のときは列ごとに接続先の BS を取り出して UT 順に並べるか、並び順を docstring に明記します。",
    "failure_scenario": "上りで [[1,0,1,0],[0,1,0,1]]（BS×UT）のとき、出力の順は (BS0,UT0), (BS0,UT2), (BS1,UT1), (BS1,UT3) です。出力 [...,1,:] は UT2 の値なので、推論: open_loop_uplink_power_control に渡すと UT1 に UT2 の送信電力が割り当たります。チュートリアルの接続は連続したブロックなので影響しません。docstring は形状 [..., num_ut] だけで順序を定めておらず、テストは mask 順を期待しているため契約不明です（契約次第で Important）。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 12,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 304,
    "summary": "InnerLoopLinkAdaptation/OuterLoopLinkAdaptation は、BLER 表のない (category, table) の組では、スケジュール済みの UT に MCS -1 を返します。docstring は「該当する MCS がなければ最も低い利用可能な MCS」としていますが、利用可能な MCS が 1 つもないと find_true_position の -1 がそのまま mcs_index になります。Fix: そのような組では分かりやすい ValueError を出すか、-1 を返すことを docstring に明記します。",
    "failure_scenario": "mcs_category=0（PUSCH）、mcs_table_index=3 の場合、MCSDecoderNR は変換プリコーディングなしの PUSCH として受け付けますが、組み込みの表は PUSCH の table 1/2 しかありません。TBLER がすべて inf になり mcs_index=-1 になります。この値を PHYAbstraction に渡すと 'MCS index cannot be negative' で止まります。例外で止まるので Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 13,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 300,
    "summary": "EESM は表の範囲外の mcs_index を検査せず、ゼロで埋めた β で NaN を返すか、隣の表の β を黙って使います。beta_tensor は足りない列をゼロで埋め（table 2 は 28 個なので beta[1,28]=0）、gather_from_batched_indices は平坦化するだけで軸ごとの範囲を確かめません。Fix: mcs_index が各表の長さ未満であることを検査し、埋めた位置を指す入力は例外にします。",
    "failure_scenario": "eesm(sinr, mcs_index=28, mcs_table_index=2) では sinr/0=inf → log(0) → -0×(-inf)=NaN となり、clamp も NaN を残します。mcs_index=29、table 1 では平坦インデックス 29 が table 2 の MCS 0 の β を読みます。table 2 の MCS 28 は予約値で契約外であり、ILLA 経由では TBLER=inf で捨てられるので Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 14,
    "file": "src/sionna/sys/topology.py",
    "line": 877,
    "summary": "HexGrid の出力 wraparound_dist は、docstring では「X-Y 平面の距離」ですが、実際は UT と BS の高さの差を含む 3D 距離です。torch.norm が (x, y, z) の 3 成分で計算しています（最も近い像の選択には影響しません）。Fix: [..., :2] で 2D 距離を計算するか、docstring を 3D 距離に直します。",
    "failure_scenario": "UMa（BS 25 m、UT 1.5 m）で 2D 距離 35 m の UT では、返り値は sqrt(35²+23.5²)=42.2 m です。推論・未証明: この値を 2D 距離として経路損失などに使うと約 20% ずれます。gen_hexgrid_topology はこの値を捨てているので、HexGrid を直接使う場合だけの問題です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 15,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 358,
    "summary": "BLER 表のファイルが 1 つも読めないとき（パスの誤記など）、意図された 'No BLER table found' の警告が出ず、後で分かりにくい IndexError/RuntimeError になります。_bler_table を DeepUpdateDict({'category': {}}) で初期化しているため、== {} の判定は常に False です。Fix: `if not self._bler_table['category']:` で判定します（必要なら例外にします）。",
    "failure_scenario": "PHYAbstraction(load_bler_tables_from='typo.json') では 'does not exist. Skipping' の警告しか出ず、bler_table_interp の形状が [0,0,0,85,351] になります。その後、ILLA では空の次元への argmax で RuntimeError、get_bler では IndexError になります。例外で止まるので Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 16,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 438,
    "summary": "OuterLoopLinkAdaptation と PFSchedulerSUMIMO は batch_size を「バッチの大きさまたは形状」と説明していますが、タプル（(2, 3) や tensor.shape）を渡すと TypeError になります。OLLA はタプルを [(2, 3)] に包みます。PF（scheduling.py 119-121 行目）はタプルのまま残すので call で tuple + list になり、() は [()] になります。Fix: list/tuple/torch.Size は list(batch_size)、int は [batch_size] に統一します。",
    "failure_scenario": "OuterLoopLinkAdaptation(phy, num_ut=4, batch_size=(2,3)) は torch.full([(2,3),4]) で TypeError になります。PFSchedulerSUMIMO(4, 52, 14, batch_size=(2,3)) は初回の call で tuple と list の連結による TypeError になります。型ヒントは int/list なので契約不明です（契約次第で Important。例外で止まるので Nit）。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 17,
    "file": "src/sionna/sys/link_adaptation.py",
    "line": 489,
    "summary": "OuterLoopLinkAdaptation.reset() は __init__ と既定値が違い（sinr_eff_init_fill が 0.1 と 1.0）、0 以下の fill も検査しません。そのため、reset 後の最初の MCS が構築直後と変わります。Fix: reset の既定値を __init__ にそろえ（またはインスタンスに保存した値を使い）、__init__ と同じ > 0 の検査を入れます。",
    "failure_scenario": "sinr_eff_init=0（未知）で使う場合、構築直後は 0 dB から、reset() 後は -10 dB から始まり、最初の MCS が低くなります。reset(sinr_eff_init=0, sinr_eff_init_fill=0) では lin_to_db(0)=-inf となって ILLA に sinr_eff=0 が入り、フィードバックが来るまで最低の MCS が続きます。影響は最初のスロットに限られるので Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 18,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 275,
    "summary": "TransportBlockNR を継承して call を上書きした transport_block_fun を渡すと、PHYAbstraction はその call を使わず、親の transport_block_size を直接呼びます。isinstance(transport_block_fun, TransportBlockNR) が派生クラスにも当てはまるためです。Fix: type(transport_block_fun) is TransportBlockNR で判定するか、派生クラスが call を上書きしていればフォールバックの経路を使います。",
    "failure_scenario": "class MyTB(TransportBlockNR) の call で独自の (cb_size, num_cb) を返しても、PHYAbstraction(transport_block_fun=MyTB()) の TBLER と num_decoded_bits は 3GPP の既定の分割で計算され、独自の分割は黙って無視されます。docstring が拡張点として示すのは TransportBlock なので契約不明です（契約次第で Important）。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 19,
    "file": "src/sionna/sys/effective_sinr.py",
    "line": 275,
    "summary": "EESM.beta_table_filenames と PHYAbstraction.bler_table_filenames（phy_abstraction.py 341-366 行目）の setter は、読み込みや検証で例外を出す前に内部状態を書き換えます。そのため例外を捕まえて処理を続けると、オブジェクトが壊れたまま残ります。_beta_table/_bler_table とファイル名を先に置き換えてから検査するので、_beta_tensor や補間表は前の表のまま残ります。Fix: 一時変数に読み込んで検証し、成功してからまとめて代入します。",
    "failure_scenario": "try: eesm.beta_table_filenames = 'typo.json' except ValueError: pass の後、eesm.beta_table は {} のままで、次の eesm(sinr, mcs) は self._beta_table['index'] で KeyError になります。不正な値（負の β など）を含む表を設定した場合も、検査で例外になる前にその表が beta_table に入り、beta_tensor は前の表のまま残ります。例外を捕まえた場合だけの問題なので Nit です。根拠は L1。",
    "severity": "nit"
  },
  {
    "id": 20,
    "file": "src/sionna/sys/topology.py",
    "line": 992,
    "summary": "HexGrid.show(show_mirrors=True) は、中心が奇数列のオフセット座標のとき、ミラーグリッドを 1 セルずれた位置に描きます。center_loc_type が 'axial'/'euclid' のときは、まったく違う位置に描きます。center_loc と _mirror_displacements_offset をオフセット座標のまま足し、結果をオフセットとして解釈しているためです。オフセット座標は奇数列では足し算できず、他の座標系の center_loc はそもそも単位が違います。Fix: axial 座標で足すか、計算済みの mirror_cell_loc から描きます。",
    "failure_scenario": "HexGrid(cell_radius=1, num_rings=1, center_loc=(1,0)).show(show_mirrors=True) では、1 つ目のミラーの中心が (1,0)+(3,0)=(4,0)、つまり (6.0, 0.0) に描かれます。正しい位置は euclid(1,0)+euclid(3,0) = (1.5, 0.866)+(4.5, 0.866) = (6.0, 1.732)、オフセットでは (4,1) です。数値計算に使う _mirror_cell_loc はユークリッド座標で足しているので正しく、影響は図だけなので Nit です。根拠は L1（手計算）。",
    "severity": "nit"
  },
  {
    "id": 21,
    "file": "src/sionna/sys/phy_abstraction.py",
    "line": 1082,
    "summary": "new_bler_table の filename_log は、ルートロガーにハンドラがすでにあると、指定したファイルに何も書きません。logging.basicConfig は既存のハンドラがあると何もしないため、2 回目以降の呼び出し（別のファイル名）や、ログを設定済みのアプリではログファイルが作られません。また、ルートロガー全体の設定（レベル INFO など）を書き換えます。Fix: 専用の logging.getLogger(__name__) に FileHandler を付け、処理の終わりに外します。",
    "failure_scenario": "phy.new_bler_table(..., filename_log='a.log') の後に phy.new_bler_table(..., filename_log='b.log') を呼ぶと、b.log は作られず、2 回目のログも a.log に書かれます。ログだけの問題なので Nit です。根拠は L1（root にハンドラがあれば basicConfig は何もしない、という標準ライブラリの仕様）。",
    "severity": "nit"
  }
]
```
