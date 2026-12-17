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
import warnings

warnings.filterwarnings(
    "ignore",
    message="Torchinductor does not support code generation for complex operators.*",
)
# Additional external libraries
import matplotlib.pyplot as plt
import numpy as np

# Sionna components
from sionna.phy.utils import dbm_to_watt, watt_to_dbm
from sionna.phy.constants import BOLTZMANN_CONSTANT
from sionna.phy.channel import GenerateOFDMChannel
from sionna.phy.ofdm import ResourceGrid, RZFPrecodedChannel, \
    EyePrecodedChannel, LMMSEPostEqualizationSINR
from sionna.phy.channel.tr38901 import UMi, PanelArray
from sionna.phy.mimo import StreamManagement
from sionna.sys import gen_hexgrid_topology, \
    downlink_fair_power_control, open_loop_uplink_power_control
from sionna.sys.utils import spread_across_subcarriers, get_pathloss

# Internal computational precision
sionna.phy.config.precision = 'single'  # 'single' or 'double'

# Set random seed for reproducibility
sionna.phy.config.seed = 45
# Number of independent scenarios
batch_size = 1

# Number of rings of the spiral hexagonal grid
num_rings = 1

# Number of co-scheduled users per sector
num_ut_per_sector = 5

# OFDM resource grid
num_ofdm_sym = 10
num_subcarriers = 32
subcarrier_spacing = 15e3  # [Hz]
carrier_frequency = 3.5e9  # [Hz]

# Base station and user terminal transmit power
bs_max_power_dbm = 46  # [dBm]
ut_max_power_dbm = 26  # [dBm]

# Convert power to Watts
ut_max_power = dbm_to_watt(ut_max_power_dbm)  # [W]
bs_max_power = dbm_to_watt(bs_max_power_dbm)  # [W]

# Environment temperature
temperature = 294  # [K]
# Noise power per subcarrier
no = BOLTZMANN_CONSTANT * temperature * subcarrier_spacing

# Max distance between user terminal and serving base station
max_bs_ut_dist = 80  # [m]
# Create antenna arrays
bs_array = PanelArray(num_rows_per_panel=3,
                      num_cols_per_panel=2,
                      polarization='dual',
                      polarization_type='VH',
                      antenna_pattern='38.901',
                      carrier_frequency=carrier_frequency)

ut_array = PanelArray(num_rows_per_panel=1,
                      num_cols_per_panel=1,
                      polarization='single',
                      polarization_type='V',
                      antenna_pattern='omni',
                      carrier_frequency=carrier_frequency)

num_ut_ant = ut_array.num_ant
num_bs_ant = bs_array.num_ant
# Generate the spiral hexagonal grid topology
topology = gen_hexgrid_topology(batch_size=batch_size,
                                num_rings=num_rings,
                                num_ut_per_sector=num_ut_per_sector,
                                max_bs_ut_dist=max_bs_ut_dist,
                                scenario='umi')

ut_loc, bs_loc, *_ = topology

# N. users and base stations
num_bs = bs_loc.shape[1]
num_ut = ut_loc.shape[1]

# In the uplink, the user is the transmitter and the base station is the receiver
num_rx, num_tx = num_bs, num_ut
# Set number of streams per user
num_streams_per_ut = num_ut_ant

# Number of streams per base station
num_streams_per_bs = num_streams_per_ut * num_ut_per_sector

assert num_streams_per_ut <= num_ut_ant, \
    "The # of streams per user must not exceed the # of its antennas"
# For simplicity, each user is associated with its nearest base station

# Uplink
# RX-TX association matrix
rx_tx_association_ul = np.zeros([num_rx, num_tx])
idx_fair = np.array([[i1, i2] for i1 in range(num_rx) for i2 in
                np.arange(i1*num_ut_per_sector, (i1+1)*num_ut_per_sector)])
rx_tx_association_ul[idx_fair[:, 0], idx_fair[:, 1]] = 1

# Instantiate a Stream Management object
stream_management_ul = StreamManagement(rx_tx_association_ul, num_streams_per_ut)

# Downlink
# Receivers and transmitters are swapped wrt uplink
rx_tx_association_dl = rx_tx_association_ul.T
stream_management_dl = StreamManagement(rx_tx_association_dl, num_streams_per_bs)
# Create channel model
channel_model = UMi(carrier_frequency=carrier_frequency,
                    o2i_model='low',  # 'low' or 'high'
                    ut_array=ut_array,
                    bs_array=bs_array,
                    direction='uplink',
                    enable_pathloss=True,
                    enable_shadow_fading=True)

channel_model.set_topology(*topology)
channel_model.show_topology()
# Set up the OFDM resource grid
resource_grid = ResourceGrid(num_ofdm_symbols=num_ofdm_sym,
                             fft_size=num_subcarriers,
                             subcarrier_spacing=subcarrier_spacing,
                             num_tx=num_ut_per_sector,
                             num_streams_per_tx=num_streams_per_ut)

# Instantiate the OFDM channel generator
ofdm_channel = GenerateOFDMChannel(channel_model, resource_grid)

# Generate the OFDM channel matrix in the uplink
# [batch_size, num_rx=num_bs, num_rx_ant, num_tx=num_ut, num_tx_ant, num_ofdm_symbols, num_subcarriers]
h_freq_ul = ofdm_channel(batch_size)

# [batch_size, num_rx=num_ut, num_rx_ant, num_tx=num_bs, num_tx_ant, num_ofdm_symbols, num_subcarriers]
h_freq_dl = torch.permute(h_freq_ul, [0, 3, 4, 1, 2, 5, 6])
# For simplicity, all users are allocated simultaneously on all resources
is_scheduled = torch.full([batch_size,
                        num_bs,
                        num_ofdm_sym,
                        num_subcarriers,
                        num_ut_per_sector,
                        num_streams_per_ut],
                       True)

num_allocated_subcarriers = torch.full([batch_size,
                                     num_bs,
                                     num_ofdm_sym,
                                     num_ut_per_sector],
                                     num_subcarriers)
_, pathloss_serving_cell = get_pathloss(
        h_freq_ul,
        rx_tx_association=torch.tensor(rx_tx_association_ul, dtype=torch.int32))

def group_by_bs(tensor):
    tensor = torch.reshape(
        tensor, [batch_size, num_bs, num_ut_per_sector, num_ofdm_sym])
    # [batch_size, num_bs, num_ofdm_symbols, num_ut_per_sector]
    return torch.permute(tensor, [0, 1, 3, 2])

# Group by base station
# [batch_size, num_bs, num_ut_per_sector, num_ofdm_sym]
pathloss_serving_cell = group_by_bs(pathloss_serving_cell)
@torch.compile
def get_sinr_uplink(h_freq,
                    pathloss_serving_cell,
                    alpha,
                    p0_dbm,
                    ut_max_power_dbm,
                    num_allocated_subcarriers,
                    is_scheduled):
    """ Compute the uplink SINR """

    # Per-user uplink transmit power
    # [batch_size, num_bs, num_ofdm_sym, num_ut_per_sector]
    ul_power_per_ut = open_loop_uplink_power_control(
        pathloss_serving_cell,
        num_allocated_subcarriers,
        alpha=alpha,
        p0_dbm=p0_dbm,
        ut_max_power_dbm=ut_max_power_dbm)

    # Spread power uniformly across subcarriers
    # [batch_size, num_bs, num_ut_per_sector, num_streams_per_ut, num_ofdm_sym,
    #  num_subcarriers]
    ul_power = spread_across_subcarriers(
        ul_power_per_ut,
        is_scheduled,
        num_tx=num_ut_per_sector)

    ul_power = torch.reshape(ul_power,
                          [batch_size, num_ut, num_streams_per_ut,
                           num_ofdm_sym, num_subcarriers])

    # Compute SINR
    precoded_channel = EyePrecodedChannel(resource_grid=resource_grid,
                                          stream_management=stream_management_ul)
    h_eff = precoded_channel(h_freq, tx_power=ul_power)
    lmmse_posteq_sinr = LMMSEPostEqualizationSINR(resource_grid=resource_grid,
                                                  stream_management=stream_management_ul)
    # [batch_size, num_ofdm_symbols, num_effective_subcarriers, num_rx, num_streams_per_rx]
    sinr = lmmse_posteq_sinr(h_eff, no=no, interference_whitening=True)
    # [batch_size, num_ofdm_symbols, num_effective_subcarriers, num_ut, num_streams_per_ut]
    sinr = torch.reshape(sinr, sinr.shape[:-2] + (num_ut, num_streams_per_ut))
    return sinr, ul_power_per_ut

def get_se(sinr):
    """ Compute the spectral efficiency """
    se_per_ut = torch.sum(torch.log2(1 + sinr), axis=[4])
    # Average across OFDM symbols and subcarriers
    return torch.mean(se_per_ut, axis=[1, 2])


# Values of (alpha, P0) to evaluate
alpha_vec = np.linspace(.5, 1, 50)
p0_dbm_vec = np.arange(-110, -69, 1)

# Per-user spectral efficiency per user across (alpha, P0) values
se_per_ut_ul_mat = np.zeros([len(p0_dbm_vec), len(alpha_vec), num_ut*batch_size])
ul_power_mat = np.zeros([len(p0_dbm_vec), len(alpha_vec), num_ut*batch_size])

# Compute the spectral efficiency for each (alpha, P0) pair
for idx_p0, p0_dbm in enumerate(p0_dbm_vec):
    for idx_alpha, alpha in enumerate(alpha_vec):
        # Compute SINR and UL power distribution
        # sinr: [batch_size, num_ofdm_symbols, num_effective_subcarriers, num_ut,
        #        num_streams_per_ut]
        # ul_power_per_ut: # [batch_size, num_bs, num_ofdm_sym, num_ut_per_sector]
        sinr, ul_power_per_ut = get_sinr_uplink(
            h_freq_ul,
            pathloss_serving_cell,
            alpha,
            p0_dbm,
            ut_max_power_dbm,
            num_allocated_subcarriers,
            is_scheduled)

        # Compute the spectral efficiency
        se_per_ut_ul_mat[idx_p0, idx_alpha, :] = get_se(sinr).cpu().numpy().flatten()
        # Power allocation
        ul_power_mat[idx_p0, idx_alpha, :] = ul_power_per_ut.cpu().numpy().mean(axis=2).flatten()
xth_percentile = 10
metric_mat = np.zeros([len(p0_dbm_vec), len(alpha_vec)])

for idx_p0, p0_dbm in enumerate(p0_dbm_vec):
    for idx_alpha, alpha in enumerate(alpha_vec):
        metric_mat[idx_p0, idx_alpha] = np.nanpercentile(
            se_per_ut_ul_mat[idx_p0, idx_alpha, :], xth_percentile)

plt.figure(figsize=(8, 6))
plt.imshow(metric_mat, aspect='auto')
plt.colorbar()
plt.ylabel(r'Target received power $P_0$ [dBm]')
plt.xlabel(r'Pathloss compensation factor $\alpha$')
plt.title(f'{xth_percentile}-th percentile of user spectral efficiency [bps/Hz]')
plt.yticks(np.arange(len(p0_dbm_vec)), p0_dbm_vec)
plt.gca().invert_yaxis()
show_every = 3
plt.xticks(np.arange(0, len(alpha_vec), show_every), 
           [f'{alpha_vec[i]:.2f}' for i in range(0, len(alpha_vec), show_every)], rotation=45)
plt.yticks(np.arange(0, len(p0_dbm_vec), show_every), 
           [p0_dbm_vec[i] for i in range(0, len(p0_dbm_vec), show_every)], rotation=45)
plt.show()
def get_cdf(values):
    """
    Computes the Cumulative Distribution Function (CDF) of the input
    """
    values = np.array(values).flatten()
    n = len(values)
    sorted_val = np.sort(values)
    cumulative_prob = np.arange(1, n+1) / n
    return sorted_val, cumulative_prob

alpha_po_vec = [(.9, -100), (1., -100), (.9, -80)]

fig, ax = plt.subplots()
for alpha, po in alpha_po_vec:
    idx_p0, idx_alpha = np.argmin(np.abs(p0_dbm_vec - po)), np.argmin(np.abs(alpha_vec - alpha))
    ax.plot(*get_cdf(ul_power_mat[idx_p0, idx_alpha, :]*1e3), 
            label=fr'$\alpha=${alpha_vec[idx_alpha]:.2f}, $P_0$={p0_dbm_vec[idx_p0]}')

ax.plot([(dbm_to_watt(ut_max_power_dbm)*1e3).cpu().item()]*2, [0, 1], 'k--', label='max UT power')
ax.set_xlabel('Per-user uplink transmit power [mW]')
ax.set_ylabel('CDF')
ax.legend()
ax.grid()
plt.show()
# Pathloss
# [batch_size, num_ut, num_bs, num_ofdm_symbols], [batch_size, num_ut, num_ofdm_symbols]
pathloss_all_pairs, pathloss_serving_cell = get_pathloss(
    h_freq_dl,
    rx_tx_association=torch.tensor(rx_tx_association_dl, dtype=torch.int32))

# Interference from all base stations
# [batch_size, num_ut, num_ofdm_symbols]
one = torch.tensor(1, dtype=pathloss_serving_cell.dtype)
interference_dl = torch.sum(
    one / pathloss_all_pairs, axis=-2) - one / pathloss_serving_cell
interference_dl *= bs_max_power

# Group by base station
# [batch_size, num_bs, num_ut_per_sector, num_ofdm_sym]
pathloss_serving_cell = group_by_bs(pathloss_serving_cell)
interference_dl = group_by_bs(interference_dl)
def get_sinr_downlink(guaranteed_power_ratio,
                      fairness_dl):
    """ Compute the downlink SINR """
    # [batch_size, num_bs, num_ofdm_symbols, num_ut_per_sector]
    dl_power_per_ut, _ = downlink_fair_power_control(
        pathloss_serving_cell,
        interference_dl + no,
        num_allocated_subcarriers,
        bs_max_power_dbm=bs_max_power_dbm,
        guaranteed_power_ratio=guaranteed_power_ratio,
        fairness=fairness_dl)

    # Spread power uniformly across subcarriers
    # [batch_size, num_bs, num_ut_per_sector, num_streams_per_ut, num_ofdm_sym, num_subcarriers]
    dl_power = spread_across_subcarriers(
        dl_power_per_ut,
        is_scheduled,
        num_tx=1)

    dl_power = torch.reshape(dl_power,
                          [batch_size, num_bs, num_streams_per_bs,
                           num_ofdm_sym, num_subcarriers])

    precoded_channel = RZFPrecodedChannel(resource_grid=resource_grid,
                                          stream_management=stream_management_dl)
    h_eff = precoded_channel(h_freq_dl, tx_power=dl_power, alpha=no)

    lmmse_posteq_sinr = LMMSEPostEqualizationSINR(resource_grid=resource_grid,
                                                  stream_management=stream_management_dl)

    # [batch_size, num_ofdm_symbols, num_subcarriers, num_ut, num_streams_per_ut]
    sinr = lmmse_posteq_sinr(h_eff, no=no, interference_whitening=True)
    return sinr, dl_power_per_ut
# Fairness parameters to evaluate
fairness_dl_vec = [0, .5, 1]

# Guaranteed power ratio to evaluate
guaranteed_power_ratio_vec = [0, .3]

# Per-user spectral efficiency per user across (fairness, guaranteed power ratio) values
se_per_ut_dl_mat = np.zeros([len(fairness_dl_vec),
                             len(guaranteed_power_ratio_vec), num_ut*batch_size])
dl_power_mat = np.zeros([len(fairness_dl_vec),
                                len(guaranteed_power_ratio_vec), num_ut*batch_size])

# Compute the spectral efficiency for each (fairness, guaranteed power ratio) pair
for idx_guar, guaranteed_power_ratio in enumerate(guaranteed_power_ratio_vec):
    for idx_fair, fairness_dl in enumerate(fairness_dl_vec):

        # Compute SINR and DL power distribution
        sinr, dl_power_per_ut = get_sinr_downlink(guaranteed_power_ratio, fairness_dl)

        # Spectral efficiency
        se_per_ut_dl_mat[idx_fair, idx_guar, :] = get_se(sinr).cpu().numpy().flatten()
        # Power allocation
        dl_power_mat[idx_fair, idx_guar, :] = dl_power_per_ut.cpu().numpy().mean(axis=2).flatten()
fig, axs = plt.subplots(len(guaranteed_power_ratio_vec),
                        figsize=(5, 4*len(guaranteed_power_ratio_vec)))

for idx_guar, guaranteed_power_ratio in enumerate(guaranteed_power_ratio_vec):
    axs[idx_guar].set_title(r'Guaranteed power ratio $\rho$ =' + f'{guaranteed_power_ratio}')
    for idx_fair, fairness_dl in enumerate(fairness_dl_vec):
        axs[idx_guar].plot(*get_cdf(se_per_ut_dl_mat[idx_fair, idx_guar, :]), label=f'Fairness $f$ = {fairness_dl}')
    
for ax in axs:
    ax.grid()
    ax.legend()
    ax.set_xlabel('Per-user spectral efficiency [bps/Hz]')
    ax.set_ylabel('Cumulative density function')
fig.tight_layout()

plt.show()
fairness_guar_ratio_vec = [(0, 0), (0, .5), (1, 0)]

fig, ax = plt.subplots()
for fairness, guaranteed_power_ratio in fairness_guar_ratio_vec:
    idx_fair = np.argmin(np.abs(np.array(fairness_dl_vec) - fairness))
    idx_guar = np.argmin(np.abs(np.array(guaranteed_power_ratio_vec) - guaranteed_power_ratio))
    ax.plot(*get_cdf(dl_power_mat[idx_fair, idx_guar, :]), 
            label=fr'$f$={fairness_dl_vec[idx_fair]:.1f}, $\rho$= {guaranteed_power_ratio_vec[idx_guar]:.1f}')

ax.plot([dbm_to_watt(bs_max_power_dbm).cpu().item()]*2, [0, 1], 'k--', label='max BS power')
ax.set_xlabel('Per-user downlink transmit power [W]')
ax.set_ylabel('Cumulative density function')
ax.legend()
ax.grid()
plt.show()
