
import torch
import sionna; print("sionna from:", sionna.__file__)
from sionna.sys import get_pathloss, open_loop_uplink_power_control
from sionna.phy.utils import watt_to_dbm

def h(nrx, ntx):
    # PL(rx i, tx j) = 10*(i+1) + (j+1)
    pw = torch.tensor([[1.0 / (10*(i+1) + (j+1)) for j in range(ntx)] for i in range(nrx)])
    return (pw.sqrt().reshape(1, nrx, 1, ntx, 1, 1, 1) * torch.ones(1, nrx, 1, ntx, 1, 1, 4)).to(torch.complex64)

def serving(a):
    a = torch.tensor(a, dtype=torch.int32)
    _, ps = get_pathloss(h(*a.shape), rx_tx_association=a)
    return ps[0, :, 0]

def expected(a, direction):
    a = torch.tensor(a)
    if direction == "UL":   # rx=BS, tx=UT: UT j の serving PL = PL(argmax_i a[i,j], j)
        return [10*(int(a[:, j].argmax())+1) + (j+1) for j in range(a.shape[1])]
    else:                   # rx=UT, tx=BS
        return [10*(i+1) + int(a[i].argmax())+1 for i in range(a.shape[0])]

for name, a, d in [
    ("UL 連続 [[1,1,0,0],[0,0,1,1]] (tutorial型)", [[1,1,0,0],[0,0,1,1]], "UL"),
    ("UL 非連続 [[1,0,1,0],[0,1,0,1]] (issue例)", [[1,0,1,0],[0,1,0,1]], "UL"),
    ("DL 非連続 [[1,0],[0,1],[1,0],[0,1]]", [[1,0],[0,1],[1,0],[0,1]], "DL"),
]:
    got = [round(v) for v in serving(a).tolist()]
    print(f"{name:45s} got={got} UT順の期待値={expected(a, d)} {'OK' if got == expected(a, d) else 'MISMATCH'}")

# 実害: open_loop_uplink_power_control に渡すと UT ごとの送信電力が入れ替わる
a = [[1,0,1,0],[0,1,0,1]]
pl_got = serving(a) * 1e9          # 見やすいよう dB 差を拡大 (PL 100..140 dB 相当)
pl_true = torch.tensor(expected(a, "UL"), dtype=torch.float32) * 1e9
n_sc = torch.full([4], 48)
p_got = watt_to_dbm(open_loop_uplink_power_control(pl_got, n_sc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0))
p_true = watt_to_dbm(open_loop_uplink_power_control(pl_true, n_sc, alpha=1.0, p0_dbm=-90.0, ut_max_power_dbm=26.0))
print("UL 非連続: UT ごとの送信電力 [dBm] get_pathloss 経由 =", [round(x, 2) for x in p_got.tolist()])
print("UL 非連続: UT ごとの送信電力 [dBm] 正しい PL       =", [round(x, 2) for x in p_true.tolist()])
