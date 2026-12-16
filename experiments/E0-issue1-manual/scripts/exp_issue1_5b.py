
import torch
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
dev = "cpu"
torch.manual_seed(0)
def make(patch):
    phy = PHYAbstraction(device=dev)
    if patch:
        e = phy._sinr_effective_fun
        bt = e.beta_tensor.clone(); bt[1,28] = 132.54
        e._beta_tensor = bt
    return phy
phy_o, phy_p = make(False), make(True)
print("patched beta[2][28] =", phy_p._sinr_effective_fun.beta_tensor[1,28].item())
# 2 UTs: UT0 table1, UT1 table2; random frequency-selective SINR with some unused REs (0)
tbl = torch.tensor([1, 2])
mism_sel, mism_tbler, nan_out = 0, 0, 0
N = 200
for i in range(N):
    sinr = torch.exp(torch.randn(14, 24, 2, 1) * 1.5 + torch.empty(1).uniform_(-3, 5))
    sinr = torch.where(torch.rand_like(sinr) < 0.1, torch.zeros_like(sinr), sinr)
    mcs_all = torch.arange(29).unsqueeze(-1).expand(29, 2)
    tb = tbl.expand(29, 2)
    so = sinr.unsqueeze(0).expand(29, *sinr.shape)
    ro = phy_o(mcs_all, sinr=so, mcs_table_index=tb, check_mcs_index_validity=False)
    rp = phy_p(mcs_all, sinr=so, mcs_table_index=tb, check_mcs_index_validity=False)
    if not torch.equal(ro[3], rp[3]): mism_tbler += 1
    io = InnerLoopLinkAdaptation(phy_o, bler_target=0.1, device=dev)(sinr=sinr, mcs_table_index=tbl, return_lowest_available_mcs=True)
    ip = InnerLoopLinkAdaptation(phy_p, bler_target=0.1, device=dev)(sinr=sinr, mcs_table_index=tbl, return_lowest_available_mcs=True)
    if not all(torch.equal(a, b) for a, b in zip(io, ip)): mism_sel += 1
    if any(torch.isnan(x.float()).any() for x in io): nan_out += 1
    if i == 0:
        print("sample sinr_eff orig  UT1(table2) mcs27,28:", ro[2][27:29, 1].tolist())
        print("sample sinr_eff patch UT1(table2) mcs27,28:", rp[2][27:29, 1].tolist())
        print("sample tbler   orig  UT1 mcs27,28:", ro[3][27:29, 1].tolist(), " patched:", rp[3][27:29, 1].tolist())
        print("sample ILLA out (mcs, lowest):", [x.tolist() for x in io])
print(f"trials={N}  tbler_per_mcs differs: {mism_tbler}  ILLA output differs: {mism_sel}  NaN in ILLA output: {nan_out}")
