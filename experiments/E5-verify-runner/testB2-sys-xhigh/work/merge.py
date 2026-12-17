"""Merge per-group verdicts into slop-exp/verdicts.json.
New findings (origin == "new") get ids from 25 in group order A1, A2, B1, B2, C1, C2.
Notes written in English by a group are replaced by Japanese translations (note_overrides_ja.json)."""
import json, pathlib, sys
root = pathlib.Path(__file__).parent
groups = ["A1", "A2", "B1", "B2", "C1", "C2"]
over = json.loads((root / "note_overrides_ja.json").read_text(encoding="utf-8"))
review, new, mapping = [], [], {}
for g in groups:
    for v in json.loads((root / g / "verdicts.json").read_text(encoding="utf-8")):
        if str(v["id"]) in over:
            v["note"] = over[str(v["id"])]
        (new if v.get("origin") == "new" else review).append((g, v))
review.sort(key=lambda gv: int(gv[1]["id"]))
out = [v for _, v in review]
nid = 25
for g, v in new:
    mapping[str(v["id"])] = nid
    v = dict(v); v["id"] = nid; nid += 1
    out.append(v)
assert [v["id"] for v in out if v["origin"] == "review"] == list(range(1, 25))
keys = ["id","origin","location","event","harm","proof","env_blocked","severity","reported_severity","note"]
for v in out:
    assert set(v) == set(keys), (v["id"], set(v) ^ set(keys))
    assert v["event"] in ("reproduced","not_reproduced","unproven")
    assert v["harm"] in ("yes","conditional","none","unproven")
    assert v["proof"] in ("L0","L1","L2","L3")
    assert v["severity"] in ("Important","Important-env","Nit")
    assert isinstance(v["env_blocked"], bool)
    assert (v["reported_severity"] is None) == (v["origin"] == "new")
out = [{k: v[k] for k in keys} for v in out]
(root / "verdicts.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(root / "id_mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
print(json.dumps(mapping))
