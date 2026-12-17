import sys, torch
import sionna, sionna.sys
print(sys.version)
print("torch", torch.__version__, "cuda", torch.cuda.is_available())
print("sionna from", sionna.__file__)
print("sionna.sys from", sionna.sys.__file__)
import scipy, numpy
print("scipy", scipy.__version__, "numpy", numpy.__version__)
