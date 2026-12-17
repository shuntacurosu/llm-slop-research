import time, warnings, sys
import torch, numpy as np
import sionna.sys.phy_abstraction as pa
from sionna.phy.nr.utils import MCSDecoderNR
print("phy_abstraction from", pa.__file__)
dec = MCSDecoderNR()
for args in [(99,2,0),(10,1,0),(5,3,0),(28,1,0),(28,2,0),(0,1,0)]:
    try:
        print(args, dec(*args))
    except Exception as e:
        print(args, "EXC", type(e).__name__, e)
warnings.simplefilter("ignore")
phy = pa.PHYAbstraction(load_bler_tables_from="")
print("interp shape empty:", tuple(phy.bler_table_interp.shape))
t=time.time()
tab = phy.new_bler_table([0, 10, 20], [50, 100], {"category": {0: {"index": {1: {"MCS": [10]}}}}},
                          max_mc_iter=5, batch_size=10, verbose=False)
print("time", time.time()-t)
print(tab)
