
import warnings
import torch, numpy as np
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import PHYAbstraction
torch.manual_seed(0)
dev = "cpu"
def tb(phy, sinr_db):
    return phy(torch.tensor([15]), sinr_eff=torch.tensor([10**(sinr_db/10)]), num_allocated_re=torch.tensor([2000]),
               mcs_table_index=1, mcs_category=0)[3].item()
S = (6, 8, 10, 12)
for cbs in ([1000], [500, 1500, 3000]):
    phy = PHYAbstraction(device=dev)
    ref = [round(tb(phy, s), 4) for s in S]
    with warnings.catch_warnings(record=True) as w0:
        warnings.simplefilter("always")
        phy.new_bler_table(np.arange(0, 16, 1.0).tolist(), cbs, {'category': {0: {'index': {1: {'MCS': [15]}}}}},
                           max_mc_iter=3, batch_size=100, verbose=False)
    merged = [round(tb(phy, s), 4) for s in S]
    with warnings.catch_warnings(record=True) as w1:
        warnings.simplefilter("always")
        phy.snr_db_interp_min_max_delta = phy.snr_db_interp_min_max_delta   # BLER 側だけ作り直す
    reb = [round(tb(phy, s), 4) for s in S]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            phy.bler_interp_delta = phy.bler_interp_delta                   # SNR 側も作り直す
        snr_side = "OK"
    except Exception as e:
        snr_side = f"{type(e).__name__}"
    print(f"新規 CBS={cbs}: 既定={ref} 直後(#7のまま)={merged} BLER補間再構築後={reb} "
          f"再構築時の警告={[str(x.message).splitlines()[0][:60] for x in w1]} SNR補間再構築={snr_side}")
