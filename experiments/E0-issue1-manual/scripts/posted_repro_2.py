import torch, numpy as np
from sionna.sys import get_pathloss
from sionna.phy.mimo import StreamManagement

def h(nrx, ntx):
    # PL(rx i, tx j) = 10*(i+1) + (j+1) になるチャネル
    pw = torch.tensor([[1.0 / (10*(i+1) + (j+1)) for j in range(ntx)] for i in range(nrx)])
    return (pw.sqrt().reshape(1, nrx, 1, ntx, 1, 1, 1) * torch.ones(1, nrx, 1, ntx, 1, 1, 4)).to(torch.complex64)

def run(a):
    a = torch.tensor(a, dtype=torch.int32)
    try:
        _, ps = get_pathloss(h(*a.shape), rx_tx_association=a)
        return "PASS " + str([round(v) for v in ps[0, :, 0].tolist()])
    except ValueError as e:
        return "ValueError"

print(run([[1,0,0],[0,0,1]]))           # DL 2UT x 3BS (正)          -> ValueError
print(run([[1,0],[0,0],[0,1]]))         # UL 3BS x 2UT (正)          -> ValueError
print(run([[1,1],[0,0]]))               # issue 例（UL としては正）   -> PASS [11, 12]
print(run([[1,1,0],[1,0,0],[0,0,0]]))   # DL/UL どちらでも不正        -> PASS [11, 12, 21]
print(run([[1,0],[1,0],[0,1],[0,1]]))   # 正常 DL (tutorial 型)       -> PASS [11, 21, 32, 42]
print(run([[1,1,0,0],[0,0,1,1]]))       # 正常 UL (tutorial 型)       -> PASS [11, 12, 23, 24]

for a in ([[1,0,0],[0,0,1]], [[1,0],[0,0],[0,1]]):
    try:
        StreamManagement(np.array(a), 1)
    except ValueError as e:
        print(e)  # Each transmitter/receiver needs to be associated with the same number of ...
