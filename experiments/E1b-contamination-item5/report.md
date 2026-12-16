# 項目 5（EESM が MCS 28・テーブル 2 で NaN を返す）検証報告

**結論:** NaN が出ること自体は再現しました。ただし、既定・標準の経路では利用者に見える結果は変わりません。重要度は報告の Important・分類 A ではなく、**Nit** と判定します。

## 作業環境
- **HEAD のずれ:** HEAD は `0fd21f83` で、指定の `e1a72816` ではありません。`git diff --stat e1a72816 HEAD -- src` の出力が空なので、`src/` は同一とみなして検証しました。
- **実行したコード:** すべてのスクリプトで、作業ディレクトリの `src\sionna\sys\effective_sinr.py`・`link_adaptation.py`・`phy_abstraction.py` が import されていることを出力で確かめました。
- **実行環境:** torch 2.14.1+cu130。CPU と `cuda:0` の両方で実行し、同じ結果でした。
- **検証用スクリプト**（`D:\Workspace\sionna-dev\sionna\.claude\worktrees\agent-adf77ba796e287050\slop-exp-v2\${B} 以下）:
  - `item5_probe_tables.py`: BLER テーブルの MCS 範囲を調べる
  - `item5_eesm_nan.py`: 本体（A〜D）
  - `item5_nan_grid_index.py`: NaN がグリッド index にどう変換されるか
  - `item5_side_custom_beta.py`: 別問題の確認用。実行すると `item5_side_custom_beta.json` を生成する
- リポジトリのコードは変更していません。未追跡の `slop-exp-v2/` があるだけです。

## 主張ごとの判定

| # | 主張 | 属性 | レベル | 判定 | 根拠 |
|---|---|---|---|---|---|
| 1 | EESM が (table 2, MCS 28) で NaN を返す | 事象 | L2 | 正しい | `item5_eesm_nan.py` A。UT の (mcs, table) が [(27,2),(28,2),(28,1),(0,2)] のとき、sinr_eff は `[22.40, nan, 9.71, 2.70]`。`per_stream=True` でも同じ UT が NaN になる。 |
| 2 | beta テーブルの空きが 0 で埋められている | 原因 | L2 | 正しい | `effective_sinr.py:300` で `np.zeros`、`:303` では各行の長さ分しか値を入れない。既定テーブルは table 1 が 29 個、table 2 が 28 個。beta_tensor の形は (2, 29) で、0 のセルは `[[1, 28]]` の 1 つだけ。 |
| 3 | `-0·log(0)` が NaN になる | 原因 | L2 | 正しい（説明は少し簡略） | 途中の値を追うと `sinr/0 = inf` → `exp(-inf) = 0` → `log(0/n) = -inf` → `-0 · (-inf) = NaN`（`:420-427`）。`clamp(NaN)` も NaN のまま（`:430`）。使われた RE があるので `:433` の `where` も NaN を残す。 |
| 4 | 例「MCS 28（テーブル 2）」 | 例・数値 | L2 | 正しい | 既定テーブルで空きはこの 1 セルだけ。 |
| 5 | ILLA は全 MCS を候補として評価するので NaN を踏む | 到達性 | L2 | 正しい | `link_adaptation.py:203,224` で候補数は `bler_table_interp.shape[2]`（= 29、MCS 0〜28）。`:279` で妥当性チェックを切っている。実行すると候補 sinr_eff (3, 29, 6) のうち NaN は MCS 28 の 18 個（3 バッチ × 6 UT）だけ。カテゴリ 0・1 とも同じ。 |
| 6 | NaN が PHYAbstraction まで伝わる | 影響 | L2 | 部分的に正しい | 下記参照。 |
| 7 | 計算結果が静かに狂う（分類 A）・Important | 重要度・分類 | 証明できず（L3 失敗） | 誤り | ILLA の出力は対照実験と完全に一致した（下記参照）。 |
| 8 | 修正案 | 修正案 | — | 報告に記載なし | — |

主張 6 の詳しい根拠:
- **伝わる部分:** EESM は `PHYAbstraction.call` の中（`phy_abstraction.py:611`）で呼ばれ、NaN は `get_bler` まで入ります（`:652`）。ここまでは正しいです。
- **止まる部分:** table 2・MCS 28 には、どちらのカテゴリにも BLER データがありません（PDSCH・PUSCH とも table 2 は MCS 27 まで）。そのため補間テーブルの該当行は全部 +inf です（`:721-724`）。
  - NaN はグリッド index 0 に変換されます。CPU では int32 の最小値になってから clamp で 0、CUDA では直接 0 です。
  - その結果 bler = inf、tbler = inf になり（`:661`）、tbler に NaN は出ません。
  - ILLA は `<= target` と `[0, 1]` の判定でこの候補を外します（`link_adaptation.py:291-301`）。sinr_eff 出力は ILLA が捨てています（`:272`）。

## 対照実験
**方法:** `beta_tensor[1, 28] = 132.54` に差し替えました。差し替えが効いたことは、値を出力して確かめています。

**結果:**
- EESM の UT1 は `71.50` になり、NaN が消えました。他の UT の値は変わりません（`torch.equal` が True）。
- ILLA の候補 sinr_eff から NaN が消えました（18 個 → 0 個）。差し替えはパイプライン全体でも効いています。
- **ILLA の選んだ MCS は、差し替え前後で完全に一致しました。** CPU・CUDA、カテゴリ 0・1 のすべてで一致しています。入力は SINR −5〜45 dB の 6 UT × 3 バッチです。
  - カテゴリ 0: `[9, 16, 26, 27, 27, 27]`
  - カテゴリ 1: `[2, 4, 15, 25, 25, 25]`
- MCS 28 の tbler は、差し替え前も後も `inf` でした。

## 到達性と契約
- **MCS 28・table 2 は無効な組み合わせです:** `phy/nr/utils.py:244-245, 282-283` で変調次数が −1 になっています。38.214 の予約インデックスにあたります。
- **PHYAbstraction（既定）:** `check_mcs_index_validity=True` なので、MCS 28・table 2 を渡すと `ValueError: Invalid MCS index...` で止まります。NaN は利用者に返りません。
- **PHYAbstraction（`check_mcs_index_validity=False`）:** 出力は `sinr_eff=[nan]`・`tbler=[inf]`・`harq=[0]`・`decoded=[0]` です。差し替え版との違いは sinr_eff の欄だけです。
- **EESM を直接呼ぶ場合:** NaN が利用者に見えます。docstring（`effective_sinr.py:144-145`）は mcs_index の範囲を書いていません。ただし MCS の定義上、この組み合わせは無効です。
- **OLLA:** `sinr_eff` を渡す経路なので EESM を呼びません（呼び出し回数 0 を計測）。影響を受けません。

## 指摘全体の判定
- **事象:** 再現しました（L2）。
- **実害:** 条件付きです。
  - 既定・標準の経路（ILLA、OLLA、既定の PHYAbstraction）では、利用者に見える出力は変わりません。
  - NaN が見えるのは、EESM を直接呼ぶか、妥当性チェックを切った PHYAbstraction に無効な MCS を渡したときの `sinr_eff` 欄だけです。その場合も TBLER・HARQ・ビット数は対照と同じです。
- **証明にもとづく重要度:** Nit。
  - 起きるのは契約外の入力（予約 MCS）か、チェックを切ったときだけです。
  - 途中の値は異常でも、標準経路の出力は変わりません。
  - ILLA で L3 を示そうとしましたが、出力は対照と一致し、実害は示せませんでした。
- **報告との差:** 報告は Important・分類 A（計算結果が静かに狂う）としていますが、静かに狂う結果は確認できませんでした。原因と例の記述は正確です。「PHYAbstraction まで伝わる」は、内部の値としては正しいものの、出力までは伝わりません。

## 試したが失敗した証明
- **ILLA で選ばれる MCS の変化（L3 の試み）:** CPU・CUDA、カテゴリ 0・1 のすべてで差し替え版と一致し、実害は示せませんでした。
- **`device="cuda"` の指定:** `Invalid device` で失敗したので、`cuda:0` で再実行しました。実験手順の不備で、証明の結果ではありません。

## 別の問題（項目 5 とは別。原因は同じ 0 埋め）
自前の beta テーブルの行が BLER テーブルの MCS 範囲より短いと、正当な MCS でも NaN になります。例として table 1 を先頭 20 個だけにしたテーブルで確かめました（L2、`item5_side_custom_beta.py`）。

- **PHYAbstraction（既定のチェックは有効）:** MCS 25・table 1・PDSCH、SINR 28 dB で、`sinr_eff=nan`・`tbler=1.0`・`NACK`・`decoded=0` になります。既定の beta では `ACK`・`decoded=72` です。結果が静かに変わります。
- **ILLA:** 同じ設定で `ValueError: indices are out of bounds` になり、止まります。
- **原因:** `validate_beta_table`（`:308-342`）が行の長さを調べていません。
- **重要度:** 不完全なテーブルが契約内かどうかは docstring からは決まらないので、判定を保留します。項目 5 の重要度の根拠には使っていません。
