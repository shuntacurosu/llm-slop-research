"""Issue 5: moving_average / clamp not in __all__ (star import, package export)."""
import importlib

import sionna.sys
import sionna.sys.utils as su
from _helper import show_origin

show_origin()
print("su.__all__ =", su.__all__)
print("hasattr(su, 'moving_average') =", hasattr(su, "moving_average"),
      " hasattr(su, 'clamp') =", hasattr(su, "clamp"))

ns = {}
exec("from sionna.sys.utils import *", ns)
print("star import names:", sorted(k for k in ns if not k.startswith("__")))
print("  moving_average in star import:", "moving_average" in ns, " clamp:", "clamp" in ns)

print("sionna.sys has moving_average:", hasattr(sionna.sys, "moving_average"),
      " clamp:", hasattr(sionna.sys, "clamp"))

# Control: extend __all__ at runtime and repeat the star import
orig = list(su.__all__)
su.__all__ = orig + ["moving_average", "clamp"]
ns2 = {}
exec("from sionna.sys.utils import *", ns2)
print("[control] __all__ extended ->", "moving_average" in ns2, "clamp" in ns2)
su.__all__ = orig

# Direct import still works (functions are reachable regardless of __all__)
from sionna.sys.utils import clamp, moving_average  # noqa: E402,F401
print("direct import OK:", moving_average.__name__, clamp.__name__)
