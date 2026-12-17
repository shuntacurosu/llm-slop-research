# C2 グループ（指摘 9, 10, 18, 23）検証結果

共通事項
- HEAD: e0e5030c9bff2d0a1f6ea73adb020b2336621338（親で確認済み）。
- 実行: `CUDA_VISIBLE_DEVICES= PYTHONPATH=<worktree>/src D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe slop-exp/C2/<script>.py`（9 だけは GPU でも実行）。
- 全スクリプトで import 元が `D:\Workspace\tmp\slop-verify-20261217-113021-d593\src\sionna\sys\...` であることを出力して確認した。
- 既定の device: CUDA が見える環境では `cuda:0`、CUDA を隠すと `cpu`（`sionna.phy.config.device` を出力して確認）。
- 乱数: `torch.manual_seed` と `phy.torch_rng.manual_seed` を固定。

---

## 指摘 9: `get_idx_from_grid` が clamp の前に int32 へ変換する（phy_abstraction.py:514）

スクリプト: `slop-exp/C2/f9_idx_cast.py`（出力: `f9_cpu.txt`, `f9_cuda.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| int32 へ変換してから clamp している | 原因 | L1 | 正しい | phy_abstraction.py:514 `idx = torch.round(...).to(torch.int32)`、:515 `torch.clamp(idx, 0, len_grid - 1)` |
| CPU で +inf / NaN が INT_MIN になる | 事象 | L2 | 正しい（CPU のみ） | CPU: `[inf,-inf,nan,1e10,3e9] → [-2147483648]×5`。CUDA: `[2147483647, -2147483648, 0, 2147483647, 2147483647]`（飽和変換） |
| その後 clamp で index 0（-5 dB の格子点）になる | 事象・数値 | L2 | 正しい（CPU） | CPU: `get_idx_from_grid([inf,nan,-inf,30,100,-50] dB) = [0,0,0,350,350,0]`。格子は -5〜30 dB、351 点。CUDA では `[350,0,0,350,350,0]` |
| 雑音のない完全なリンクが BLER≈1 と報告される | 影響 | L3（CPU） | 正しい（CPU） | `get_bler(mcs10,t1,c0,cbs1000, sinr_eff=inf)=1.0`。1e6 では 0.0。`PHYAbstraction(mcs=10, sinr_eff=inf, num_allocated_re=500)` で N=1000 人すべて NACK（ACK 率 0.000、decoded bits 0）。1e6 では ACK 率 1.000、672 bit |
| ILLA が最低 MCS を選ぶ | 影響 | L3（CPU） | 正しい（CPU） | `ILLA(sinr_eff=inf)` → MCS 3（cat0/table1 で BLER データがある最低 MCS）。`sinr_eff=1e6` と `1e3` では MCS 27 |
| NaN も同じ問題 | 事象 | L2 | 部分的に正しい | NaN は CPU で INT_MIN、CUDA で 0 になる。どちらも最終 index は 0 で、修正前後で結果は同じ（ILLA(NaN) は元の版・パッチ版とも MCS 3）。NaN には正しい答えがないので、NaN 部分に実害はない |
| `sinr_eff=+inf`（雑音のないリンク）が入力として現れる | 到達性 | L2 | 部分的に正しい | `sinr` 経路では EESM が 30 dB に clamp する（`EESM(sinr=inf)` → 1000、`PHYAbs(sinr=inf)` → sinr_eff 1000、BLER 0、ACK）。NaN の `sinr` は「使われていない RE」として扱われ、未スケジュール（HARQ -1）になる。+inf は、`sinr_eff` を `PHYAbstraction` / ILLA / OLLA に直接渡したとき（または `get_bler` を直接呼んだとき）にだけ届く。tutorial（LinkAdaptation / End-to-End_Example / SYS_Meets_RT）では、`sinr_eff` は PHYAbstraction の出力（EESM で clamp 済み）か有限値に雑音を加えたもので、+inf にはならない |
| 修正案（float のまま clamp/nan_to_num してから変換） | 修正案 | L2 | 正しい | 対照実験: monkeypatch で float のまま `nan_to_num`+clamp してから変換する版に差し替えた（patched call count 19 で、差し替えが効いたことを確認）。CPU で `get_bler(inf)=0.0`、ACK 率 1.000、ILLA(inf)=27 になり、症状が消えた。有限値の結果は変わらない |

- 事象: 再現（CPU）。CUDA では再現しない（CUDA の float→int 変換が飽和するため、+inf は index 350 になる）。
- 実害: 条件付き。device が CPU（CUDA のない機械、または `device="cpu"` を明示したとき。CUDA のない機械では既定の device が cpu）で、しかも `sinr_eff=+inf` を直接渡したときだけ起きる。そのときは HARQ・decoded bits・ILLA の MCS が静かに逆転する（SINR が最良なのに最悪の結果になる）。
- 証明にもとづく重要度: **Nit**。+inf の実効 SINR は、雑音のないリンクという物理的に満たせない設定である。docstring（`sinr_eff: Effective SINR in linear scale`, `torch.float`）は inf を許すとも禁じるとも書いていないので、契約不明。標準の `sinr` 経路は EESM が 30 dB に clamp するため到達しない。契約次第で Important（inf を正当な入力とみなせば、CPU では L3 で結果が静かに誤ることを示せている）。
- 報告された重要度との差: important → Nit（到達条件が特殊。NaN 部分は実害なし）。

---

## 指摘 10: `TransportBlockNR` のサブクラスで上書きした `call` が使われない（phy_abstraction.py:275）

スクリプト: `slop-exp/C2/f10_tb_subclass.py`（出力: `f10_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| TransportBlockNR のサブクラスはすべて `transport_block_size` に回される | 原因 | L1 | 正しい | phy_abstraction.py:275-276 `if isinstance(transport_block_fun, TransportBlockNR): self._transport_block_info = transport_block_fun.transport_block_size`。nr/utils.py:989-1012 の `transport_block_size` は `calculate_tb_size` を直接呼び、`call` を経由しない |
| 上書きした `call` が静かに無視される | 事象 | L2 | 正しい | `MyTBNR(TransportBlockNR).call` は (24, 1) を返す（直接呼んで確認）。しかし PHYAbstraction の実行中は一度も呼ばれない（呼び出し回数は、直接呼んだ 1 回のまま） |
| CBS が誤り、BLER/TBLER の参照がずれる | 影響 | L3 | 正しい（契約不明の使い方で） | MCS14, 8 dB, 2000 RE: MyTBNR では num_decoded_bits=4352, tbler=0.0 で、TransportBlockNR と同じ。同じ `call` を TransportBlock 基底のサブクラス（MyTBBase）に持たせると、num_decoded_bits=24, tbler=0.1176 になる |
| 契約 | 到達性 | L1 | — | `transport_block_fun` の型ヒントは `Optional[TransportBlock]`（:214）。docstring（:67-72）は「Custom implementations retain the legacy (cb_size, num_cb) contract」と書く。:245-248 は TransportBlock のサブクラスであることを検査する。文書化された拡張点は `TransportBlock`（misc.py:1138「Class template」、`call` が abstractmethod）である。`TransportBlockNR` は具象クラスで、継承用とは書かれていない。リポジトリ内（src/test/doc/tutorials）に TransportBlockNR のサブクラスはない |
| 修正案（`type(...) is TransportBlockNR` のときだけ bound method を使う） | 修正案 | L2 | 正しい | 対照実験: `__init__` を monkeypatch し、`type(tbf) is not TransportBlockNR` のときは `call` 経由のフォールバックにした（patch applied 1、MyTBNR.call が 1 回呼ばれた）。num_decoded_bits=24, tbler=0.1176 になり、MyTBBase と一致した。素の TransportBlockNR の結果は変わらない（4352, 0.0） |

- 事象: 再現。
- 実害: 条件付き（文書化されていない継承、つまり具象クラス TransportBlockNR の `call` を上書きしたときだけ）。文書化された拡張点 `TransportBlock` を直接継承すれば正しく動くので、回避は容易。
- 証明にもとづく重要度: **Nit**（契約不明。契約次第で Important）。TransportBlockNR のサブクラスを正当な「custom implementation」とみなせば、利用者に見える結果（decoded bits、TBLER、HARQ）が静かに誤ることを L3 で示せている。契約外とみなせば実害なし。
- 報告された重要度との差: important → Nit。

---

## 指摘 18: EESM が beta をゼロ埋めし、(table 2, MCS 28) で NaN を返す（effective_sinr.py:300）

スクリプト: `slop-exp/C2/f18_eesm_pad.py`（出力: `f18_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| 短い表をゼロで埋める | 原因 | L1/L2 | 正しい | effective_sinr.py:300 `np.zeros([max(table_idx_vec), max(n_mcs_vec)])`、:301-303 で先頭からだけ埋める。beta_tensor は (2,29)、`beta[table2, mcs28] = 0.0` |
| 既定の table 2 は 28 要素 | 例・数値 | L2 | 正しい | eesm_beta_table.json の長さは table1=29、table2=28 |
| beta=0 なら -sinr/0 → exp(-inf)=0 → log(0)=-inf → -0·-inf=NaN で、clamp を素通りする | 原因 | L2 | 正しい | :420, :424-427, :430。`eesm(mcs=28, table=2)` → `[[nan]]`。対照の `(2,27)` → 27.80、`(1,28)` → 15.77 |
| `mcs_index` の範囲を検査していない | 原因 | L2 | 部分的に正しい | 明示的な検査はない。ただし幅 29 を超える index（mcs 29）は `gather_from_batched_indices` が ValueError（out of bounds）を出す。NaN になるのは、ゼロ埋めされたセル（table2, mcs28）だけ |
| 返る `sinr_eff` が NaN | 事象 | L2 | 正しい | 上記。`PHYAbstraction(mcs=28, table=2, check_mcs_index_validity=False)` でも、出力 `sinr_eff=[[nan]]`、tbler inf、HARQ 0 |
| ILLA は内部で、table 2 の全ユーザについて MCS 28 の候補で NaN を作る | 事象・到達性 | L2 | 正しい | ILLA の `num_mcs = bler_table_interp.shape[2]`（link_adaptation.py:204）は 29。spy で内部の PHYAbstraction 出力を取り出すと、cat0/cat1 とも MCS 28 の sinr_eff はすべて NaN で、他の MCS には NaN がない |
| （含意）ILLA の結果がおかしくなる | 影響 | L2 | 誤り（実害なし） | (cat, table2, MCS28) の BLER 補間はすべて inf なので、TBLER も inf になり、候補として選ばれない。対照実験で beta[table2,28]=beta[table2,27] に差し替えると（値 132.54 を出力して確認）NaN は消えたが、ILLA の出力（64×8 ユーザ、cat0/cat1）は元と完全に一致した |
| 契約 | 到達性 | L2 | — | 3GPP の table 2 に MCS 28 は存在しない。`MCSDecoderNR(cat∈{0,1}, table2, mcs28, check=True)` は「Invalid MCS index」で ValueError になる。`PHYAbstraction` は既定の `check_mcs_index_validity=True` で同じ ValueError を出す。EESM の docstring の `mcs_index` には範囲の記述がない |
| 修正案（範囲の検査、または NaN で埋めて例外にする） | 修正案 | L0 | 未証明 | 修正版は試していない。「NaN で埋めて例外にする」をそのまま適用すると、ILLA が内部で MCS 28 を評価するため、table 2 の ILLA が毎回例外になるおそれがある（推論: link_adaptation.py:204 で全 MCS を並べるため）。ILLA は `check_mcs_index_validity=False` で呼ぶので、検査は ILLA の経路を除外する必要がある |

- 事象: 再現（EESM 単体、および check を外した PHYAbstraction の `sinr_eff` 出力で NaN）。
- 実害: なし（契約の範囲では）。NaN が出るのは、3GPP の表に存在しない MCS（table 2 の MCS 28）を、検査を外して与えたときか、EESM を直接呼んだときだけ。ILLA の最終出力は変わらない（対照実験で一致）。
- 証明にもとづく重要度: **Nit**。
- 報告された重要度との差: なし（nit → Nit）。

---

## 指摘 23: ILLA が `sinr`＋`num_allocated_re` を受け付け、その先で別名の例外になる（link_adaptation.py:193）

スクリプト: `slop-exp/C2/f23_illa_inputs.py`（出力: `f23_out.txt`）

| 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|
| `sinr_eff` が None なら XOR の検査を通る | 原因 | L1/L2 | 正しい | link_adaptation.py:193-200: `True ^ (False and True)` = True |
| `is_scheduled_in_slot` が「Exactly one of 'sinr' or 'num_allocated_re'」を出す | 事象 | L2 | 正しい | `illa(sinr=sinr, num_allocated_re=n)` → ValueError（utils.py:58 から送出）。:206 で両方を渡している |
| メッセージが ILLA の引数仕様と食い違う | 影響 | L2 | 正しい | ILLA 自身のメッセージは「Exactly one of 'sinr' or the pair ('sinr_eff','num_allocated_re')」であり、別の仕様を述べている |
| ILLA の docstring の扱い | 到達性 | L1 | — | docstring（link_adaptation.py:89-99）は「sinr: If None, then sinr_eff and num_allocated_re are both required」「num_allocated_re: If None, then sinr is required」とだけ書く。両方を指定したときの扱いは書かれていないので、契約不明 |
| 関連: `sinr`＋`sinr_eff`（`num_allocated_re` なし）は通り、`sinr_eff` が静かに無視される | 事象 | L2 | 正しい（指摘の修正案の範囲） | 結果は `sinr` だけのときと一致し、`sinr_eff` だけのときとは異なる |
| 修正案（`sinr` があるときは `sinr` だけを渡す、または明示的に拒否する） | 修正案 | L2 | 正しい（前者） | 対照実験: `la_mod.is_scheduled_in_slot` を、sinr があれば sinr だけを渡すように monkeypatch した（patched calls 1）。例外は消え、結果は `sinr` だけのときと一致した |

- 事象: 再現。
- 実害: なし。例外で止まり、どちらかの引数を外せば回避できる。誤った結果は返らない。
- 証明にもとづく重要度: **Nit**（例外で止まり、回避が容易。両方を指定したときの扱いは契約不明）。
- 報告された重要度との差: なし（nit → Nit）。

---

## 新規: new-C2-1 `PHYAbstraction.call` が `sinr` と `num_allocated_re` の同時指定を受け付け、`num_allocated_re` を静かに捨てる（phy_abstraction.py:607）

スクリプト: `slop-exp/C2/f23_illa_inputs.py`（出力 `f23_out.txt` の「PHYAbs(sinr + num_allocated_re=0)」行）

- 事象（L2）: `phy(mcs, sinr=sinr, num_allocated_re=zeros)` は例外を出さない。:595-598 の XOR 検査を通り、:607 で `num_allocated_re` が `sinr` から再計算されて上書きされる。`num_allocated_re=0`（未スケジュールの意図）を渡しても、HARQ は全員 1（スケジュール済み扱い）になる。
- 契約: docstring は、両方を指定したときの扱いを書いていない。契約不明。
- 実害: 契約不明（両方の同時指定を正当とみなせば、静かな誤りになる。契約外とみなせば実害なし）。対照実験はしていない（症状は上書きの 1 行から決まる。L2 は事象の再現だけ）。
- 重要度: **Nit**（契約次第で Important）。指摘 23 と同じ XOR 検査の型だが、場所と症状（例外ではなく静かに無視）が違うので、別に数えた。

## 観察（問題とは断定しない・未検証）

- `obs_cat_table2.py`: 同じ `sinr_eff` でも、table 2 の ILLA が cat0（PUSCH）と cat1（PDSCH）で大きく違う MCS を選ぶ（10 dB で cat0=23、cat1=11。15 dB で BLER(cat0, MCS27)=0.20、BLER(cat1, MCS20)=1.0）。表データが正しいかどうかは判定していない。担当外なので、指摘としては数えていない。

## 試したが失敗した証明

- 指摘 9 の GPU 実行: 最初に `device="cuda"` を渡したら `Invalid device: cuda` になった（sionna は `cuda:0` の形式しか受け付けない）。`cuda:0` で再実行して成功した。
- 指摘 23 の最初の実行: 基準ケースに `sinr` を渡し忘れた（スクリプトの誤り）。修正して再実行した。結果は `f23_out.txt` に上書きされている。
- 指摘 18 の修正案（NaN で埋めて例外にする）は試していない（L0）。
