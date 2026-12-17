"""Findings 1, 2, 6, 7, 8: get_pathloss before (HEAD~1) and after the change."""
import sys
import traceback

import torch

from common import banner, load_old

banner()
import sionna.sys.utils as new_utils
from sionna.sys import get_pathloss as new_gp_public

old_utils = load_old("utils")
print("old utils from:", old_utils.__file__)
assert new_gp_public is new_utils.get_pathloss
new_gp = new_utils.get_pathloss
old_gp = old_utils.get_pathloss

torch.manual_seed(0)
DEV = "cpu"


def h(num_rx, num_tx, batch=2, nsym=3, nsc=8):
    return torch.randn(batch, num_rx, 1, num_tx, 2, nsym, nsc,
                       dtype=torch.complex128, device=DEV)


def run(fn, *a, **k):
    try:
        out = fn(*a, **k)
        return "ok", out
    except Exception as e:  # noqa
        return f"{type(e).__name__}: {e}", None


def section(t):
    print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


# ---------------------------------------------------------------- Finding 1
section("Finding 1: square association without direction")
for name, assoc in [("[[1]]", torch.tensor([[1]])),
                    ("eye(3)", torch.eye(3, dtype=torch.int32)),
                    ("perm 3x3", torch.tensor([[0, 1, 0], [0, 0, 1], [1, 0, 0]]))]:
    n = assoc.shape[0]
    H = h(n, n)
    st_new, out_new = run(new_gp, H, rx_tx_association=assoc, precision="double")
    st_old, out_old = run(old_gp, H, rx_tx_association=assoc, precision="double")
    print(f"{name}: new(no direction) -> {st_new}")
    print(f"{name}: old              -> {st_old}"
          + (f", serving shape {tuple(out_old[1].shape)}" if out_old else ""))
    for d in ("downlink", "uplink"):
        st, out = run(new_gp, H, rx_tx_association=assoc, precision="double",
                      direction=d)
        same = (out is not None and out_old is not None
                and torch.equal(out[1], out_old[1]))
        print(f"   new(direction={d}) -> {st}; equal to old output: {same}")
    # correctness of old for the square case: compare to per-user definition
    if out_old is not None:
        pl = out_old[0]
        exp_dl = torch.stack([pl[..., u, int(assoc[u].argmax()), :]
                              for u in range(n)], dim=-2)
        print(f"   old == downlink definition (user=rx): "
              f"{torch.equal(out_old[1], exp_dl)}")

# ---------------------------------------------------------------- Finding 2
section("Finding 2: association shape not matching h_freq")
H = h(4, 2)
assoc = torch.tensor([[0, 1]])
st_new, out_new = run(new_gp, H, rx_tx_association=assoc,
                      precision="double", direction="downlink")
print("new, direction=downlink ->", st_new)
if out_new is not None:
    pl_all, pl_srv = out_new
    print("  serving shape:", tuple(pl_srv.shape), " pathloss_all shape:",
          tuple(pl_all.shape))
    print("  all rows equal pathloss_all[..., r, 1, :]:",
          all(torch.equal(pl_srv[..., r, :], pl_all[..., r, 1, :])
              for r in range(4)))
st_new2, _ = run(new_gp, H, rx_tx_association=assoc, precision="double")
print("new, direction=None ->", st_new2)
st_old, _ = run(old_gp, H, rx_tx_association=assoc, precision="double")
print("old ->", st_old)


# control: add shape check (patched copy of the new function)
def new_gp_with_shape_check(h_freq, rx_tx_association=None, precision=None,
                            direction=None):
    pl_all, _ = new_gp(h_freq, precision=precision)
    if tuple(rx_tx_association.shape) != tuple(pl_all.shape[-3:-1]):
        raise ValueError("shape mismatch (control patch)")
    return new_gp(h_freq, rx_tx_association, precision, direction)


st, _ = run(new_gp_with_shape_check, H, rx_tx_association=assoc,
            precision="double", direction="downlink")
print("control (new + shape check) ->", st)

print("-- fewer BS columns than h_freq's num_tx: h num_rx=4, num_tx=3, assoc 4x2")
H = h(4, 3)
assoc = torch.tensor([[1, 0], [0, 1], [1, 0], [0, 1]])
st_new, out_new = run(new_gp, H, rx_tx_association=assoc, precision="double")
st_old, out_old = run(old_gp, H, rx_tx_association=assoc, precision="double")
print("new ->", st_new, "| old ->", st_old)
pl = new_gp(H, precision="double")[0]
truth = torch.stack([pl[..., u, int(assoc[u].argmax()), :] for u in range(4)],
                    dim=-2)
if out_new is not None:
    print("  new serving == pathloss[u, assoc-col]:", torch.equal(out_new[1], truth))
if out_old is not None:
    print("  old serving == pathloss[u, assoc-col]:", torch.equal(out_old[1], truth))

print("-- 1-row association, uplink broadcast: h num_rx(BS)=2,num_tx(UT)=4, "
      "assoc [[1],[0]] direction=uplink")
H = h(2, 4)
assoc = torch.tensor([[1], [0]])
st_new, out_new = run(new_gp, H, rx_tx_association=assoc,
                      precision="double", direction="uplink")
print("new ->", st_new, tuple(out_new[1].shape) if out_new else "")
st_old, out_old = run(old_gp, H, rx_tx_association=assoc, precision="double")
print("old ->", st_old)

print("-- more rows than h_freq num_rx (assoc 3x2 with h 4x2, downlink)")
H = h(4, 2)
assoc = torch.tensor([[1, 0], [0, 1], [1, 0]])
st_new, _ = run(new_gp, H, rx_tx_association=assoc, precision="double",
                direction="downlink")
print("new ->", st_new.splitlines()[0][:150])

# ---------------------------------------------------------------- Finding 6
section("Finding 6: more BSs than users, direction not given")
H = h(2, 3)
inv = torch.tensor([[1, 1, 0], [0, 0, 1]])  # DL: UT0 has two links
val = torch.tensor([[0, 0, 1], [1, 0, 0]])  # DL valid
for nm, a in (("invalid DL [[1,1,0],[0,0,1]]", inv), ("valid DL [[0,0,1],[1,0,0]]", val)):
    st_new, out_new = run(new_gp, H, rx_tx_association=a, precision="double")
    st_old, out_old = run(old_gp, H, rx_tx_association=a, precision="double")
    print(nm)
    print("   new(no dir) ->", st_new,
          tuple(out_new[1].shape) if out_new is not None else "")
    print("   old         ->", st_old,
          tuple(out_old[1].shape) if out_old is not None else "")
    st_dl, out_dl = run(new_gp, H, rx_tx_association=a, precision="double",
                        direction="downlink")
    print("   new(direction=downlink) ->", st_dl,
          tuple(out_dl[1].shape) if out_dl is not None else "")

# ---------------------------------------------------------------- Finding 7
section("Finding 7: uplink order")
# uplink: rx = BS (2), tx = UT (4). UT0,UT2 -> BS0 ; UT1,UT3 -> BS1
assoc = torch.tensor([[1, 0, 1, 0], [0, 1, 0, 1]])
H = h(2, 4)
pl_all, srv_new = new_gp(H, rx_tx_association=assoc, precision="double")
_, srv_old = old_gp(H, rx_tx_association=assoc, precision="double")
labels = {}
for ut in range(4):
    bs = int(assoc[:, ut].argmax())
    labels[ut] = pl_all[..., bs, ut, :]


def order(srv):
    res = []
    for i in range(srv.shape[-2]):
        for ut, v in labels.items():
            if torch.equal(srv[..., i, :], v):
                res.append(f"UT{ut}")
    return res


print("old order:", order(srv_old))
print("new order:", order(srv_new))
print("grouped by BS ([num_bs, 2]) old:",
      [order(srv_old)[0:2], order(srv_old)[2:4]])
print("grouped by BS ([num_bs, 2]) new:",
      [order(srv_new)[0:2], order(srv_new)[2:4]])

# Tutorial-like contiguous uplink association: 21 BS x 5 UT/sector
import numpy as np
num_bs, nps = 21, 5
num_ut = num_bs * nps
a_ul = np.zeros([num_bs, num_ut])
idx = np.array([[i1, i2] for i1 in range(num_bs)
                for i2 in np.arange(i1 * nps, (i1 + 1) * nps)])
a_ul[idx[:, 0], idx[:, 1]] = 1
H = torch.randn(1, num_bs, 1, num_ut, 1, 2, 4, dtype=torch.complex128)
a = torch.tensor(a_ul, dtype=torch.int32)
_, s_new = new_gp(H, rx_tx_association=a, precision="double")
_, s_old = old_gp(H, rx_tx_association=a, precision="double")
print("tutorial-like contiguous UL association (21 BS x 5 UT): new == old:",
      torch.equal(s_new, s_old))
a_dl = a.T.contiguous()
Hdl = H.permute(0, 3, 4, 1, 2, 5, 6)
_, s_new = new_gp(Hdl, rx_tx_association=a_dl, precision="double")
_, s_old = old_gp(Hdl, rx_tx_association=a_dl, precision="double")
print("tutorial-like contiguous DL association: new == old:",
      torch.equal(s_new, s_old))

# ---------------------------------------------------------------- Finding 8
section("Finding 8: test helper get_pathloss_compiled")
sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261217-151915-6c3f/test/unit/sys")
import sys_utils as tsu  # noqa
print("helper from:", tsu.__file__)
import inspect
print("signature:", inspect.signature(tsu.get_pathloss_compiled))
st, _ = run(tsu.get_pathloss_compiled, h(3, 3), torch.eye(3, dtype=torch.int32))
print("get_pathloss_compiled(h, eye(3)) ->", st)
st, _ = run(tsu.get_pathloss_compiled, h(4, 2),
            torch.tensor([[1, 0], [1, 0], [0, 1], [0, 1]]))
print("get_pathloss_compiled(h 4x2, rect assoc) ->", st)
