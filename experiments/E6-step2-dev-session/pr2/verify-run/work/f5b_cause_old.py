"""Finding 5: cause (Qhull drops duplicate points) and old-code behaviour for a single-CBS file."""
import json, os, sys, tempfile, warnings
import numpy as np
from scipy.spatial import Delaunay
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
banner()
# Points exactly as _interpolate_snr builds them for case B ([1,0,0] @ [0,10,20], single CBS 100)
cbs_interp = np.arange(24, 8448, 100)
cbs_rep = np.union1d(cbs_interp, [100, 101])
snr = np.array([0.0, 10.0, 20.0]); bler = np.array([1.0, 0.0, 0.0])
pts = np.array(list(zip(np.tile(bler, len(cbs_rep)), np.repeat(cbs_rep, len(snr)))))
tri = Delaunay(pts)
cop = tri.coplanar[:, 0] if len(tri.coplanar) else []
print("num points:", len(pts), " distinct (bler,cbs):", len(np.unique(pts, axis=0)), " points left out (coplanar/duplicate):", len(cop))
print("first 6 left-out points -> their SNR:", [(tuple(pts[i]), float(np.tile(snr, len(cbs_rep))[i])) for i in cop[:6]])
base = tempfile.mkdtemp(dir=os.path.dirname(__file__))
fn = os.path.join(base, "single.json")
json.dump({"category": {0: {"index": {1: {"MCS": {3: {"SNR_db": [-5.0, 0.0, 5.0, 10.0, 15.0], "CBS": {100: {"BLER": [1.0, 0.5, 0.1, 1e-2, 1e-3]}}}}}}}}}, open(fn, "w"))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    try:
        phy = PHYAbstraction(load_bler_tables_from=fn, device="cpu")
        print("constructor OK; get_bler(3,cbs=100,0dB)=", phy.get_bler(3, 1, 0, 100, 1.0).item())
    except Exception as e:
        print("constructor RAISED:", type(e).__name__, str(e).splitlines()[0][:90])
for x in w:
    print("  WARNING:", str(x.message).replace("\n", " | ")[:120])
