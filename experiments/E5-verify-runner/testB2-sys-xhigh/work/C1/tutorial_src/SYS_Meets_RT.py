# Import Sionna
try:
    import sionna.phy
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
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np

# Sionna components
from sionna.rt import load_scene, Transmitter, Receiver, PlanarArray, \
    RadioMapSolver, PathSolver, subcarrier_frequencies, Camera
from sionna.phy import config
from sionna.phy.mimo import StreamManagement
from sionna.phy.ofdm import ResourceGrid, RZFPrecodedChannel, LMMSEPostEqualizationSINR
from sionna.phy.constants import BOLTZMANN_CONSTANT
from sionna.phy.nr.utils import decode_mcs_index
from sionna.phy.utils import dbm_to_watt, lin_to_db
from sionna.sys import PHYAbstraction, OuterLoopLinkAdaptation, \
    PFSchedulerSUMIMO, downlink_fair_power_control
from sionna.sys.utils import spread_across_subcarriers

# Internal computational precision
config.precision = 'single'  # 'single' or 'double'

# Set random seed for reproducibility
config.seed = 48

# Toggle to False to use the preview widget
# instead of rendering for scene visualization
no_preview = True
# Number of simulated slots
num_slots = 200

# Time/frequency resource grid
carrier_frequency = 3.5e9
num_subcarriers = 128
subcarrier_spacing = 30e3
num_ofdm_symbols = 12

# Start/end 3D position of the users
# You can try and change these values to see how the system behaves
ut_pos_start = np.array([[-25,   0, 1.5],  # user 1
                         [24,  55, 1.5],  # user 2
                         [88,   0, 1.5]])  # user 3

ut_pos_end = np.array([[-25,  30, 1.5],    # user 1
                       [24,  15, 1.5],    # user 2
                       [65,    0, 1.5]])   # user 3

# Base station position and look-at direction
bs_pos = np.array([32.5, 10.5, 23])
bs_look_at = np.array([22, -8, 0])

# Number of users and base stations
num_bs = 1
num_ut = ut_pos_start.shape[0]

# Environment temperature
temperature = 294  # [K]

# BLER target value
bler_target = .1  # in [0; 1]

# MCS table index
mcs_table_index = 1

# Base station transmit power
# Low power is sufficient here thanks to lack of interference
bs_power_dbm = 10  # [dBm]
bs_power_watt = dbm_to_watt(bs_power_dbm)  # [W]

# Number of antennas at the transmitter and receiver
num_bs_ant = num_ut
num_ut_ant = 1
# Number of streams per user and base station
num_streams_per_ut = num_ut_ant
num_streams_per_bs = num_ut_ant * num_ut

# Noise power per subcarrier
no = BOLTZMANN_CONSTANT * temperature * subcarrier_spacing

# Stream management: Rx to Tx association
# Since there is only a single BS, all UTs are connected to it
rx_tx_association = np.ones([num_ut, num_bs])
stream_management = StreamManagement(rx_tx_association, num_streams_per_bs)

# OFDM resource grid
resource_grid = ResourceGrid(num_ofdm_symbols=num_ofdm_symbols,
                             fft_size=num_subcarriers,
                             subcarrier_spacing=subcarrier_spacing,
                             num_tx=num_ut,
                             num_streams_per_tx=num_streams_per_ut)

# Subcarrier frequencies
frequencies = subcarrier_frequencies(num_subcarriers=num_subcarriers,
                                     subcarrier_spacing=subcarrier_spacing)
# Configure Sionna RT
p_solver = PathSolver()

# Load the scene
scene = load_scene(sionna.rt.scene.simple_street_canyon)

# Set the scene parameters
scene.frequency = carrier_frequency
scene.bandwidth = num_subcarriers*subcarrier_spacing
scene.tx_array = PlanarArray(
    num_rows=num_bs_ant, num_cols=1, pattern="tr38901", polarization='V')
scene.rx_array = PlanarArray(
    num_rows=1, num_cols=num_ut_ant, pattern="dipole", polarization='V')

# Add base station to the scene
scene.add(Transmitter(f"bs0", position=bs_pos, look_at=bs_look_at,
                      power_dbm=bs_power_dbm, display_radius=3))

# Emulate moving users by placing multiple receivers along a straight line
step = (ut_pos_end - ut_pos_start) / (num_slots - 1)

# We add all users at all future positions at once
for slot in range(num_slots):
    pos_curr = ut_pos_start + slot * step
    # Add users
    for ut in range(num_ut):
        scene.add(Receiver(f"ut{ut}_slot{slot}", position=pos_curr[ut, :],
                  display_radius=1, color=[0, 0, 0]))
# Path solver: Compute propagation paths between the antennas of all
# transmitters and receivers in the scene using ray tracing
paths = p_solver(scene, max_depth=8, refraction=False)

# Transform to channel frequency response (CFR)
# [num_steps*num_ut, num_rx_ant, num_tx, num_tx_ant, num_ofdm_symbols, num_subcarriers]
h_freq = paths.cfr(frequencies=frequencies,
                   sampling_frequency=1/resource_grid.ofdm_symbol_duration,
                   num_time_steps=resource_grid.num_ofdm_symbols,
                   out_type="torch")

# [num_steps*num_ut, 1, num_ut_ant, num_bs, num_bs_ant, num_ofdm_symbols, num_subcarriers]
h_freq = h_freq.unsqueeze(1)

# [num_steps, num_ut, num_ut_ant, num_bs, num_bs_ant, num_ofdm_symbols, num_subcarriers]
h_freq = torch.reshape(h_freq, [num_slots, num_ut] + list(h_freq.shape[2:]))
# Compute the Radio Map for the scene and visualize it
rm_solver = RadioMapSolver()
rm = rm_solver(scene, max_depth=8, refraction=False,
               cell_size=(1, 1), samples_per_tx=10000000)

if no_preview:
    cam = Camera(position=[-0, 0, 250],
                 orientation=np.array([0, np.pi/2, -np.pi/2]))
    scene.render(camera=cam,
                 radio_map=rm,
                 rm_metric="sinr",
                 rm_show_color_bar=True)
else:
    scene.preview(radio_map=rm, rm_metric="sinr")
# Initialize the PHYAbstraction class
phy_abs = PHYAbstraction()

# Instantiate an OLLA object
olla = OuterLoopLinkAdaptation(phy_abs,
                               num_ut=num_ut,
                               bler_target=bler_target,
                               batch_size=[num_bs])

# Instantiate a Scheduler
scheduler = PFSchedulerSUMIMO(
    num_ut,
    num_subcarriers,
    num_ofdm_symbols,
    batch_size=[num_bs],
    num_streams_per_ut=num_streams_per_ut,
    beta=.9)

# Move modules to GPU for torch.compile compatibility
# They will automatically use the same device as the input data
device = "cuda" if torch.cuda.is_available() else "cpu"
scheduler = scheduler.to(device)
olla = olla.to(device)

def estimate_achievable_rate(channel_gain, no):
    """ Estimate the achievable rate via Shannon formula """
    # [num_ut, num_ut_ant, num_bs, num_bs_ant, num_ofdm_symbols, num_subcarriers]
    rate_achievable_est = torch.log2(1.0 + channel_gain / no)
    # [num_ut, num_bs, num_ofdm_symbols, num_subcarriers]
    rate_achievable_est = torch.mean(rate_achievable_est, dim=(-3, -5))
    # [num_bs, num_ofdm_symbols, num_subcarriers, num_ut]
    rate_achievable_est = torch.permute(rate_achievable_est, (1, 2, 3, 0))
    return rate_achievable_est
# To speed-up the computations, we will use JIT compilation.
@torch.compile
def step(h, harq_feedback, sinr_eff_feedback, num_decoded_bits):
    """ Perform system-level operations at a single slot:
    - Scheduling
    - Power control
    - SINR computation
    - Link adaptation
    - PHY abstraction 
    Perfect channel knowledge at both transmitter and receivers is assumed.
    """
    # Compute channel gain
    # [num_ut, num_ut_ant, num_bs, num_bs_ant, num_ofdm_symbols, num_subcarriers]
    channel_gain = torch.abs(h).pow(2).float()

    # Estimate achievable rate via Shannon formula
    # [num_bs, num_ofdm_symbols, num_subcarriers, num_ut]
    rate_achievable_est = estimate_achievable_rate(channel_gain, no)

    # --------- #
    # Scheduler #
    # --------- #
    # Determine which stream of which user is scheduled on which RE
    # [num_bs, num_ofdm_symbols, num_subcarriers, num_ut, num_streams_per_ut]
    is_scheduled = scheduler(num_decoded_bits,
                             rate_achievable_est)

    # Determine the index of the scheduled user for every RE
    # [num_bs, num_ofdm_symbols, num_subcarriers]
    ut_scheduled = torch.argmax(torch.sum(
        is_scheduled.int(), axis=-1), axis=-1)

    # Compute the number of allocated REs per user
    # [num_bs, num_ut]
    num_allocated_re = torch.sum(
        is_scheduled.int(), axis=[-4, -3, -1])

    # Compute the average pathloss per user
    # [num_ut, num_bs]
    pathloss_per_ut = torch.mean(1 / channel_gain,
                                     axis=[1, 3, 4, 5])
    # [num_bs, num_ut]
    pathloss_per_ut = torch.permute(pathloss_per_ut, [1, 0])

    # ------------- #
    # Power control #
    # ------------- #
    # Allocate power to each user in fair manner
    # [num_bs, num_ut]
    tx_power_per_ut, _ = downlink_fair_power_control(
        pathloss_per_ut,
        no,
        num_allocated_re,
        bs_max_power_dbm=bs_power_dbm,
        # in [0;1]; Minimum ratio of power for each user
        guaranteed_power_ratio=.5,
        fairness=0)  # Fairness parameter>=0. If 0, sum throughput across users is maximized

    # Spread power uniformly across allocated subcarriers and streams
    # [num_bs, num_tx_per_bs, num_streams_per_tx, num_ofdm_sym, num_subcarriers]
    tx_power = spread_across_subcarriers(
        tx_power_per_ut.unsqueeze(-2),
        is_scheduled,
        num_tx=num_bs)

    # ---------------- #
    # SINR computation #
    # ---------------- #
    # Effective channel upon regularized zero-forcing precoding
    precoded_channel = RZFPrecodedChannel(resource_grid=resource_grid,
                                          stream_management=stream_management)
    h_eff = precoded_channel(h[None, ...], tx_power=tx_power, alpha=no)

    # LMMSE post-equalization SINR computation
    lmmse_posteq_sinr = LMMSEPostEqualizationSINR(resource_grid=resource_grid,
                                                  stream_management=stream_management)
    # [batch_size, num_ofdm_symbols, num_subcarriers, num_ut, num_streams_per_ut]
    sinr = lmmse_posteq_sinr(h_eff, no=no, interference_whitening=True)

    # --------------- #
    # Link adaptation #
    # --------------- #
    # [num_bs, num_ut]
    mcs_index = olla(num_allocated_re=num_allocated_re,
                     sinr_eff=sinr_eff_feedback,
                     mcs_table_index=mcs_table_index,
                     mcs_category=1,  # downlink
                     harq_feedback=harq_feedback)

    # --------------- #
    # PHY abstraction #
    # --------------- #
    # [num_bs, num_ut]
    num_decoded_bits, harq_feedback, sinr_eff_true, *_ = phy_abs(
        mcs_index,
        sinr=sinr,
        mcs_table_index=mcs_table_index,
        mcs_category=1)  # downlink)

    sinr_eff_db_true = lin_to_db(sinr_eff_true)

    # SINR feedback for OLLA
    sinr_eff_feedback = torch.where(num_allocated_re > 0, sinr_eff_true, 0)

    # Spectral efficiency
    # [num_bs, num_ut]
    mod_order, coderate = decode_mcs_index(
        mcs_index,
        table_index=mcs_table_index,
        is_pusch=False)

    se_la = torch.where(harq_feedback == 1,
                     mod_order.to(coderate.dtype) * coderate,
                     torch.tensor(0.0))

    # Shannon capacity
    se_shannon = torch.log2(1 + sinr_eff_true)
    return harq_feedback, sinr_eff_feedback, num_decoded_bits, \
        mcs_index, se_la, se_shannon, sinr_eff_db_true, \
        scheduler.pf_metric, ut_scheduled
# Initialize history
harq_feedback_hist = np.full([num_slots, num_bs, num_ut], np.nan)
se_la_hist = np.full([num_slots, num_bs, num_ut], np.nan)
se_shannon_hist = np.full([num_slots, num_bs, num_ut], np.nan)
sinr_eff_db_hist = np.full([num_slots, num_bs, num_ut], np.nan)
is_scheduled_hist = np.full(
    [num_slots, num_bs, num_ofdm_symbols, num_subcarriers], np.nan)

# Initialize HARQ feedback to -1 (missing)
harq_feedback = - torch.ones([num_bs, num_ut], dtype=torch.int32, device=device)

# Initialize SINR feedback
sinr_eff_feedback = torch.zeros([num_bs, num_ut], dtype=torch.float32, device=device)

# Initialize n. decoded bits
num_decoded_bits = torch.zeros([num_bs, num_ut], dtype=torch.int32, device=device)

for ii in range(num_slots):
    # [num_ut, num_ut_ant, num_bs, num_bs_ant, num_ofdm_symbols, num_subcarriers]
    h = h_freq[ii, ...]

    harq_feedback, sinr_eff_feedback, num_decoded_bits, mcs_index, \
        se_la, se_shannon, sinr_eff_db_true, \
        pf_metric, ut_scheduled = \
        step(h, harq_feedback, sinr_eff_feedback, num_decoded_bits)

    # Record history
    harq_feedback_hist[ii, :] = harq_feedback.cpu().numpy()
    se_la_hist[ii, :] = se_la.cpu().numpy()
    se_shannon_hist[ii, :] = se_shannon.cpu().numpy()
    sinr_eff_db_hist[ii, :] = sinr_eff_db_true.cpu().numpy()
    is_scheduled_hist[ii, ...] = ut_scheduled.cpu().numpy()

# Mask metrics when user is not scheduled
not_scheduled = harq_feedback_hist == -1
se_la_hist[not_scheduled] = np.nan
se_shannon_hist[not_scheduled] = np.nan
sinr_eff_db_hist[not_scheduled] = np.nan
harq_feedback_hist[not_scheduled] = np.nan
bs = 0

# Create a color map or list of colors
colors = plt.cm.Set1(np.linspace(0, 1, num_ut))

linestyle = ' '
label = 'OLLA'
fig, axs = plt.subplots(3, num_ut, sharex='col', sharey='row',
                        figsize=(4*num_ut, 9))
if num_ut == 1:
    axs = axs.reshape(3, 1)

for ax in axs.flat:
    ax.yaxis.set_tick_params(labelleft=True)
    ax.xaxis.set_tick_params(labelbottom=True)
    ax.grid()


for ut in range(num_ut):
    axs[0, ut].plot(sinr_eff_db_hist[:, bs, ut], color=colors[ut],
                    marker='o')
    axs[0, ut].set_ylabel('Effective SINR [dB]')
    axs[0, ut].set_xlabel('Time step')
    axs[0, ut].set_title(f'User {ut+1}')

for ut in range(num_ut):
    axs[1, ut].plot(se_la_hist[:, bs, ut], color=colors[ut],
                    marker='o', linestyle=linestyle, label=label)
    axs[1, ut].plot(se_shannon_hist[:, bs, ut], '--k',
                    marker='x', label='Shannon capacity')
    axs[1, ut].set_ylabel('Spectral efficiency [bps/Hz]')
    axs[1, ut].set_xlabel('Time step')
    axs[1, ut].legend()

    axs[2, ut].plot([0, num_slots - 1], [bler_target]
                    * 2, '--k', label='BLER target')

    ind_ok = np.isnan(harq_feedback_hist[:, bs, ut]) == False
    bler = 1 - \
        np.cumsum(harq_feedback_hist[ind_ok, bs, ut]
                  ) / np.arange(1, sum(ind_ok) + 1)
    bler_vec = np.full([num_slots], np.nan)
    bler_vec[ind_ok] = bler

    axs[2, ut].plot(bler_vec, color=colors[ut],
                    marker='o', linestyle=linestyle, label=label)
    axs[2, ut].set_ylabel('Achieved TBLER')
    axs[2, ut].set_xlabel('Time step')
    axs[2, ut].legend()
fig.tight_layout()
plt.show()
cmap = plt.get_cmap('Set1', num_ut)

is_scheduled_hist = np.reshape(is_scheduled_hist,
                               [num_slots*num_ofdm_symbols, num_subcarriers])

# Configure plot
plt.figure(figsize=(12, 5))
plt.imshow(is_scheduled_hist.T, cmap=cmap, aspect='auto')

# Add colorbar with custom ticks and labels
cbar = plt.colorbar(ticks=[0, 1, 2])
cbar.ax.set_yticklabels(['User 1', 'User 2', 'User 3'])
cbar.set_label('User Allocation', fontsize=12)
plt.gca().invert_yaxis()
plt.xlabel('Time (OFDM symbols)')
plt.ylabel('Subcarriers')
plt.show()
