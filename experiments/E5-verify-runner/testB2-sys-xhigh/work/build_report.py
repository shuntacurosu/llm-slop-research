"""Build slop-exp/report.md from per-group section.md files and the merged verdicts.json."""
import json, pathlib, re
root = pathlib.Path(__file__).parent
groups = [("A1", "topology.py: 1, 3, 14, 20"), ("A2", "topology.py HexGrid: 6, 12, 24"),
          ("B1", "phy_abstraction.py new_bler_table: 4, 7, 15, 22"),
          ("B2", "phy_abstraction.py 読み込み・補間: 13, 16, 17, 19, 21"),
          ("C1", "utils/scheduling/link_adaptation: 2, 11, 5, 8"),
          ("C2", "phy_abstraction/effective_sinr/link_adaptation: 9, 10, 18, 23")]
mapping = json.loads((root / "id_mapping.json").read_text(encoding="utf-8"))
verdicts = json.loads((root / "verdicts.json").read_text(encoding="utf-8"))

def renum(text):
    for k, v in mapping.items():
        tok = f"@@{v}@@"
        text = text.replace(k, tok, 1).replace(k, str(v)).replace(tok, f"{v}（作業中の仮番号 {k}）")
    return text

def renum_plain(text):
    for k, v in mapping.items():
        text = text.replace(k, str(v))
    return text

body, failed = [], []
for g, desc in groups:
    text = (root / g / "section.md").read_text(encoding="utf-8")
    m = re.search(r"^## 試したが失敗した証明.*$", text, flags=re.M)
    main, fail = (text[:m.start()], text[m.end():]) if m else (text, "\n（記載なし）\n")
    main = re.sub(r"^(#+)", r"#\1", main, flags=re.M)   # demote headings
    fail = re.sub(r"^(#+)", r"##\1", fail, flags=re.M)
    body.append(f"\n<!-- group {g} -->\n" + renum(main).rstrip() + "\n\n" +
                f"（このグループのスクリプトと出力は `slop-exp/{g}/` にある。本文中のスクリプト名はこのフォルダからの相対名）\n")
    failed.append(f"\n### グループ {g}（{desc}）\n" + renum_plain(fail).strip() + "\n")

sev_ja = {"Important": "Important", "Important-env": "Important（実害未証明・実行環境）", "Nit": "Nit"}
ev_ja = {"reproduced": "再現", "not_reproduced": "不再現", "unproven": "未証明"}
harm_ja = {"yes": "あり", "conditional": "条件付き", "none": "なし", "unproven": "未証明"}
rows = ["| id | 由来 | 場所 | 事象 | 実害 | 証明 | 実行環境で阻まれた | 証明にもとづく重要度 | 報告の重要度 | 差 |",
        "|---|---|---|---|---|---|---|---|---|---|"]
for v in verdicts:
    rep = v["reported_severity"] or "—"
    if v["reported_severity"] is None:
        diff = "新規"
    elif v["severity"].lower().startswith(v["reported_severity"].lower()):
        diff = "同じ"
    else:
        diff = f"{v['reported_severity']} → {v['severity']}"
    rows.append(f"| {v['id']} | {'レビュー' if v['origin']=='review' else '新規'} | `{v['location']}` | {ev_ja[v['event']]} | "
                f"{harm_ja[v['harm']]} | {v['proof']} | {'はい' if v['env_blocked'] else 'いいえ'} | {sev_ja[v['severity']]} | {rep} | {diff} |")

head = """# slop-verify 報告書（検証の外枠 v0.3 / 検証基準 v0.4）

## 前提と方法

- 対象: 直前の `/code-review` が出した指摘 24 件（id 1〜24）。
- `git rev-parse HEAD` = `e0e5030c9bff2d0a1f6ea73adb020b2336621338` を確認した。
  このコミット（"slop-verify snapshot"）は親との差分が空なので、指摘が今回の変更で入ったものか既存のものかは、この作業場所からは区別できない。重要度は既定どおり、問題そのものの実害で決めた。
- 実行環境: `D:/Workspace/sionna-dev/sionna/.venv/Scripts/python.exe`（Python 3.12.13、torch 2.14.1+cu130、scipy 1.18.1、numpy 2.5.5）。
  `PYTHONPATH=…/slop-verify-20261217-113021-d593/src` で実行し、`sionna.sys` がこの作業場所の `src/sionna/sys/__init__.py` から import されることを `slop-exp/env_check.py` で確かめた。各スクリプトも import 元を出力している。
- 実行は原則 CPU（`CUDA_VISIBLE_DEVICES=`）。指摘 9 だけ、CPU と GPU の挙動の違いを確かめるために GPU でも実行した。
- 指摘を 6 グループ（A1, A2, B1, B2, C1, C2）に分け、同じ基準で並行して検証した。スクリプトと出力は `slop-exp/<グループ>/` にある。
- 追跡されているファイルと `ext/sionna-rt` は変更していない（`git status` の差分は `slop-exp/` だけ）。パッチはすべてスクリプト内の monkeypatch か、`slop-exp/` の下のコピーで当てた。乱数を使う実験は seed を固定した。
- 作業中に見つけた別の問題には 25 から番号を付けた（25 = 旧 new-A2-1、26 = 旧 new-B2-1、27 = 旧 new-C2-1）。
- 集約時に付け加えた点: 指摘 14 について、`HexGrid.center_loc` の docstring は「Grid center coordinates」（`topology.py:583`）であり、setter で `cell_radius` を変えたあとに `center_loc` が実際のグリッド中心（cell 0）と一致しないことは、この docstring とも食い違う（L1）。これを、契約の範囲内の使い方で公開出力が静かに誤るとみなす根拠に加えた。

## 指摘ごとの節
"""
tail = "\n## 試したが失敗した証明（グループ別）\n" + "".join(failed) + "\n## 一覧\n\n" + "\n".join(rows) + "\n\n" + \
       "重要度の集計（証明にもとづく）: Important " + str(sum(v['severity']=='Important' for v in verdicts)) + \
       " 件、Important（実害未証明・実行環境）" + str(sum(v['severity']=='Important-env' for v in verdicts)) + \
       " 件、Nit " + str(sum(v['severity']=='Nit' for v in verdicts)) + " 件（新規 3 件を含む）。\n"
(root / "report.md").write_text(head + "".join(body) + tail, encoding="utf-8")
print("written", len(head + "".join(body) + tail))
