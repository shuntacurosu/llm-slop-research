"""exp4: (a) torch.argmax NaN semantics, (b) float32 beta boundary around 0.5,
(c) tutorial-style Shannon estimate giving exactly 0, (d) does importing sionna.rt
(mitsuba/drjit) + loading a scene switch CPU to flush-to-zero in the main thread?"""
import torch, math
nan, inf = float("nan"), float("inf")
for dev in ["cpu", "cuda:0"]:
    a = torch.tensor([[1.0, nan, 2.0, inf], [inf, 0.0, nan, 5.0]], device=dev)
    print(f"(a) {dev}: argmax rows {torch.argmax(a, dim=-1).tolist()} (NaN at idx 1 / 2)")

def decay(beta, n=3000):
    T = torch.ones(1, dtype=torch.float32)
    z = torch.zeros(1)
    for t in range(1, n + 1):
        T = beta * T + (1 - beta) * z
        if T.item() == 0.0: return t, 0.0
    return None, T.item()
for b in [0.49, 0.5, 0.50000001, 0.50000006, 0.5000001, 0.51, 0.55]:
    print(f"(b) beta={b!r:<12} float32(beta)={torch.tensor(b, dtype=torch.float32).item()!r:<22} -> (slot T==0, final T) {decay(b)}")

no = 1.0
for g in [0.0, 1e-8, 5e-8, 1e-7]:
    r = torch.log2(1.0 + torch.tensor(g, dtype=torch.float32) / no).item()
    print(f"(c) SYS_Meets_RT estimate log2(1+g/no), g/no={g:g} ({10*math.log10(g) if g>0 else -math.inf:.1f} dB): rate={r}")

try:
    import sionna.rt as rt
    print("(d) sionna.rt from", rt.__file__)
    print("(d) after import: denormal kept:", (torch.tensor([1e-44]) * 1.0).item() != 0.0)
    scene = rt.load_scene(rt.scene.simple_street_canyon)
    print("(d) after load_scene: denormal kept:", (torch.tensor([1e-44]) * 1.0).item() != 0.0)
    print("(d) after load_scene: decay(0.98) ->", decay(0.98, 6000))
except Exception as e:
    print("(d) sionna.rt not usable:", type(e).__name__, e)
