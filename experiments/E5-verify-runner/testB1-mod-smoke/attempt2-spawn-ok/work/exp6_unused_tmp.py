"""Issue 6: `tmp = 0` in clamp is never used."""
import inspect
import itertools
import symtable
import textwrap

from _helper import patched, show_origin
from sionna.sys.utils import clamp

show_origin()
src = textwrap.dedent(inspect.getsource(clamp))
print(src)
top = symtable.symtable(src, "<clamp>", "exec")
fn = top.get_children()[0]
s = fn.lookup("tmp")
print(f"symtable: tmp is_local={s.is_local()} is_assigned={s.is_assigned()} is_referenced={s.is_referenced()}")
print("co_varnames:", clamp.__code__.co_varnames)

no_tmp = patched(clamp, "    tmp = 0\n", "")
grid = [-3, -0.5, 0, 0.5, 1, 2.5, 7, float("inf"), float("-inf")]
diff = 0
n = 0
for v, lo, hi in itertools.product(grid, repeat=3):
    a, b = clamp(v, lo, hi), no_tmp(v, lo, hi)
    n += 1
    if not (a == b or (a != a and b != b)):
        diff += 1
print(f"outputs differ (with vs without tmp) in {diff}/{n} input triples")
