"""Finding 13: consequences of the corrupted file; fresh-file ('w') char count."""
import json, os, warnings
import numpy as np
from sionna.phy import config
from sionna.sys import PHYAbstraction
warnings.simplefilter("ignore")
config.device = "cpu"; config.seed = 9
here = os.path.dirname(os.path.abspath(__file__))
fn = os.path.join(here, "f13_existing.json")
try:
    PHYAbstraction(load_bler_tables_from=fn)
    print("loading corrupted file: OK")
except Exception as e:
    print("loading corrupted file raised:", type(e).__name__, str(e)[:80])
fn2 = os.path.join(here, "f13_fresh.json")
if os.path.exists(fn2): os.remove(fn2)
try:
    PHYAbstraction().new_bler_table([0.0, 5.0], np.arange(24, 125, 100), {"category": {0: {"index": {2: {"MCS": [5]}}}}},
                                    filename=fn2, write_mode="w", batch_size=10, max_mc_iter=1, early_stop=False, verbose=False)
except Exception as e:
    print("fresh 'w' raised:", type(e).__name__, e)
print("fresh file chars written:", len(open(fn2).read()))
