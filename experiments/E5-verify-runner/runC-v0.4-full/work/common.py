import sys, os, inspect
import torch, numpy as np
import sionna, sionna.sys
from sionna.phy import config

def header(*mods):
    print("python:", sys.executable)
    print("sionna:", sionna.__file__)
    for m in mods:
        print("module:", getattr(m, "__module__", m), inspect.getsourcefile(m) if inspect.isfunction(m) or inspect.isclass(m) else "")
    print("torch:", torch.__version__, "config.device:", config.device, "precision:", config.precision)
