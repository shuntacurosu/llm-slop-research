"""id 21: validate_bler_table rejects the documented optional 'EbN0_db' key."""
import os, json
from common import *
from sionna.sys import PHYAbstraction
banner()
print("bler_table docstring excerpt:")
print("   ", [l.strip() for l in PHYAbstraction.bler_table.__doc__.splitlines() if "EbN0_db" in l or "contains the list" in l])

src = os.path.join(TABLE_DIR, "PUSCH_table1.json")
t = json.load(open(src))
n = 0
for cat in t["category"].values():
    for ti in cat["index"].values():
        for mcs, v in ti["MCS"].items():
            v["EbN0_db"] = [x - 1.0 for x in v["SNR_db"]]  # value irrelevant; key presence is the point
            n += 1
dst = os.path.join(HERE, "t21_with_ebn0.json")
json.dump(t, open(dst, "w"), indent=2)
print(f"wrote {dst} with EbN0_db added to {n} MCS entries; keys of one entry:", list(next(iter(next(iter(t['category'].values()))['index'].values()))['MCS'].values().__iter__().__next__().keys()))

catch(lambda: PHYAbstraction(load_bler_tables_from=dst), "PHYAbstraction(load=t21_with_ebn0)")
catch(lambda: PHYAbstraction(load_bler_tables_from=src), "PHYAbstraction(load=PUSCH_table1 original)")

# Does new_bler_table ever write EbN0_db? (it computes ebno_dbs but stores only CBS/SNR_db)
import inspect
s = inspect.getsource(PHYAbstraction.new_bler_table)
print("new_bler_table source stores 'EbN0_db':", "EbN0_db" in s, "| stores 'SNR_db':", '"SNR_db": snr_dbs' in s)
print("bundled tables contain EbN0_db:", any("EbN0_db" in open(os.path.join(TABLE_DIR, f)).read() for f in os.listdir(TABLE_DIR)))

# Control: accept (and ignore) the optional key
orig = patch_method(PHYAbstraction, "validate_bler_table",
                    ') != {"CBS", "SNR_db"}:', ') - {"EbN0_db"} != {"CBS", "SNR_db"}:')
phy, exc, _ = catch(lambda: PHYAbstraction(load_bler_tables_from=dst), "PATCHED PHYAbstraction(load=t21_with_ebn0)")
phy_ref = PHYAbstraction(load_bler_tables_from=src)
print("PATCHED interp equal to table without EbN0_db:", torch.equal(phy.bler_table_interp, phy_ref.bler_table_interp))
setattr(PHYAbstraction, "validate_bler_table", orig)
