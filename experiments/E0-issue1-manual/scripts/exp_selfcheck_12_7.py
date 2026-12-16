
import warnings; warnings.simplefilter("ignore")
import torch, numpy as np
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
torch.manual_seed(0)
dev = "cpu"
def tb(phy, sinr_db):
    return phy(torch.tensor([15]), sinr_eff=torch.tensor([10**(sinr_db/10)]), num_allocated_re=torch.tensor([2000]),
               mcs_table_index=1, mcs_category=0)[3].item()
phy = PHYAbstraction(device=dev)
ref = [round(tb(phy, s), 4) for s in (6, 8, 10, 12)]
# まともな新規シミュレーション（SNR 点を十分取り、CBS は 1 本だけ）
phy.new_bler_table(np.arange(0, 16, 1.0).tolist(), [1000], {'category': {0: {'index': {1: {'MCS': [15]}}}}},
                   max_mc_iter=5, batch_size=200, verbose=False)
after_merge = [round(tb(phy, s), 4) for s in (6, 8, 10, 12)]
# #7 を「直した」状態を模擬: 補間を作り直させる
phy.snr_db_interp_min_max_delta = phy.snr_db_interp_min_max_delta
phy.bler_interp_delta = phy.bler_interp_delta
after_reinterp = [round(tb(phy, s), 4) for s in (6, 8, 10, 12)]
print("TBLER(MCS15, cat0, SINR 6/8/10/12 dB, 2000 RE)")
print("  既定テーブル                     :", ref)
print("  new_bler_table 直後（#7 のまま） :", after_merge)
print("  補間を作り直した後（#7 修正相当）:", after_reinterp)
print("  内部テーブル MCS15 の CBS:", sorted(phy.bler_table['category'][0]['index'][1]['MCS'][15]['CBS'].keys()))
