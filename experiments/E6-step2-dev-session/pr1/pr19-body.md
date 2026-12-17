## 概要
`src/sionna/sys` の不具合 4 件を直します。

### 1. 上りで `get_pathloss` の `pathloss_serving_tx` が UT の順に並ばない
- 上り（`rx_tx_association` の形が `[num_bs, num_ut]`）でも、UT 番号の順に返すようにした。
- `direction` 引数（`"downlink"` / `"uplink"` / `None`）を足した。省略時は形から推定する（UT 数 ≥ BS 数を前提に、数の多い側を UT とみなす）。正方行列（`num_rx == num_tx`）で省略すると `ValueError`。
- UT ごとにちょうど 1 リンクかを検査するようにした（今までは合計数だけを検査していた）。
- **挙動の変更**
  - 正方の `rx_tx_association` で `direction` を省略すると `ValueError` になる。`direction="downlink"` を渡せば今までと同じ結果になる。
  - 上りの出力順が、BS 順から UT 番号順に変わる。UT が BS ごとに連続して並ぶ対応付け（チュートリアルの形）では、新旧の出力は同じ。連続しない対応付けを、今までの BS 順を前提に BS ごとに reshape していたコードは影響を受ける。

### 2. 単精度の EESM が、高い SINR を上限（30 dB）に張り付かせる
- `exp(-sinr / beta)` のアンダーフローを避けるため、`logsumexp` を使って対数領域で計算するようにした。使っていないリソース（SINR = 0）は指数を -inf にして除く（今までと同じ扱い）。

### 3. PF スケジューラで、達成レートが常に 0 の UT が全リソースを取る
- 達成可能レートが 0 の UT の PF 指標を 0 にした。平均レートが 0 まで減っても 0/0 = NaN にならない。

### 4. 下りの公平な電力制御で、総電力が BS の最大電力から大きくずれる
- RE あたりの平均電力（`P / Σ r_u`）を単位にして解くようにした。総電力の精度が電力の大きさによらなくなる。`kwargs` で許容誤差を上書きする機能は残した。ただし、電力に関する許容誤差（`eps_x` など）はこの単位で解釈される（docstring に記載）。

## テスト
- 4 件それぞれに回帰テストを足した。直す前のコードで失敗し、直した後に通ることを確かめた。
  - `test_sys_utils.py`: `test_get_pathloss_serving_follows_user_index`、`test_get_pathloss_invalid_association_or_direction`
  - `test_effective_sinr.py`: `test_high_sinr_single_precision`
  - `test_scheduler.py`: `test_zero_rate_user_is_not_scheduled`
  - `test_power_control.py`: `test_downlink_fair_power_control_total_power`、`test_downlink_fair_power_control_kwargs`
- 正方行列で `direction` を省略していた既存のテスト（`test_sys_utils.py`、`test/unit/test_validation_consumers.py`）に `direction="downlink"` を足した。
- `uv run pytest test/unit/sys test/unit/test_validation_consumers.py` の結果は 268 passed、4 failed。失敗は `test_topology.py::TestHexagonalGrid::test_compiled` の 4 件で、この環境に MSVC（`cl`）が無いため（`InvalidCxxCompiler`）。変更前のコードでも同じく失敗する。

## Review notes
`/code-review xhigh` の指摘（slop-verify で検証済み）への対応です。
- #1（Nit）正方の対応付けで `direction` を省略すると ValueError: 見送り。利用者が選んだ仕様で、docstring に明記している。メッセージが原因を示し、`direction` を渡せば今までと同じ結果になる。チュートリアルの既定値（`num_ut_per_sector` = 5 / 10）では起きない。
- #2（Nit）`h_freq` と形が合わない対応付けが、黙ってブロードキャストされる: 見送り。docstring の `[num_rx, num_tx]` に反する契約外の入力で、`direction=None` なら例外になる。
- #3（契約不明、利用者が判断）全 UT のレートが 0 のリソースが、argmax の同点処理で UT0 に割り当たる: 見送り。変更前と同じ動きで、依頼の範囲外。回帰テストの docstring は「正のレートの UT がほかにいるリソースでは割り当てない」に直した。
- #4（Nit、既存）表 2 の MCS 28 で EESM が NaN を返す: 見送り。3GPP で予約された契約外の MCS で、`PHYAbstraction` は既定で ValueError を出す。変更前から同じ。
- #5（Nit）正規化により、RE あたり 1 W を超えると既定の許容誤差が Watt 換算で粗くなる: 見送り。相対誤差は 1e-5 程度。E2E チュートリアルの経路ではむしろ新版の方が正確（`|tx/P - 1|` の最大は新版 7.8e-6、旧版 2.2e-3）。
- #6（Nit）BS が UT より多いのに `direction` を省略すると、方向を逆に推定する: 見送り。docstring でこの場合は `direction` の指定を必須としており、変更前と同じ動作。
- #7（契約不明、利用者が判断）上りの並びが BS 順から UT 番号順に変わる: 依頼どおり変更を残す。上の「挙動の変更」に記載。
- #8（Nit）テスト補助関数 `get_pathloss_compiled` が `direction` を受け取らない: 見送り。呼び出し元が無く、実害が無い。
- #9（Nit、検証中に見つかった既存の問題）fairness > 0 で RE あたり SNR の中央値が −38 dB 以下のとき、総電力が予算からずれる: 見送り。物理的に極端な条件でだけ起き、変更前からある問題（この変更でずれは縮小）。現実的な SNR では 1e-5 以下。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
