import os, sys, warnings
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
import torch, numpy as np, scipy
import sionna, sionna.sys, sionna.sys.phy_abstraction as pa
import sionna.phy.utils.misc as misc

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE_DIR = os.path.join(os.path.dirname(pa.__file__), "bler_tables")

def banner():
    print("python", sys.version.split()[0], "torch", torch.__version__, "scipy", scipy.__version__)
    print("sionna.sys.phy_abstraction from:", pa.__file__)
    print("sionna.phy.utils.misc from:", misc.__file__)
    print("cuda available:", torch.cuda.is_available())

def catch(fn, label):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            out = fn()
            exc = None
        except Exception as e:
            out, exc = None, e
    print(f"[{label}] exception:", None if exc is None else f"{type(exc).__module__}.{type(exc).__name__}: {str(exc).splitlines()[0][:160]}")
    if exc is not None:
        print(f"[{label}]   isinstance RuntimeError={isinstance(exc, RuntimeError)} ValueError={isinstance(exc, ValueError)}")
    msgs = [f"{x.category.__name__}: {str(x.message).splitlines()[0][:140]}" for x in w]
    print(f"[{label}] warnings ({len(msgs)}):")
    for m in msgs[:12]:
        print("    ", m)
    if len(msgs) > 12:
        print("     ...")
    return out, exc, msgs

import inspect, textwrap
def patch_method(cls, name, old, new):
    """Re-define cls.name from its source with `old` replaced by `new` (control experiments)."""
    src = textwrap.dedent(inspect.getsource(getattr(cls, name)))
    assert old in src, f"patch target not found in {name}"
    src2 = src.replace(old, new)
    ns = {}
    exec(compile(src2, f"<patched {name}>", "exec"), vars(inspect.getmodule(cls)), ns)
    orig = getattr(cls, name)
    setattr(cls, name, ns[name])
    print(f"[patch] {cls.__name__}.{name}: replaced {old!r} -> {new!r}; applied={getattr(cls, name) is not orig}")
    return orig
