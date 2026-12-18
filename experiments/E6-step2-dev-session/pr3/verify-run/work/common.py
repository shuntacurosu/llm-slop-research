import importlib.util, sys, os
ROOT = "D:/Workspace/tmp/slop-verify-20261218-043110-3e3e"
EXP = ROOT + "/slop-exp"

def load_module_from(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

def make_patched(src_path, dst_path, replacements):
    with open(src_path, encoding="utf-8") as f:
        txt = f.read()
    for old, new in replacements:
        n = txt.count(old)
        assert n == 1, (old[:60], n)
        txt = txt.replace(old, new)
    with open(dst_path, "w", encoding="utf-8") as f:
        f.write(txt)
    return dst_path
