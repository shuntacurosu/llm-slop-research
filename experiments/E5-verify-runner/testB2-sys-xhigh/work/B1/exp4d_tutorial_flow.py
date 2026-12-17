"""id 4 補足: tutorial (PHY_Abstraction.ipynb cell 11) と同じ new_bler_table 呼び出しの後、
abstraction が新しい表を使うか（既存 MCS の上書き）"""
import warnings, time
import numpy as np, torch
import sionna.sys.phy_abstraction as pa
from sionna.sys import PHYAbstraction
print("phy_abstraction from", pa.__file__)
warnings.simplefilter("ignore"); torch.manual_seed(0)
from sionna.phy import config
config.seed = 0
phy = PHYAbstraction()
sim_set = {'category': {1: {'index': {2: {'MCS': [16]}}}}}
t = time.time()
new = phy.new_bler_table(np.linspace(5, 25, 25), [24, 200, 3000], sim_set, max_mc_iter=15, batch_size=10, verbose=False)
print(f"sim time {time.time()-t:.1f}s")
snr_db = torch.tensor([8., 10., 12., 14., 16.])
def bl(p):
    return p.get_bler(16, 2, 1, 200, torch.pow(10., snr_db / 10)).tolist()
stale = bl(phy)
row = dict(zip(new['category'][1]['index'][2]['MCS'][16]['SNR_db'], new['category'][1]['index'][2]['MCS'][16]['CBS'][200]['BLER']))
print("bler_table (merged, = new sim) CBS200 at", snr_db.tolist(), ":", [round(row[min(row, key=lambda s: abs(s - x))], 3) for x in snr_db.tolist()], "(nearest SNR grid point)")
print("get_bler stale  :", [round(v, 3) for v in stale])
phy._interpolate_bler(); phy._interpolate_snr()
print("get_bler re-interp:", [round(v, 3) for v in bl(phy)])
