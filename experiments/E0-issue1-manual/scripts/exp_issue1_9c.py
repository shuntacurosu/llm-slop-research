
import warnings; warnings.simplefilter("ignore")
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
phy = PHYAbstraction()
mcs = phy.bler_table['category'][0]['index'][1]['MCS'][15]
print("内部テーブル cat0/idx1/MCS15 before: CBS数 =", len(mcs['CBS']), " SNR点数 =", len(mcs['SNR_db']))
phy.new_bler_table([-5.0, 25.0], [24], {'category': {0: {'index': {1: {'MCS': [15]}}}}}, max_mc_iter=1, batch_size=10, verbose=False)
mcs = phy.bler_table['category'][0]['index'][1]['MCS'][15]
print("内部テーブル cat0/idx1/MCS15 after : CBS数 =", len(mcs['CBS']), " CBS =", sorted(mcs['CBS'].keys())[:10], " SNR点数 =", len(mcs['SNR_db']))
