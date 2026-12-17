import os, warnings
from common import *
from sionna.sys import PHYAbstraction
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    PHYAbstraction(load_bler_tables_from=os.path.join(HERE, "t17_cbs_unsorted.json"))
for x in w[:1]: print(repr(str(x.message)))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    PHYAbstraction(load_bler_tables_from=os.path.join(HERE, "t17_desc_noes.json"))
for x in w[:1]: print(repr(str(x.message)))
