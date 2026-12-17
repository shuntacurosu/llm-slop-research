# Import Sionna
try:
    import sionna.sys
    import sionna.rt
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
import numpy as np

# Sionna components
from sionna.rt import load_scene, Transmitter, Receiver, PlanarArray, \
    RadioMapSolver, PathSolver, subcarrier_frequencies, Camera
from sionna.phy import config
from sionna.phy.mimo import StreamManagement
from sionna.phy.ofdm import ResourceGrid, RZFPrecodedChannel, LMMSEPostEqualizationSINR
from sionna.phy.constants import BOLTZMANN_CONSTANT
from sionna.phy.utils import dbm_to_watt, lin_to_db, db_to_lin
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation, OuterLoopLinkAdaptation
from sionna.phy.nr.utils import decode_mcs_index

# Set random seed for reproducibility
sionna.phy.config.seed = 42

# Internal computational precision
sionna.phy.config.precision = 'single'  # 'single' or 'double'

# Toggle to False to use the preview widget
# instead of rendering for scene visualization
no_preview = True
# Number of slots to simulate
num_slots = 500

# BLER target value
bler_target = .1

# Time/frequency resource grid
carrier_frequency = 3.5
num_subcarriers = 1024
subcarrier_spacing = 30e3
num_ofdm_symbols = 13

# MCS table index
mcs_table_index = 1

# 1 base station is considered
num_bs = 1

# Number of antennas at the transmitter and receiver
num_bs_ant = 1
num_ut_ant = 1

# Number of streams per base station
num_streams_per_bs = num_ut_ant

# Base station transmit power
# Low power is sufficient thanks to the lack of interference
bs_power_dbm = 20  # [dBm]
bs_power_watt = dbm_to_watt(bs_power_dbm).item()

# Noise power per subcarrier
temperature = 294  # [K]
no = BOLTZMANN_CONSTANT * temperature * subcarrier_spacing
# Transmit power is spread uniformly across subcarriers and streams
tx_power = torch.ones(
    [1, num_bs, num_streams_per_bs, num_ofdm_symbols, num_subcarriers],
    device=config.device)
tx_power *= bs_power_watt / num_streams_per_bs / num_subcarriers

# (Trivial) stream management: 1 user and 1 base station
rx_tx_association = np.ones([1, num_bs])
stream_management = StreamManagement(rx_tx_association, num_streams_per_bs)

# OFDM resource grid
resource_grid = ResourceGrid(num_ofdm_symbols=num_ofdm_symbols,
                             fft_size=num_subcarriers,
                             subcarrier_spacing=subcarrier_spacing,
                             num_tx=num_bs,
                             num_streams_per_tx=num_streams_per_bs)

# Subcarrier frequencies
frequencies = subcarrier_frequencies(num_subcarriers=num_subcarriers,
                                     subcarrier_spacing=subcarrier_spacing)
# Start/end 3D position of the users
# You can try and change these values to see how the system behaves
ut_pos_start = np.array([-23, -40, 1.5])
ut_pos_end = np.array([-23, 50, 1.5])

# Base station position and look-at direction
bs_pos = np.array([32.5, 10.5, 23])
bs_look_at = np.array([22, -8, 0])
# Load a scene
scene = load_scene(sionna.rt.scene.simple_street_canyon)

# Set the scene parameters
scene.bandwidth = num_subcarriers * subcarrier_spacing
scene.tx_array = PlanarArray(
    num_rows=1, num_cols=num_bs_ant, pattern="tr38901", polarization='V')
scene.rx_array = PlanarArray(
    num_rows=1, num_cols=num_ut_ant, pattern="dipole", polarization='V')

# Add a transmitter to the scene
scene.add(Transmitter("bs", position=bs_pos, look_at=bs_look_at, power_dbm=bs_power_dbm, display_radius=3))

# Emulate moving users by placing multiple receivers along a straight line
step = (ut_pos_end - ut_pos_start) / (num_slots - 1)
# Add users at all future positions at once
for slot in range(num_slots):
    scene.add(Receiver(f"ut{slot}", position=ut_pos_start + slot * step,
                       display_radius=1, color=[0, 0, 0]))
# Configure Sionna RT
p_solver = PathSolver()

# Path solver: Compute propagation paths between the antennas of all
# transmitters and receivers in the scene using ray tracing
paths = p_solver(scene, max_depth=8, refraction=False)

# Transform to channel frequency response (CFR)
# [num_slots, num_rx_ant, num_tx, num_tx_ant, num_ofdm_symbols, num_subcarriers]
h_freq = paths.cfr(frequencies=frequencies,
                   sampling_frequency=1/resource_grid.ofdm_symbol_duration,
                   num_time_steps=resource_grid.num_ofdm_symbols,
                   out_type="torch")
# Compute the Radio Map for the scene and visualize it
rm_solver = RadioMapSolver()
rm = rm_solver(scene, max_depth=8, refraction=False,
               cell_size=(1, 1), samples_per_tx=10000000)

if no_preview:
    cam = Camera(position=[0, 0, 250],
                 orientation=np.array([0, np.pi/2, -np.pi/2]))
    scene.render(camera=cam,
                 radio_map=rm,
                 rm_metric="sinr")
else:
    scene.preview(radio_map=rm, rm_metric="sinr")
# Initialize the PHYAbstraction object
phy_abs = PHYAbstraction()

# XLA compile for speed-ups
@torch.compile
def la_step(la,
            h,
            sinr_eff_feedback,
            harq_feedback):
    """
    Computes the SINR, select the MCS index, and generate the HARQ feedback for a
    single step of the link adaptation algorithm. 
    """

    # Compute SINR
    # Note that downlink is assumed
    precoded_channel = RZFPrecodedChannel(resource_grid=resource_grid,
                                          stream_management=stream_management)
    h_eff = precoded_channel(h, tx_power=tx_power, alpha=no)

    lmmse_posteq_sinr = LMMSEPostEqualizationSINR(resource_grid=resource_grid,
                                                  stream_management=stream_management)

    # [batch_size, num_ofdm_symbols, num_effective_subcarriers, num_rx, num_streams_per_rx]
    sinr = lmmse_posteq_sinr(h_eff, no=no)[0, ...]

    # Number of allocated streams
    num_allocated_re = torch.sum(
        (sinr > 0).int(), axis=[-4, -3, -1])

    # Select MCS index via ILLA
    mcs_index = la(num_allocated_re=num_allocated_re,
                   sinr_eff=sinr_eff_feedback,
                   mcs_table_index=mcs_table_index,
                   mcs_category=1,  # downlink
                   harq_feedback=harq_feedback)

    # Send bits and collect HARQ feedback
    _, harq_feedback, sinr_eff, *_ = phy_abs(
        mcs_index,
        sinr=sinr,
        mcs_table_index=mcs_table_index,
        mcs_category=1)  # downlink

    return mcs_index, harq_feedback, sinr_eff
def run(la,
        noise_feedback=None):
    """
    Calls the link adaptation and physical abstraction blocks over multiple time
    steps and records the history of MCS indices and HARQ feedback.
    Allows for the introduction of noise in the channel estimates.
    """

    # Initialize history
    mcs_index_hist = np.zeros((num_slots))
    harq_feedback_hist = np.zeros((num_slots))
    se_la_hist = np.zeros((num_slots))
    se_shannon_hist = np.zeros((num_slots))
    sinr_eff_db_hist = np.zeros((num_slots))

    # Initialize HARQ feedback to -1 (missing)
    harq_feedback = - torch.tensor(1, dtype=torch.int32)

    # Initialize SINR feedback
    sinr_eff_db_true = torch.tensor(
        [0.0], dtype=config.dtype, device=config.device)

    for i in range(num_slots):
        # [num_rx_ant, num_tx, num_tx_ant, num_ofdm_symbols, num_subcarriers]
        h = h_freq[i, ...]
        h = h[None, None, ...]
        # Noisy channel estimate
        if noise_feedback is not None:
            sinr_eff_db_feedback = sinr_eff_db_true + noise_feedback[i]
        else:
            sinr_eff_db_feedback = sinr_eff_db_true

        # Link Adaptation
        mcs_index, harq_feedback, sinr_eff_true = la_step(
            la,
            h,
            sinr_eff_feedback=db_to_lin(sinr_eff_db_feedback),
            harq_feedback=harq_feedback)
        sinr_eff_db_true = lin_to_db(sinr_eff_true)

        # Spectral efficiency
        mod_order, coderate = decode_mcs_index(
            mcs_index,
            table_index=mcs_table_index,
            is_pusch=False)

        if harq_feedback == 1:
            se_la = mod_order.to(dtype=coderate.dtype) * coderate
        else:
            se_la = torch.tensor([0])

        # Shannon capacity
        se_shannon = torch.log2(1 + sinr_eff_true)

        # Record history
        mcs_index_hist[i] = mcs_index[0].cpu().numpy()
        harq_feedback_hist[i] = harq_feedback[0].cpu().numpy()
        se_la_hist[i] = se_la[0].cpu().numpy()
        se_shannon_hist[i] = se_shannon[0].cpu().numpy()
        sinr_eff_db_hist[i] = sinr_eff_db_true[0].cpu().numpy()

    return sinr_eff_db_hist, mcs_index_hist, harq_feedback_hist, \
        se_la_hist, se_shannon_hist
# Initialize the ILLA object
illa = InnerLoopLinkAdaptation(phy_abs,
                               bler_target=bler_target)

# Simulate ILLA over multiple time steps
sinr_eff_db_hist, mcs_illa_ideal, harq_illa_ideal, se_illa_ideal, se_shannon = \
    run(illa)
def plot(sinr_eff_db_hist, se_la_hist, se_shannon_hist, harq_feedback_hist,
         noise_feedback=None, fig=None, label=None, linestyle='-'):
    is_first_plot = fig is None
    if fig is not None:
        axs = fig.get_axes()
    else:
        fig, axs = plt.subplots(3, 1, sharex='col', sharey='row',
                                figsize=(5, 9))
    if is_first_plot:
        for ax in axs.flat:
            ax.yaxis.set_tick_params(labelleft=True)
            ax.xaxis.set_tick_params(labelbottom=True)
            ax.grid()

    if is_first_plot:
        axs[0].plot(sinr_eff_db_hist, label='true')
        if noise_feedback is not None:
            noise_fb = (
                noise_feedback.detach().cpu().numpy()
                if torch.is_tensor(noise_feedback)
                else noise_feedback
            )
            axs[0].plot(sinr_eff_db_hist + noise_fb,
                        ':', label='noisy feedback')
        axs[0].set_ylabel('SINR [dB]')
        axs[0].set_xlabel('Slot')
        axs[0].legend()

    axs[1].plot(se_la_hist[:], linestyle=linestyle, label=label)
    if is_first_plot:
        axs[1].plot(se_shannon_hist, '--k', label='Shannon capacity')
    axs[1].set_ylabel('Spectral efficiency [bps/Hz]')
    axs[1].set_xlabel('Slot')
    axs[1].legend()

    if is_first_plot:
        axs[2].plot([0, num_slots - 1], [bler_target]
                    * 2, '--k', label='BLER target')
    axs[2].plot(1 - np.cumsum(harq_feedback_hist) / np.arange(1, num_slots + 1),
                linestyle=linestyle, label=label)
    axs[2].set_ylabel('Achieved BLER')
    axs[2].set_xlabel('Slot')
    axs[2].legend()
    fig.tight_layout()
    return fig, axs
fig, axs = plot(sinr_eff_db_hist, se_illa_ideal,
                se_shannon, harq_illa_ideal, label='ILLA')
fig.suptitle('Inner Loop Link Adaptation (ILLA)\nPerfect channel estimate',
             fontsize=16, y=1)
fig.tight_layout()
plt.show()
from sionna.phy.utils import normal

noise_feedback_std = 1.5
noise_feedback = normal(
    size=[num_slots], dtype=torch.float32, std=noise_feedback_std)

# Simulate ILLA over multiple time steps
sinr_eff_db_hist, mcs_illa_noisy, harq_illa_noisy, se_illa_noisy, se_shannon = \
    run(illa, noise_feedback=noise_feedback)
fig, axs = plot(sinr_eff_db_hist, se_illa_noisy, se_shannon,
                harq_illa_noisy, noise_feedback=noise_feedback, label='ILLA')
fig.suptitle('Inner Loop Link Adaptation (ILLA)\nImperfect channel estimate',
             fontsize=16, y=1)
fig.tight_layout()
plt.show()
# Instantiate an OLLA object
olla = OuterLoopLinkAdaptation(phy_abs,
                               num_ut=1,
                               bler_target=bler_target)
sinr_eff_db_hist, mcs_olla, harq_olla, se_olla, se_shannon = \
    run(olla, noise_feedback=noise_feedback)
fig, axs = plot(sinr_eff_db_hist, se_illa_noisy, se_shannon, harq_illa_noisy,
                noise_feedback=noise_feedback, label='ILLA')
fig.suptitle('Inner Loop Link Adaptation (ILLA)\nImperfect channel estimate',
             fontsize=16, y=1)
fig, axs = plot(sinr_eff_db_hist, se_olla, se_shannon, harq_olla,
                noise_feedback=noise_feedback, fig=fig, label='OLLA', linestyle='-.')
fig.suptitle('Imperfect CQI feedback',
             fontsize=16, y=1)
fig.tight_layout()
plt.show()
