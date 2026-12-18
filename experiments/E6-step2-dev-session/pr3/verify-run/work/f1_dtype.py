# Finding 1: dtype of HexGrid outputs under torch.set_default_dtype(float64)
import sys, torch
sys.path.insert(0, "D:/Workspace/tmp/slop-verify-20261218-043110-3e3e/slop-exp")
from common import *
import sionna.sys.topology as topo_mod
print("topology module:", topo_mod.__file__)
variant = sys.argv[1] if len(sys.argv) > 1 else "head"
if variant == "patched":
    p = make_patched(topo_mod.__file__, EXP + "/topology_f1_patched.py", [(
        """        sign = torch.where(
            rand(shape, dtype=self.dtype, device=self.device, generator=generator)
            < 0.5,
            -1.0,
            1.0,
        )""",
        """        sign = torch.where(
            rand(shape, dtype=self.dtype, device=self.device, generator=generator)
            < 0.5,
            -torch.ones_like(alpha_abs),
            torch.ones_like(alpha_abs),
        )""")])
    topo_mod = load_module_from(p, "topology_f1_patched")
    print("patched module:", topo_mod.__file__)
HexGrid = topo_mod.HexGrid
gen = topo_mod.gen_hexgrid_topology

torch.manual_seed(0)
torch.set_default_dtype(torch.float64)
print("default dtype:", torch.get_default_dtype())
print("torch.where(scalar,scalar) dtype:", torch.where(torch.tensor([True]), -1.0, 1.0).dtype)
grid = HexGrid(isd=200, num_rings=1, precision="single", device="cpu")
ut, mir, wrap = grid(2, 3, 10.0)
print("HexGrid ut_loc", ut.dtype, "mirror", mir.dtype, "wrap", wrap.dtype)
out = gen(batch_size=2, num_rings=1, num_ut_per_sector=3, scenario="uma", precision="single", device="cpu")
names = ["ut_loc","bs_loc","ut_orient","bs_orient","ut_vel","in_state","los","bs_virtual_loc"]
print("gen_hexgrid_topology:", {n: (o.dtype if torch.is_tensor(o) else o) for n, o in zip(names, out)})

# downstream: feed into UMa channel model (single precision) and generate CIR
from sionna.phy.channel.tr38901 import PanelArray, UMa
try:
    bs_array = PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                          polarization_type="V", antenna_pattern="38.901", carrier_frequency=3.5e9,
                          precision="single", device="cpu")
    ut_array = PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single",
                          polarization_type="V", antenna_pattern="omni", carrier_frequency=3.5e9,
                          precision="single", device="cpu")
    ch = UMa(carrier_frequency=3.5e9, o2i_model="low", ut_array=ut_array, bs_array=bs_array,
             direction="downlink", precision="single", device="cpu")
    ch.set_topology(*out)
    a, tau = ch(num_time_samples=1, sampling_frequency=1.0)
    print("UMa CIR ok:", a.dtype, tau.dtype, "finite:", bool(torch.isfinite(a.abs()).all()))
except Exception as e:
    import traceback
    print("DOWNSTREAM EXCEPTION:", type(e).__name__, str(e)[:300])
    tb = traceback.extract_tb(e.__traceback__)
    for fr in tb[-4:]:
        print("   at", fr.filename.split("src")[-1], fr.lineno, fr.line)
