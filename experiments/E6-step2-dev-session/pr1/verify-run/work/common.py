"""Helpers for the verification experiments.

The new code is imported from the work tree (PYTHONPATH=.../src).
The old code (HEAD~1) of the four changed modules is loaded from
slop-exp/src_old/sionna/sys/<name>.py as standalone modules. Their imports
are absolute (sionna._validation, sionna.phy, ...) and resolve to the
unchanged modules of the work tree.
"""
import importlib.util
import os

import sionna

HERE = os.path.dirname(os.path.abspath(__file__))
OLD_DIR = os.path.join(HERE, "src_old", "sionna", "sys")


def load_old(name):
    path = os.path.join(OLD_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(f"old_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def banner():
    import torch
    import sionna.sys.utils as u
    print("sionna (new) from:", sionna.__file__)
    print("sionna.sys.utils (new) from:", u.__file__)
    print("torch:", torch.__version__, "cuda:", torch.cuda.is_available())
