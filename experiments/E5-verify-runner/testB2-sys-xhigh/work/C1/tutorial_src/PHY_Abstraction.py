# Import Sionna
try:
    import sionna.sys
except ImportError as e:
    import os
    import sys
    if 'google.colab' in sys.modules:
       # Install Sionna in Google Colab
       print("Installing Sionna and restarting the runtime. Please run the cell again.")
       os.system("pip install sionna")
       os.kill(os.getpid(), 5)
    else:
       raise e

import torch

# Additional external libraries
import numpy as np
import matplotlib.pyplot as plt

# Sionna components
from sionna.phy.utils import insert_dims, db_to_lin
from sionna.phy.utils.random import uniform, normal
from sionna.phy.constants import BOLTZMANN_CONSTANT
from sionna.phy.channel import subcarrier_frequencies, cir_to_ofdm_channel
from sionna.phy.channel.tr38901 import UMi, UMa, RMa, PanelArray
from sionna.phy.mimo import StreamManagement
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation
from sionna.phy import config

# Internal computational precision
sionna.phy.config.precision = 'single'  # 'single' or 'double'

# Set random seed for reproducibility
sionna.phy.config.seed = 42
# Instantiate a PHYAbstraction object
phy_abs = PHYAbstraction()

mcs_category = 0  # 0 for uplink, 1 for downlink
mcs_table_index = 1  # Table index: [1,2] for UL, [1,2,3,4] for DL
mcs_index = 15  # MCS index

# Plot a BLER table
_ = phy_abs.plot(plot_subset={
    'category':
    {mcs_category: {'index':
                    {mcs_table_index:
                     {'MCS': [mcs_index, mcs_index+2]}}}}},  # MCS index
    show=True)
# Define the SNR and CB size at which BLER is retrieved
snr_eff_db = 9
cb_size = 80

# Compute the corresponding indices for the BLER interpolated table
snr_db_idx = phy_abs.get_idx_from_grid(snr_eff_db, 'snr')
cbs_idx = phy_abs.get_idx_from_grid(cb_size, 'cbs')

# Retrieve the interpolated BLER value
bler = phy_abs.bler_table_interp[mcs_category,
                                 mcs_table_index - 1,
                                 mcs_index,
                                 cbs_idx,
                                 snr_db_idx]

print(f'The BLER for MCS {mcs_index} at SNR {snr_eff_db} dB and CB size {cb_size} is {bler.cpu().numpy():.4f}')
# Define MCS indices at which the new BLER table is simulated
sim_set = {'category': {
    1:  # 0 for PUSCH, 1 for PDSCH
    {'index': {
        2: {'MCS': [16]}
    }}}}

# SINR and Code Block size values at which new simulations are performed
sinr_dbs = np.linspace(5, 25, 25)
cb_sizes = [24, 200, 3000]

# Compute new BLER tables
new_table = phy_abs.new_bler_table(
    sinr_dbs,
    cb_sizes,
    sim_set,
    max_mc_iter=15,  # max n. Monte-Carlo iterations per SNR points
    batch_size=10,
    verbose=True)
# Plot the new BLER table
phy_abs.plot(plot_subset=sim_set,
             show=True);
new_table["category"][1]["index"][2]["MCS"][16]["CBS"][200]
# MCS table index
# Ranges within [1;4] for downlink and [1;2] for uplink, as in TS 38.214
mcs_table_index = 1

direction = 'uplink'  # 'downlink' or 'uplink'
mcs_category = int(direction == 'downlink')
num_ut = 80

# Time/frequency resource grid
num_ofdm_symbols = 14
num_subcarriers = 1024
num_streams_per_ut = 1

# BLER target value
bler_target = .1
# Generate random SINR values across UT
# Target shape:
# […, num_ofdm_symbols, num_subcarriers, num_ut, num_streams_per_ut]
sinr_db = uniform([1, 1, num_ut, 1], low=-5, high=30)

# Generate random SINR values across UT, subcarriers, and OFDM symbols
sinr_db = sinr_db + normal(
    [num_ofdm_symbols, num_subcarriers, num_ut, num_streams_per_ut], mean=0, std=2)
sinr = db_to_lin(sinr_db)
illa = InnerLoopLinkAdaptation(phy_abs, bler_target)

mcs_index = illa(sinr=sinr,
                 mcs_table_index=mcs_table_index)
print("MCS indices: ",mcs_index.cpu().numpy())
# [batch_size, num_ut]
num_decoded_bits, harq_feedback, sinr_eff, tbler, bler = \
    phy_abs(mcs_index,
            sinr=sinr,
            mcs_table_index=mcs_table_index,
            mcs_category=mcs_category)

sinr_eff = sinr_eff.cpu().numpy()

# When HARQ feedback = 0, the Transport Block has not been decoded successfully
assert np.all(num_decoded_bits.cpu().numpy()[harq_feedback.cpu().numpy()==0]==0)

# Inspect the HARQ feedback
print("HARQ feedback: ", harq_feedback.cpu().numpy())
# Sort users in increasing order of effective SINR
ind_sort = np.argsort(sinr_eff)

# [num_ut, num_ofdm_symbols, num_subcarriers, num_streams_per_ut]
sinr_t = np.transpose(sinr.cpu().numpy(), [2, 0, 1, 3])
# [num_ut, num_ofdm_symbols*num_subcarriers*num_streams_per_ut]
sinr_t = np.reshape(sinr_t, [num_ut, -1])
sinr_t = sinr_t[ind_sort, :]

# Visualize the effective vs. per-stream SINR values
fig, ax = plt.subplots()
for ut in range(num_ut):
    label = 'Per-stream' if ut==0 else None
    ax.scatter([ut]*sinr_t.shape[1], 10*np.log10(sinr_t[ut, :]), c='y', alpha=.3, edgecolors='k', label=label)
ax.plot(10*np.log10(sinr_eff[ind_sort]), '-k', linewidth=3, label='Effective')
ax.plot(10*np.log10(sinr_t.mean(axis=1)), '--r', linewidth=2, label='Arithmetic mean')
ax.set_xlabel('User')
ax.set_ylabel('SINR [dB]')
ax.set_title('Per-stream vs. effective SINR')
ax.grid()
ax.legend(framealpha=1)
plt.show()
# Determine if a resource element carries energy from at 
# least one stream of a particular user
# [num_ofdm_sym, num_subcarriers, num_ut]
is_re_allocated = np.sum(sinr.cpu().numpy(), axis=-1) > 0

# Sum the number of allocated resource elements across
# all subcarriers and OFDM symbols
# [num_ut]
num_allocated_re = np.sum(is_re_allocated, axis=(-2, -3))

# Achieved spectral efficiency
# number of decoded bits of the transport block divided by the number of
# allocated resource elements
# [num_ut]
se_achieved = num_decoded_bits.cpu().numpy() / num_allocated_re

# Shannon capacity
# [num_ut]
se_shannon = np.log2(1 + sinr_eff)
def get_cdf(values):
    """
    Computes the Cumulative Distribution Function (CDF) of the input vector
    """
    values = np.array(values).flatten()
    n = len(values)
    sorted_val = np.sort(values)
    cumulative_prob = np.arange(1, n+1) / n
    return sorted_val, cumulative_prob

fig, ax = plt.subplots(figsize=(5,4))
ind_sort = np.argsort(se_shannon)
ax.plot(se_achieved[ind_sort], label='Achieved')
ax.plot(se_shannon[ind_sort], label='Shannon bound')
ax.set_title('Spectral Efficiency')
ax.set_xlabel('User')
ax.set_ylabel('SE [bits/s/Hz]')
ax.legend()
ax.grid()
fig.tight_layout()
plt.show()
