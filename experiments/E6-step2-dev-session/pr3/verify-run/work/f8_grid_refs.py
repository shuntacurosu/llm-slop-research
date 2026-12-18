# Finding 8: cell_radius/isd setters replace Hexagon objects
import torch
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__)
g = topo_mod.HexGrid(num_rings=1, cell_radius=10, precision="double", device="cpu")
h = g.grid[3]
before = h.coord_euclid.clone()
g.cell_radius = 20
print("same object:", g.grid[3] is h, "| old ref radius:", float(h.radius), "coord:", h.coord_euclid.tolist(),
      "| grid.grid[3] radius:", float(g.grid[3].radius), "coord:", g.grid[3].coord_euclid.tolist())
g.isd = 30
print("after isd=30, same object:", g.grid[3] is h, "old ref radius:", float(h.radius))
for c in [(20.0, 0.0), (30.0, 0.0), (12.0, 5.0)]:
    g = topo_mod.HexGrid(num_rings=1, cell_radius=10, center_loc=c, center_loc_type="euclid", precision="double", device="cpu")
    c0 = g.cell_loc[0, :2].tolist(); o0 = g.grid[0].coord_offset.tolist()
    g.cell_radius = 20
    c1 = g.cell_loc[0, :2].tolist(); o1 = g.grid[0].coord_offset.tolist()
    g2 = topo_mod.HexGrid(num_rings=1, cell_radius=20, center_loc=c, center_loc_type="euclid", precision="double", device="cpu")
    print(f"euclid center {c}: R=10 center hex offset {o0} at {[round(v,2) for v in c0]} -> after R=20: offset {o1} at "
          f"{[round(v,2) for v in c1]}; fresh R=20 grid: offset {g2.grid[0].coord_offset.tolist()} at {[round(v,2) for v in g2.cell_loc[0,:2].tolist()]}")
