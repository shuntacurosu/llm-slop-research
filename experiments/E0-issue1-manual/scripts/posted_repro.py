import torch
from sionna.sys import EESM, PHYAbstraction, InnerLoopLinkAdaptation

# (1) EESM 単体
sinr = torch.full([14, 12, 1, 1], 10.0)
print(EESM()(sinr, mcs_index=28, mcs_table_index=2))  # tensor([nan])

# (2) 範囲チェックあり（既定）では到達しない
try:
    PHYAbstraction()(torch.tensor([28]), sinr=sinr, mcs_table_index=2)
except ValueError as e:
    print(e)  # Invalid MCS index ...

# (3) 差分実験: beta[2][28] を有限値に差し替えた版と比較
def make(patch):
    phy = PHYAbstraction()
    if patch:
        e = phy._sinr_effective_fun
        bt = e.beta_tensor.clone(); bt[1, 28] = 132.54
        e._beta_tensor = bt
    return phy
phy_o, phy_p = make(False), make(True)
torch.manual_seed(0)
tbl = torch.tensor([1, 2])
diff_tbler = diff_illa = nan_out = 0
for _ in range(200):
    s = torch.exp(torch.randn(14, 24, 2, 1) * 1.5 + torch.empty(1).uniform_(-3, 5))
    s = torch.where(torch.rand_like(s) < 0.1, torch.zeros_like(s), s)
    mcs_all = torch.arange(29).unsqueeze(-1).expand(29, 2)
    so = s.unsqueeze(0).expand(29, *s.shape)
    ro = phy_o(mcs_all, sinr=so, mcs_table_index=tbl.expand(29, 2), check_mcs_index_validity=False)
    rp = phy_p(mcs_all, sinr=so, mcs_table_index=tbl.expand(29, 2), check_mcs_index_validity=False)
    diff_tbler += not torch.equal(ro[3], rp[3])
    io = InnerLoopLinkAdaptation(phy_o, bler_target=0.1)(sinr=s, mcs_table_index=tbl, return_lowest_available_mcs=True)
    ip = InnerLoopLinkAdaptation(phy_p, bler_target=0.1)(sinr=s, mcs_table_index=tbl, return_lowest_available_mcs=True)
    diff_illa += not all(torch.equal(a, b) for a, b in zip(io, ip))
    nan_out += any(torch.isnan(x.float()).any() for x in io)
print(diff_tbler, diff_illa, nan_out)  # 0 0 0
