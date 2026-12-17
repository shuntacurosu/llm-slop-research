"""#1 L3: channel-model basic pathloss with code vs lattice-correct wrap vectors (same UTs, LoS forced False)."""
import math, warnings
import torch
import sionna.sys.topology as T
from sionna.phy import config
from sionna.sys import gen_tr38901_multicell_topology
from sionna.phy.channel.tr38901 import UMa, PanelArray
config.device = "cpu"
config.seed = 21
dt = torch.float64
a1 = torch.tensor([1.0, 0.0], dtype=dt); a2 = torch.tensor([0.5, math.sqrt(3) / 2], dtype=dt)

def fixed(nr, isd):
    base = {1: 2 * a1 + a2, 2: 3 * a1 + 2 * a2}[nr]
    out = [torch.zeros(2, dtype=dt)]
    for k in range(6):
        c, s = math.cos(k * math.pi / 3), math.sin(k * math.pi / 3)
        out.append(torch.tensor([[c, -s], [s, c]], dtype=dt) @ base)
    return torch.stack(out) * isd

arr = PanelArray(num_rows_per_panel=1, num_cols_per_panel=1, polarization="single", polarization_type="V",
                 antenna_pattern="omni", carrier_frequency=3.5e9, precision="double", device="cpu")
for nr in (2, 1):
    topo, site_pos = gen_tr38901_multicell_topology("uma", 4, 5, 3.5e9, num_rings=nr, return_site_positions=True,
                                                    precision="double", device="cpu")
    topo = list(topo)
    ut_loc = topo[0]
    pls = {}
    for name in ("code", "fixed"):
        t = list(topo)
        if name == "fixed":
            t[7] = T._tr38901_virtual_bs_locations(ut_loc, site_pos.to(dt), 25.0, fixed(nr, 500.0))
        t[6] = False  # force NLoS for a deterministic basic pathloss
        ch = UMa(3.5e9, "low", arr, arr, "downlink", enable_shadow_fading=False, precision="double", device="cpu")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ch.set_topology(*t)
        pls[name] = ch._scenario.basic_pathloss.clone()  # [B, nbs, nut] dB
    d = pls["code"] - pls["fixed"]
    # site-level geometric SIR from the channel-model pathloss (one sector per site, omni)
    def sir(pl):
        g = 10 ** (-pl / 10)
        gs = g.reshape(g.shape[0], -1, 3, g.shape[-1])[:, :, 0, :]
        s = gs.max(1).values
        return 10 * torch.log10(s / (gs.sum(1) - s))
    sc, sf = sir(pls["code"]), sir(pls["fixed"])
    dsir = sc - sf
    print(f"num_rings={nr}: links {d.numel()}; |dPL|>0.1 dB in {(d.abs() > 0.1).double().mean():.3f}; max |dPL| {d.abs().max():.1f} dB; "
          f"per-UT SIR diff: mean {dsir.mean():.3f} dB, mean|.| {dsir.abs().mean():.3f} dB, max|.| {dsir.abs().max():.2f} dB, "
          f"UTs with |dSIR|>0.5 dB: {(dsir.abs() > 0.5).double().mean():.3f} (N_UT={dsir.numel()})")
    print(f"   SIR median code {sc.median():.2f} vs fixed {sf.median():.2f}; 5%-ile code {sc.quantile(0.05):.2f} vs fixed {sf.quantile(0.05):.2f}")
