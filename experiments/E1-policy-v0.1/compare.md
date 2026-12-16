# 比較: verify_1（方針 v0.1）と私のラベル（#4〜#14 のコメント）

| 項目 | #1 の報告 | verify_1 | 私のラベル | 判定 |
|---|---|---|---|---|
| 1 | important/A | 再現・実害あり・Important。2 リングの 0.907 は定義が不明確 | Important 相当。0.907 は誤りと断定 | 重要度は一致。数値は verify_1 が正しい（中央値 0.9072 を確認済み。#4 に訂正を投稿） |
| 2 | important/A | 条件付き・Nit | 低〜中 | 一致（verify_1 は StreamManagement の制約に触れず、tutorial の構成から到達性を判断） |
| 3 | important/A | 条件付き・Important | 条件付き・重要度は妥当 | 一致 |
| 4 | important/A | 実害あり・Important | 実害あり・A は妥当 | 一致 |
| 5 | important/A | 実害なし・Nit | 実害なし | 一致（方針の NaN の例が答えに近く、汚染の可能性あり） |
| 6 | important/A | 条件付き・Important。HexGrid の経路は平行移動だけ | 重要度は明示なし。HexGrid の経路で 1 セルずれることを実害扱い | 実害の範囲は verify_1 が正しい（確認済み。#9 に訂正を投稿）。重要度はあなたの判定が必要 |
| 7 | important/A | 実害なし・Nit | 低〜中 | 一致 |
| 8 | important/B | 実害あり・Important | 実害あり | 一致 |
| 9 | important/B | 実害あり・Important（SNR_db による修正の制約にも言及） | 実害あり（同じ制約に言及） | 一致 |
| 10 | important/B | 実害なし・Nit | 低 | 一致 |
| 11 | important/C | 条件付き・Important | 低〜中 | **不一致**（あなたの判定が必要） |

## 決定（ユーザー、2026-12-16）
- 項目 11: Nit（TransportBlock 基底が文書化された拡張点で、TransportBlockNR の継承例は皆無）
- 項目 6: Important（公開・文書化された関数が、契約内の入力＝正確な中心に対して静かに誤る。ただし既定の経路では使われず、HexGrid の経路は平行移動のみで、シミュレーション結果への実害は小さい）
