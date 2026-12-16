
import json, os, glob
base = r"D:/Workspace/sionna-dev/sionna/.claude/worktrees/agent-adf77ba796e287050/src/sionna/sys/bler_tables"
for f in sorted(glob.glob(os.path.join(base, "*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    for cat, v in d["category"].items():
        for ti, w in v["index"].items():
            ks = sorted(int(k) for k in w["MCS"].keys())
            print(os.path.basename(f), "cat", cat, "table", ti, "MCS", ks[0], "..", ks[-1], "n=", len(ks), "missing=", sorted(set(range(ks[0], ks[-1]+1)) - set(ks)))
import torch, sionna
print("torch", torch.__version__, "cuda", torch.cuda.is_available())
print("sionna", sionna.__file__)
