# E0: #1 の指摘 11 件の手動検証

- 検証者: Claude（Opus 5.5）。このリポジトリを作ったのと同じセッション
- 結果: sionna の issue #4〜#14 にコメントとして投稿した（写しは [archive](../../archive/github-issues/)、投稿した本文は [posted-comments/](posted-comments/)）
- 自己検証と訂正: #7・#12・#13 の追記（付記の slop 判定）、#4・#9 の訂正（E1 で見つかった誤り）

## スクリプトと項目の対応

| 項目 | スクリプト |
|---|---|
| 1 | exp_issue1_1.py, exp_issue1_1c.py, exp_issue1_1d.py |
| 2 | exp_issue1_2.py, posted_repro_2.py |
| 3 | exp_issue1_3.py |
| 4 | exp_issue1_4.py |
| 5 | exp_issue1_5.py, exp_issue1_5b.py, posted_repro.py |
| 6 | exp_issue1_6.py, exp_issue1_6d.py, exp_issue1_6t.py, posted_repro_6.py |
| 7 | exp_issue1_7.py, exp_issue1_7b.py, exp_issue1_7c.py, posted_repro_7.py |
| 8 | exp_issue1_8.py |
| 9 | exp_issue1_9.py, exp_issue1_9c.py |
| 10 | exp_issue1_10.py |
| 11 | exp_issue1_11.py |
| 付記の自己検証 | exp_selfcheck_12_7.py, exp_selfcheck_12_7b.py |

## 注意

- 項目 5・2・8・7・10 の最初の実行は `python -I` で行ったため、`PYTHONPATH` が無視され、
  worktree ではなく main の checkout の sionna を import していた。`diff -rq` で src が同一だと確かめている。
- `issue-split/` は #1 を分割して #4〜#14 を起票したときの本文。
- `outputs/` はスクリプトが生成したファイル。
