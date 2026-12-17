"""Shared helpers for slop-verify experiments.

- show_origin(): prints where sionna.sys.utils was imported from.
- patched(func, old, new): returns a copy of `func` whose source has `old`
  replaced by `new`, executed in a copy of the module globals. Asserts that the
  substitution actually happened (guards against a no-op control experiment).
"""
import inspect
import textwrap

import sionna.sys.utils as su


def show_origin():
    print(f"[origin] sionna.sys.utils -> {su.__file__}")


def patched(func, old, new):
    src = textwrap.dedent(inspect.getsource(func))
    assert old in src, f"patch target not found in {func.__name__}: {old!r}"
    new_src = src.replace(old, new)
    assert new_src != src
    ns = dict(su.__dict__)
    exec(compile(new_src, f"<patched {func.__name__}>", "exec"), ns)
    fn = ns[func.__name__]
    assert fn is not func
    print(f"[patch] {func.__name__}: {old!r} -> {new!r} (applied)")
    return fn
