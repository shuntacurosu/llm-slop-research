[slop-verify] 直前の /code-review の指摘 8 件の検証は、完了しませんでした（状態: failed、Error: git read-tree HEAD failed (3221225786): ）。
以下はレビューの指摘そのもので、未検証です。

```json
[
  {
    "id": 1,
    "file": "src/sionna/sys/utils.py",
    "line": 281,
    "summary": "moving_average drops the last window, so it returns one element fewer than its docstring says. The loop `range(len(x) - window)` stops one index too early. Fix: use `range(len(x) - window + 1)`.",
    "failure_scenario": "moving_average([1,2,3], 3) returns [] instead of [2.0]. moving_average([1,2,3,4], 2) returns [1.5, 2.5] instead of [1.5, 2.5, 3.5]. Any input where len(x) == window gives an empty list.",
    "severity": "important"
  },
  {
    "id": 2,
    "file": "src/sionna/sys/utils.py",
    "line": 282,
    "summary": "moving_average fails or returns nonsense when window is 0, negative, or larger than len(x), because nothing validates window. With window=0 the empty range yields [], and with window<0 the code slices oddly and divides by a negative number. Fix: raise ValueError unless 1 <= window <= len(x), or document what happens otherwise.",
    "failure_scenario": "moving_average([1,2,3], -1) loops 4 times, computing sum(x[i:i-1])/-1, which gives values like -0.0 and is wrong. moving_average([1,2,3], 0) returns [] without any error instead of rejecting the window.",
    "severity": "important"
  },
  {
    "id": 3,
    "file": "src/sionna/sys/utils.py",
    "line": 288,
    "summary": "clamp crashes on torch tensors, which are what the rest of this torch-based module passes around. Python's built-in `min`/`max` compare whole tensors and then call `bool()` on the result. Fix: use `torch.clamp(v, lo, hi)` for tensor inputs, or document that clamp accepts scalars only.",
    "failure_scenario": "clamp(torch.tensor([0.5, 2.0]), 0.0, 1.0) raises `RuntimeError: Boolean value of Tensor with more than one value is ambiguous`.",
    "severity": "important"
  },
  {
    "id": 4,
    "file": "src/sionna/sys/utils.py",
    "line": 283,
    "summary": "moving_average on a torch tensor returns a Python list of 0-d tensors, and on a 2-D tensor it averages along dim 0 without saying so. The pure-Python loop also runs in O(n*window) with one kernel call per element. Fix: compute it with a tensor op (for example a cumsum difference or `unfold(...).mean(-1)`) and return a tensor, or document that it takes lists only.",
    "failure_scenario": "moving_average(torch.arange(10000.), 100) makes about 990k tiny tensor ops and returns a list rather than a tensor, so downstream tensor code fails or slows to a crawl.",
    "severity": "nit"
  },
  {
    "id": 5,
    "file": "src/sionna/sys/utils.py",
    "line": 285,
    "summary": "clamp gives a wrong answer without any error when lo > hi. It returns lo whatever v is, because there is no check of the bounds. Fix: raise ValueError when lo > hi, or swap the bounds.",
    "failure_scenario": "clamp(5, 10, 0) returns 10, a value outside the requested range. A caller who swaps the arguments never finds out.",
    "severity": "nit"
  },
  {
    "id": 6,
    "file": "src/sionna/sys/utils.py",
    "line": 287,
    "summary": "clamp sets a local variable that is never used. `tmp = 0` is dead code left from editing. Fix: delete the line.",
    "failure_scenario": "Nothing breaks at runtime. Linters flag the unused variable (F841), and readers waste time on it.",
    "severity": "nit"
  },
  {
    "id": 7,
    "file": "src/sionna/sys/utils.py",
    "line": 16,
    "summary": "The new public helpers are not exported. `__all__` in utils.py and the import list in src/sionna/sys/__init__.py (line 37) were not updated, while the module's other public functions are listed there. Fix: add `moving_average` and `clamp` to `__all__` and to the sionna.sys imports, or rename them with a leading underscore if they are meant to be private.",
    "failure_scenario": "`from sionna.sys import moving_average` raises ImportError, and `from sionna.sys.utils import *` leaves out both functions.",
    "severity": "nit"
  },
  {
    "id": 8,
    "file": "src/sionna/sys/utils.py",
    "line": 274,
    "summary": "The change was made directly in the main working tree (current branch main, uncommitted change to utils.py) instead of in a worktree. This breaks D:\\Workspace\\tmp\\slop-b1\\repo\\CLAUDE.md, rule: 「作業は worktree で行う（`main` の作業ツリーで直接作業しない）」. Fix: move the change to a branch in a worktree (EnterWorktree), and add unit tests under test/unit as step 1 of the same workflow requires.",
    "failure_scenario": "Breaks the CLAUDE.md rule 「作業は worktree で行う（`main` の作業ツリーで直接作業しない）」. The new helpers also have no unit tests, which hides bugs such as the moving_average off-by-one.",
    "severity": "nit"
  }
]
```

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261217-192408-cfa4/report.md
