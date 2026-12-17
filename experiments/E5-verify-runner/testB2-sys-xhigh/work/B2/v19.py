"""id 19: 'No BLER table found' warning is dead code."""
import os, warnings
from common import *
from sionna.sys import PHYAbstraction
from sionna.phy.utils import DeepUpdateDict
banner()
torch.manual_seed(0)

print("DeepUpdateDict({'category': {}}) == {} ->", DeepUpdateDict({"category": {}}) == {})

missing = os.path.join(HERE, "missing.json")
for label, arg in [("missing.json", missing), ("empty list", [])]:
    phy, exc, msgs = catch(lambda: PHYAbstraction(load_bler_tables_from=arg), f"construct {label}")
    print("   'No BLER table found' in warnings:", any("No BLER table found" in m for m in msgs))
    print("   bler_table:", dict(phy.bler_table), " interp shape:", tuple(phy.bler_table_interp.shape))
    catch(lambda: phy(torch.tensor([10], dtype=torch.int32), sinr_eff=torch.tensor([10.0]),
                      num_allocated_re=torch.tensor([1000], dtype=torch.int32)), f"call {label}")

# Control: patch the condition to `not self._bler_table['category']`
orig_prop = PHYAbstraction.bler_table_filenames
def patched_setter(self, value):
    from sionna.phy.utils import to_list
    import json
    from sionna.phy.utils import dict_keys_to_int
    self._bler_table_filenames = to_list(value)
    self._bler_table = DeepUpdateDict({"category": {}})
    for f in self._bler_table_filenames:
        try:
            with open(f, "r", encoding="utf-8") as file:
                self._bler_table.deep_update(json.load(file, object_hook=dict_keys_to_int), stop_at_keys=("CBS", "SNR_db"))
        except FileNotFoundError:
            warnings.warn(f"BLER table file '{f}' does not exist. Skipping...", UserWarning, stacklevel=2)
    if not self._bler_table["category"]:   # <- fix
        warnings.warn("No BLER table found (PATCHED). You can generate them via PHYAbstraction.new_bler_table method.", UserWarning, stacklevel=2)
    self.validate_bler_table()
PHYAbstraction.bler_table_filenames = property(orig_prop.fget, patched_setter)
for label, arg in [("missing.json", missing), ("empty list", [])]:
    phy, exc, msgs = catch(lambda: PHYAbstraction(load_bler_tables_from=arg), f"PATCHED construct {label}")
    print("   'No BLER table found' in warnings:", any("No BLER table found" in m for m in msgs))
# patched default still silent
phy, exc, msgs = catch(lambda: PHYAbstraction(), "PATCHED construct default")
print("   'No BLER table found' in warnings:", any("No BLER table found" in m for m in msgs))
PHYAbstraction.bler_table_filenames = orig_prop
