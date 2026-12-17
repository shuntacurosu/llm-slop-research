"""Finding 4: EESM with mcs_index past the end of the selected beta table."""
import torch

from common import banner, load_old

banner()
import sionna.sys.effective_sinr as new_es
from sionna.sys import EESM, PHYAbstraction

old_es = load_old("effective_sinr")
print("new EESM from:", new_es.__file__)
print("old EESM from:", old_es.__file__)

DEV = "cpu"
num_ut = 3
sinr = torch.full((1, 2, 4, num_ut, 1), 10.0, dtype=torch.float32)
mcs = torch.tensor([[27, 28, 5]], dtype=torch.int32)

for nm, mod in (("new", new_es), ("old", old_es)):
    e = mod.EESM(precision="single", device=DEV)
    print(f"{nm}: beta_tensor shape {tuple(e.beta_tensor.shape)}, "
          f"table2 beta[27]={e.beta_tensor[1, 27].item():.4g}, "
          f"table2 beta[28]={e.beta_tensor[1, 28].item():.4g}, "
          f"table1 beta[28]={e.beta_tensor[0, 28].item():.4g}")
    for tbl in (1, 2):
        out = e(sinr, mcs, mcs_table_index=tbl)
        print(f"   mcs_table_index={tbl}, mcs_index={mcs.tolist()} -> sinr_eff {out.tolist()}")
    try:
        out = e(sinr, mcs, mcs_table_index=2)
    except Exception as ex:
        print("   raised", ex)

# Control: pad beta_tensor with a valid beta (table-2 last value) -> no NaN
e = new_es.EESM(precision="single", device=DEV)
bt = e.beta_tensor.clone()
bt[1, 28] = bt[1, 27]
e._beta_tensor = bt
print("control (padding replaced by a positive beta): sinr_eff",
      e(sinr, mcs, mcs_table_index=2).tolist())

# ------------- user-visible: PHYAbstraction -------------
print("\nPHYAbstraction (public API)")
for cat in (0, 1):
    for check in (True, False):
        pa = PHYAbstraction(precision="single", device=DEV)
        try:
            out = pa(mcs, sinr=sinr, mcs_table_index=2, mcs_category=cat,
                     check_mcs_index_validity=check)
            nb, harq, se, tbler, bler = out
            print(f"mcs_category={cat} check_mcs_index_validity={check}: "
                  f"num_decoded_bits {nb.tolist()} harq {harq.tolist()} "
                  f"sinr_eff {se.tolist()} tbler {tbler.tolist()} bler {bler.tolist()}")
        except Exception as ex:
            print(f"mcs_category={cat} check_mcs_index_validity={check}: "
                  f"raised {type(ex).__name__}: {str(ex)[:200]}")

# Which MCS indices are valid for table 2 according to the MCS decoder?
from sionna.phy.nr.utils import decode_mcs_index
for cat in (0, 1):
    for idx in (27, 28):
        try:
            r = decode_mcs_index(torch.tensor([idx]), table_index=2, is_pusch=(cat == 0),
                                 check_index_validity=True)
            print(f"decode_mcs_index(idx={idx}, table=2, cat={cat}) -> {[t.tolist() for t in r]}")
        except Exception as ex:
            print(f"decode_mcs_index(idx={idx}, table=2, cat={cat}) -> raised "
                  f"{type(ex).__name__}: {str(ex)[:150]}")
