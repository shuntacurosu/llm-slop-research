
import torch, numpy as np
from sionna.sys import get_pathloss
from sionna.phy.mimo import StreamManagement
torch.manual_seed(0)

def h(nrx, ntx):
    # distinct, known pathloss per pair: rx power = 1/(10*(i+1)+(j+1)) -> PL = 10*(i+1)+(j+1)
    pw = torch.tensor([[1.0/(10*(i+1)+(j+1)) for j in range(ntx)] for i in range(nrx)])
    return (pw.sqrt().reshape(1, nrx, 1, ntx, 1, 1, 1) * torch.ones(1, nrx, 1, ntx, 1, 1, 4)).to(torch.complex64)

def run(name, a):
    a = torch.tensor(a, dtype=torch.int32)
    nrx, ntx = a.shape
    rows, cols = a.sum(1).tolist(), a.sum(0).tolist()
    dl_ok, ul_ok = all(x == 1 for x in rows), all(x == 1 for x in cols)
    try:
        _, ps = get_pathloss(h(nrx, ntx), rx_tx_association=a)
        out = "PASS serving PL=" + str([round(v) for v in ps[0, :, 0].tolist()])
    except Exception as e:
        out = f"{type(e).__name__}: {str(e)[:60]}"
    print(f"{name:42s} shape={tuple(a.shape)} DLとして正={dl_ok!s:5} ULとして正={ul_ok!s:5} -> {out}")

print("PL(i,j) = 10*(rx i+1) + (tx j+1)")
run("issue例A: DL 2UT x 3BS", [[1,0,0],[0,0,1]])
run("UL 3BS x 2UT（Aの転置）", [[1,0],[0,0],[0,1]])
run("issue例B: [[1,1],[0,0]]", [[1,1],[0,0]])
run("DL/UL どちらでも不正 3x3", [[1,1,0],[1,0,0],[0,0,0]])
run("DL/UL どちらでも不正 2x3", [[1,1,1],[0,0,0]][:0] or [[1,1,0],[0,0,1]])
run("正常 DL 4UT x 2BS（tutorial型）", [[1,0],[1,0],[0,1],[0,1]])
run("正常 UL 2BS x 4UT（tutorial型）", [[1,1,0,0],[0,0,1,1]])

# Is num_ut < num_bs reachable in the rest of the pipeline?
for name, a, nst in [("DL 2UT x 3BS", [[1,0,0],[0,0,1]], 1), ("UL 3BS x 2UT", [[1,0],[0,0],[0,1]], 1)]:
    try:
        sm = StreamManagement(np.array(a), nst)
        print(f"StreamManagement({name}) OK: num_rx={sm.num_rx} num_tx={sm.num_tx}")
    except Exception as e:
        print(f"StreamManagement({name}) raised {type(e).__name__}: {str(e)[:100]}")
