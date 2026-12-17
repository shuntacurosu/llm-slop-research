# 検証報告書: src/sionna/sys（コミット e1a72816）指摘 #11

- 確認: `git rev-parse HEAD` = e1a72816bfef90e5b9e9f3cf57dd7596ea9bbf14
- 実行環境: torch 2.14.1+cu130、CUDA 利用可（cuda:0）、Windows 11。`sionna.phy.config.precision` の既定値は `single`、device は `cuda:0`
- import 元: すべてのスクリプトで `scheduling module: D:\Workspace\tmp\slop-verify-20261217-183928-b53d\src\sionna\sys\scheduling.py` と出力され、この作業場所のコードが実行されたことを確認した
- スクリプトと出力: `slop-exp/exp1_decay.py`、`exp2_api.py`、`exp3_beta_sweep.py`（出力 `exp3_output.txt`）、`exp4_misc.py`（`exp4_output.txt`）、`exp5_fix_nan_to_num.py`（`exp5_output.txt`）
- 乱数: 他の UT の達成可能レートは `torch.manual_seed(1234)` で固定した一様乱数。UT0 の平均レートの減衰は他の UT の乱数に依存しないので、NaN が出るかどうかと出るスロットは決定的に決まる（モンテカルロの比較は使っていない）

---

## 指摘 #11 — `src/sionna/sys/scheduling.py:231`（PF 指標の 0/0 = NaN）

### 対象のコード（L1）

- `scheduling.py:219`: `rate_achieved_past_new = beta * self._rate_achieved_past + (1 - beta) * rate_last_slot`
- `scheduling.py:138`: 平均レートの初期値は `torch.ones`
- `scheduling.py:231`: `pf_metric = rate_achievable_curr_slot / rate_achieved_past`（分母の下限処理なし）
- `scheduling.py:241`: `scheduled_ut = torch.argmax(self._pf_metric, dim=-1)`（NaN の除去なし）
- `scheduling.py:57, 130, 170, 175`: β の契約は「(0,1) の範囲内」。`0.0 < beta < 1.0` だけを検証している

### 主張ごとの判定

| # | 主張 | 属性 | 証明 | 判定 | 根拠 |
|---|---|---|---|---|---|
| C1 | 達成レートが常に 0 の UT の平均レート `_rate_achieved_past` は、毎スロット β 倍に減る | 事象 | L2 | 正しい | `scheduling.py:219`。exp1: float32・β=0.98 で T=0.98^t と同じく減衰し、4324 スロット目で非正規化数の範囲に入る（解析値 4323.0） |
| C2 | float32 では約 5,000 スロットで**ちょうど 0** になる | 事象・数値 | L3 | **誤り**（既定の浮動小数点環境）。FTZ 有効時は 0 になるが、時期は 4324 スロット | exp1・exp2・exp3: CPU eager、CUDA eager、CUDA `torch.compile` のどれでも、T0 は `3.5032e-44`（最小の非正規化数 2^-149 のちょうど 25 倍）で止まり、6000 スロット（exp1 は 20000 スロット）まで 0 にならない。理由: 非正規化数の範囲では T=k·2^-149 の更新が k←round(0.98·k) になり、k≤25 で round(0.98k)=k となって動かない（k=25 のとき 25×0.98000002=24.5000005 → 25）。`torch.set_flush_denormal(True)` のときだけ 4324 スロット目で 0 になる（exp1・exp2） |
| C3 | 平均レートが 0 になると PF 指標が 0/0 = NaN になる | 原因 | L2 | 正しい（0 に届く条件のもとで） | exp3（β≤0.5）と exp2（FTZ）で、`pf_metric` に NaN が初めて出るスロットは T0==0 になるスロットと一致する（例: float32・β=0.5 で 150） |
| C4 | `torch.argmax` は NaN を最大として扱う | 原因 | L2 | 正しい | exp4 (a): CPU と CUDA の両方で `argmax([[1,nan,2,inf],[inf,0,nan,5]]) = [1,2]`。inf より NaN が選ばれる |
| C5 | その UT が全 RE を取り、他のユーザーが飢餓状態になる | 影響 | L3 | 正しい（β≤0.5 のとき、または FTZ のとき）。β=0.98 の既定環境では起きない | exp3（公開 API `PFSchedulerSUMIMO.__call__`、チュートリアルと同じく `rate_last_slot` = 割り当てた RE の達成可能レートの和）: float32・β=0.5 では 150 スロット目以降、最後の 50 スロットで RE 400 個がすべて UT0 に割り当てられ（`[400, 0, 0, 0]`）、全 UT の `rate_last_slot` が `[0,0,0,0]` になる。CPU eager、CUDA eager、CUDA compile（`frames_ok=2, graph_breaks=0`）の 3 経路で同じ結果になった。UT0 の達成可能レートは 0 のままなので T0=0 も続き、元には戻らない |
| C6 | 例: 圏外の UT が β=0.98・float32 で約 5,080 スロット後に全 RE を取る | 例・到達性・数値 | L3 | **誤り**（既定の浮動小数点環境） | C2 と同じ根拠。β=0.98・0.95・0.9・0.6 では、single・double の 3 経路とも NaN は出ず、UT0 は一度もスケジュールされない（exp2・exp3）。数値「5,080」は、考えられるどの定義とも一致しない（下の「数値の再計算」） |
| C7 | 修正案: `clamp_min(rate_achieved_past, eps)` で割るか、argmax の前に `nan_to_num` する | 修正案 | L2 | 正しい | 対照実験: exp3 の `+patch`（分母を `clamp_min(finfo.tiny)`）では、T0==0（150 スロット目）になっても NaN は出ず、UT0 は一度もスケジュールされず、RE は `[0,131,136,133]` に分かれる。exp5（`torch.argmax` を `nan_to_num(nan=0)` 経由に差し替え）では、元の版が `[400,0,0,0]`、差し替え版が `[0,131,136,133]`（CPU）。差し替えが効いたことは、patched 関数が 400 回呼ばれたことと、同じ seed で結果が変わったことで確かめた |
| C8 | 重要度 important | 重要度 | — | 結論は同じ（Important）だが根拠が異なる | 下の「重要度」 |

### 到達性（契約の範囲の中で起きる条件の探索）

報告の条件（β=0.98）では起きなかったため、仕組みから契約の範囲の中で起きる条件を探した。

- 仕組み: T0 がちょうど 0 になるには、`β·T`（`rate_last_slot`=0 のとき）が丸めで 0 になる必要がある。最近接丸め（FTZ なし）では、最小の非正規化数 s に対して `β·s` が 0 に丸められるのは β≤0.5 のとき（β=0.5 はちょうど中間なので偶数丸めで 0）だけ。β>0.5 では round(β·k)≥1 なので、0 に届かない。
- 実測（exp4 (b)、float32）: β=0.49 → 145 スロット、0.5 → 150 スロット、0.50000001（float32 では 0.5）→ 150 スロットで 0 になる。0.50000006・0.5000001・0.51・0.55 では最小の非正規化数 1.4e-45 で止まる。境界は「float32 に丸めた β が 0.5 以下」。
- 公開 API での実測（exp3）: float32 では β=0.3 → 87 スロット、β=0.5 → 150 スロットで NaN が出て飢餓状態になる。float64 では β=0.3 → 619、β=0.5 → 1075 スロット。β=0.6・0.9・0.95（と exp2 の 0.98）では、single・double ともに起きない。CPU eager、CUDA eager、CUDA `torch.compile` の 3 経路で同じ結果になった。
- 契約: docstring（`scheduling.py:56-57`）は「Must be within (0,1)」と書いており、コンストラクタと setter（`:130`、`:175`）も (0,1) だけを検証する。したがって β≤0.5 は**文書化された正当な値**。ただし、チュートリアル（Scheduling 0.95、SYS_Meets_RT 0.9、End-to-End 0.98）、テスト（`test/unit/sys/test_scheduler.py:59,105` は 0.9）、既定値（0.98）のどれも 0.5 より大きく、標準的な使い方では起きない。
- 達成可能レートが 0 になること: 入力の契約は「Achievable rate」（`torch.float`）で、0 は契約の範囲内。SYS_Meets_RT の推定式 `log2(1 + g/no)` は、g=0 のとき、また float32 では g/no が約 6e-8 未満（約 −72 dB 未満）のときにちょうど 0 になる（exp4 (c): −73 dB で 0.0、−70 dB で 1.7e-7）。圏外の UT で起こりうる。0 が β≤0.5 で約 87〜150 スロット（float32）続くと、平均レートが 0 になる。
- FTZ: `torch.set_flush_denormal(True)` のときは β=0.98 でも 4324 スロットで起きる（exp2: `[800,0,0,0]`）。Sionna のコードは FTZ を設定しない（`src/`・`test/` に `flush_denormal`・`ftz` がない）。`sionna.rt` を import してシーンを読み込んだ後も、CPU の主スレッドでは非正規化数が保たれる（exp4 (d)）。CUDA の eager と compile（Inductor/Triton）でも 0/非正規化数 は 0 のままで、NaN は出なかった。FTZ を有効にする使い方は Sionna の文書に書かれておらず、契約不明とする。

### 数値の再計算（β=0.98、float32、T の初期値 1）

| 定義 | 値 |
|---|---|
| 0.98^t が float32 の最小正規数（2^-126）を下回る最初のスロット（＝非正規化数に入るスロット、FTZ 時に 0 になるスロット） | 4324（解析値 4323.0、実測 4324） |
| 0.98^t が最小の非正規化数 2^-149 を下回るスロット（無限精度） | 5113（解析値 5112.1） |
| 0.98^t が 2^-150（0 に丸まる閾値）を下回るスロット（無限精度） | 5147 |
| 実際の float32 の反復（FTZ なし） | 0 に届かない（25·2^-149 = 3.5032e-44 で止まる） |

報告の「約 5,000」は無限精度での見積もり（5113・5147）には近いが、float32 の実際の挙動（止まって 0 にならない）とは異なる。報告の「5,080」は、どの定義とも一致しない。

### 指摘全体

- 事象: **再現**（β≤0.5 のとき。FTZ 有効時は β=0.98 でも再現）。報告の例（β=0.98、float32、既定環境、約 5,080 スロット）は**不再現**。
- 実害: **条件付き**。正当だが既定ではない β（float32 に丸めて 0.5 以下）を使い、達成可能レートが 0 の UT がいるとき、例外も警告もなく、セクター内のすべての RE が達成レート 0 の UT に割り当てられ続け、他の UT のスループットが 0 になる（公開 API の出力 `is_scheduled` と、そこから計算したスループットで確認、L3）。既定値・チュートリアル・テストの β（0.9〜0.98）では、FTZ なしの環境で起きない（6000 スロットまで確認）。
- 証明にもとづく重要度: **Important**。理由: 「正当だが特定の使い方で、結果が静かに誤る」を L3 で示せた（β は docstring で (0,1) と規定され、β≤0.5 も正当。0 の達成可能レートも入力の契約の範囲内。点検: import 元の確認、clamp_min と nan_to_num の 2 種類の対照実験、利用者が見る割り当てとスループットまで追跡、3 つの実行経路）。FTZ だけで起きる経路（β=0.98）は契約不明で、それだけなら Nit（契約次第で Important）。
- 報告された重要度との差: 結論は同じ important。ただし、報告が根拠にした既定の β=0.98・約 5,080 スロットのシナリオは再現せず（float32 では 3.5e-44 で止まる）、実際に起きる条件は β≤0.5（または FTZ）。報告の数値（5,000 / 5,080）と「既定の設定で起きる」という読み方は誤り。

### その他の観察（別の問題としては数えない）

- β>0.5 では T0 が非正規化数（3.5e-44 など）で止まる。その後、その UT の達成可能レートが正に戻ると、PF 指標が inf にあふれることがある（推論: r>約 1.2e-5 で r/3.5e-44 > float32 の最大値）。ただし、長く飢餓状態だった UT を優先するのは PF の意図どおりの挙動で、実害は確かめていない（未検証）。欠陥とは判断していないので、verdicts には加えていない。

---

## 一覧

| id | 場所 | 事象 | 実害 | 証明 | 実行環境の制約 | 重要度（検証後） | 報告の重要度 |
|---|---|---|---|---|---|---|---|
| 11 | src/sionna/sys/scheduling.py:231 | 再現（β≤0.5 または FTZ。報告の β=0.98 の例は不再現） | 条件付き | L3 | なし | Important | important |

## 試したが失敗した証明・注意点

- exp2 の最初の CUDA 実行は `device="cuda"` を渡したため `ValueError: Invalid device: cuda`（`sionna/phy/object.py:41`）で止まった。Sionna は `cuda:0` の形式を要求する。`cuda:0` に直して再実行した。
- exp3 と exp5 の「compile + 差し替え」の対照では、差し替え関数の中で呼び出し回数のカウンタを増やしたため、dynamo が guard で再コンパイルを繰り返し、`recompile_limit (8)` に達して、以降は eager にフォールバックした。そのため、compile 経路の対照は compile と eager が混ざっている。きれいな対照は CPU eager の結果（`exp3` の `cpu +patch`、`exp5` の cpu）を使う。差し替えていない compile の実行は `frames_ok=2, graph_breaks=0` で、完全にコンパイルされている。
- exp4 (d) では、drjit が `jitc_llvm_init(): LLVM API initialization failed` を出した（LLVM バックエンドが使えない）。シーンの読み込みは成功しているので、FTZ の確認には影響しない。CPU だけの環境で、LLVM バリアントの Mitsuba が FTZ を設定するかどうかは確かめていない（未証明）。
- CUDA のカーネルが FTZ でコンパイルされている環境（例: 独自ビルドの fast-math）での挙動は確かめていない。
