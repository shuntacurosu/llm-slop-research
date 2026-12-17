"""Finding 14: cell_radius / isd setters on a euclid-centred HexGrid."""
import math
import torch
from sionna.phy import config
import sionna.sys.topology as topo
from sionna.sys import HexGrid

print("topology imported from:", topo.__file__)


def make(**kw):
    return HexGrid(num_rings=1, cell_height=0.0, center_loc=(30.0, 0.0), center_loc_type="euclid", **kw)


def report(tag, g, fresh, point=(7.0, -4.0, 1.5)):
    p = torch.tensor(point, dtype=g.dtype)
    wd = torch.linalg.vector_norm(g.mirror_cell_loc - p, dim=-1).amin(-1)
    wf = torch.linalg.vector_norm(fresh.mirror_cell_loc - p, dim=-1).amin(-1)
    print(f"[{tag}] mutated: center_loc={g.center_loc.tolist()} cell_loc[0]={[round(v, 2) for v in g.cell_loc[0, :2].tolist()]}"
          f" | fresh: cell_loc[0]={[round(v, 2) for v in fresh.cell_loc[0, :2].tolist()]}")
    print(f"[{tag}] cell_loc equal to fresh: {torch.allclose(g.cell_loc, fresh.cell_loc)}; "
          f"max |diff| {float((g.cell_loc - fresh.cell_loc).abs().max()):.2f} m; "
          f"mirror_cell_loc equal: {torch.allclose(g.mirror_cell_loc, fresh.mirror_cell_loc)}; "
          f"wraparound dist to point equal: {torch.allclose(wd, wf)} (max diff {float((wd - wf).abs().max()):.2f} m)")
    # UT drop via the public call (seeded): mean UT xy of cell 0
    config.seed = 3
    ut_m, _, _ = g(1, 50, 0.0)
    config.seed = 3
    ut_f, _, _ = fresh(1, 50, 0.0)
    print(f"[{tag}] call(): mean UT xy in cell 0 mutated {[round(v, 1) for v in ut_m[0, 0].reshape(-1, 3)[:, :2].mean(0).tolist()]}"
          f" vs fresh {[round(v, 1) for v in ut_f[0, 0].reshape(-1, 3)[:, :2].mean(0).tolist()]}")


# 1. cell_radius setter
g = make(cell_radius=10.0)
print("initial cell_loc[0]:", g.cell_loc[0, :2].tolist(), "center_loc", g.center_loc.tolist())
g.cell_radius = 20.0
fresh = make(cell_radius=20.0)
report("cell_radius 10->20", g, fresh)

# 2. isd setter
g = make(isd=10.0 * math.sqrt(3))
g.isd = 20.0 * math.sqrt(3)
fresh = make(isd=20.0 * math.sqrt(3))
report("isd 17.32->34.64", g, fresh)

# 3. offset-centred grid (contract of test_property_updates_refresh_mirror_cells): no problem expected
go = HexGrid(num_rings=1, cell_radius=10.0, center_loc=(1, 0))
go.cell_radius = 20.0
fo = HexGrid(num_rings=1, cell_radius=20.0, center_loc=(1, 0))
print("[offset centre] mutated == fresh:", torch.allclose(go.cell_loc, fo.cell_loc))

# 4. control: setter that rebuilds the grid
orig_prop = HexGrid.cell_radius
orig_isd = HexGrid.isd
used = {"n": 0}


def fixed_cell_radius_setter(self, value):
    used["n"] += 1
    if not (value > 0):
        raise ValueError
    self._cell_radius = torch.tensor(value, dtype=self.dtype, device=self.device)
    self._isd = self._cell_radius * math.sqrt(3.0)
    if self._num_rings is not None:
        self._compute_grid()
        self._get_mirror_displacements()
        self._get_mirror_cell_loc()


def fixed_isd_setter(self, value):
    used["n"] += 1
    self._isd = torch.tensor(value, dtype=self.dtype, device=self.device)
    self._cell_radius = self._isd / math.sqrt(3.0)
    if self._num_rings is not None:
        self._compute_grid()
        self._get_mirror_displacements()
        self._get_mirror_cell_loc()


HexGrid.cell_radius = property(orig_prop.fget, fixed_cell_radius_setter)
HexGrid.isd = property(orig_isd.fget, fixed_isd_setter)
try:
    g = make(cell_radius=10.0)
    g.cell_radius = 20.0
    fresh = make(cell_radius=20.0)
    report("CONTROL cell_radius", g, fresh)
    g = make(isd=10.0 * math.sqrt(3))
    g.isd = 20.0 * math.sqrt(3)
    fresh = make(isd=20.0 * math.sqrt(3))
    report("CONTROL isd", g, fresh)
    print("patched setters used", used["n"], "times")
finally:
    HexGrid.cell_radius = orig_prop
    HexGrid.isd = orig_isd
