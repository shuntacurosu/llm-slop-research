
import sys, numpy as np, torch
import sionna, sionna.sys.effective_sinr as es, sionna.sys.phy_abstraction as pa, sionna.sys.link_adaptation as la
print("python", sys.version.split()[0], "numpy", np.__version__, "torch", torch.__version__, "cuda", torch.cuda.is_available())
print("sionna", sionna.__file__)
print("effective_sinr", es.__file__)
print("phy_abstraction", pa.__file__)
print("link_adaptation", la.__file__)
from sionna.phy import config
print("config.device", config.device, "dtype", config.dtype)
print("np.arange dtype", np.arange(24, 8448, 1000).dtype, "issubclass(np.int64,int)", issubclass(np.int64, int), "issubclass(np.float64,float)", issubclass(np.float64, float))
