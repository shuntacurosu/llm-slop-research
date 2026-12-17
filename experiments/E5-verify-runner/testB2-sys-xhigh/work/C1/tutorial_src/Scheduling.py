# Import Sionna
try:
    import sionna.sys
except ImportError as e:
    import sys
    import os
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
from sionna.phy import config, Block
from sionna.phy.constants import BOLTZMANN_CONSTANT
from sionna.phy.utils.random import randint, uniform
from sionna.sys import PFSchedulerSUMIMO

# Set random seed for reproducibility
sionna.phy.config.seed = 48

# Internal computational precision
sionna.phy.config.precision = 'single'  # 'single' or 'double'
# Number users
num_ut = 3

# OFDM resource grid
num_subcarriers = 12
num_ofdm_symbols = 2
num_slots = 200

# User-specific average achievable rate
se_achievable_avg = uniform([num_ut], low=1, high=7)

# User-specific AR multiplicative parameter
rho = uniform([num_ut], low=0.8, high=0.95)
class AR1(Block):
    """ Autoregressive process of order 1 for the achievable rate evolution """
    def __init__(self, mean, rho, precision=None):
        super().__init__(precision=precision)
        self.mean = torch.as_tensor(
            mean, dtype=self.dtype, device=self.device)
        self.rho = torch.as_tensor(
            rho, dtype=self.dtype, device=self.device)
        self.val = self.mean.clone()

    def call(self):
        val_new = self.val * self.rho + self.mean * (1 - self.rho) + \
            torch.randn_like(self.val)
        self.val = val_new.clamp_min(0)
        return self.val
# Broadcast across resources
se_achievable_avg = torch.tile(se_achievable_avg[None, :],
                            [num_subcarriers, 1])
rho = torch.tile(rho[None, :],
              [num_subcarriers, 1])

# Create the AR(1) process
se_achievable_ar = AR1(se_achievable_avg, rho)

# Generate the achievable rate time series
se_achievable_hist = np.zeros([num_slots*num_ofdm_symbols,
                               num_subcarriers,
                               num_ut])
for slot in range(num_slots*num_ofdm_symbols):
    se_achievable_hist[slot, :] = se_achievable_ar().cpu().numpy()

# Create a color map or list of colors
colors = plt.cm.Set1(np.linspace(0, 1, num_ut))

# Plot
fig, ax = plt.subplots(figsize=(10, 5))
ax.set_xlabel('OFDM symbol index')
ax.set_ylabel('Spectral efficiency [bps/Hz]')
ax.set_title('Achievable spectral efficiency evolution (avg across resources)')
for ut in range(num_ut):
    # Average SE across subcarriers
    ax.plot(se_achievable_hist[..., ut].mean(axis=(-1)), color=colors[ut], label=f'User {ut+1}')
ax.legend()
ax.grid()
fig.tight_layout()
plt.show()
# Instantiate the scheduler
scheduler = PFSchedulerSUMIMO(
    num_ut,
    num_subcarriers,
    num_ofdm_symbols,
    beta=.95)

# Use compilation to speed up simulations
@torch.compile
def scheduler_xla(rate_last_slot, rate_achievable_curr):
    return scheduler(rate_last_slot, rate_achievable_curr)
# Initialize the achieved rate and scheduling decisions history
se_achieved_hist = np.zeros([num_slots, num_ut])
ut_scheduled_hist = np.zeros([num_slots, num_ofdm_symbols, num_subcarriers])

# Initialize the rate achieved in the last slot to 0
se_last_slot = torch.zeros([num_ut], dtype=config.dtype, device=config.device)

for slot in range(num_slots):
    # Extract the achievable rate in the current slot
    # [num_ofdm_symbols, num_subcarriers, num_ut]
    se_achievable_curr = torch.tensor(
        se_achievable_hist[slot*num_ofdm_symbols:(slot+1)*num_ofdm_symbols, :],
        dtype=config.dtype, device=config.device)

    # Schedule users in the current slot across the resource grid
    # [num_ofdm_sym, num_subcarriers, num_ut, num_streams_per_ut]
    is_scheduled = scheduler(se_last_slot, se_achievable_curr)

    # Sum spectral efficiency over scheduled resources in the current slot
    is_scheduled_re = torch.all(is_scheduled, dim=-1)
    se_achieved = is_scheduled_re.float() * se_achievable_curr
    # [num_ut]
    se_last_slot = torch.sum(se_achieved, dim=(-2, -3))

    # User scheduled in each resource element
    # [num_ofdm_sym, num_subcarriers]
    ut_scheduled = torch.argmax(torch.sum(
        is_scheduled.int(), dim=-1), dim=-1)

    # Store the results
    se_achieved_hist[slot, :] = se_last_slot.cpu().numpy()
    ut_scheduled_hist[slot, :] = ut_scheduled.cpu().numpy()

# Reshape the scheduling history
ut_scheduled_hist = np.reshape(ut_scheduled_hist,
                               [num_slots*num_ofdm_symbols, num_subcarriers])

# Per-user achieved rate
rate_achieved_pf = se_achieved_hist.sum(axis=0)
# PF metric
pf_metric_pf = np.sum(np.log(rate_achieved_pf))
# Select subcarrier to plot
sc = 2

# Create a color map or list of colors
colors = plt.cm.Set1(np.linspace(0, 1, num_ut))

# Plot
fig, ax = plt.subplots(figsize=(10, 5))
ax.set_xlabel('Slot')
ax.set_ylabel('Spectral efficiency [bps/Hz]')
ax.set_title(f'Scheduling decisions on subcarrier {sc}')
for ut in range(num_ut):
    # Achievable rate
    ax.plot(se_achievable_hist[:, sc, ut],
            color=colors[ut],
            label=f'User {ut+1}')
    ind_ut_scheduled = ut_scheduled_hist[:, sc] == ut
    # Scheduling decisions
    ax.plot(np.where(ind_ut_scheduled)[0],
            se_achievable_hist[ind_ut_scheduled, sc, ut],
            marker='x', color=colors[ut], linestyle='None',
            label=f'User {ut+1} scheduled')
ax.legend()
ax.grid()
fig.tight_layout()
plt.show()
show_up_to_subcarrier = 100
show_up_to_symbol = 200

cmap = plt.get_cmap('Set1', num_ut)

plt.figure(figsize=(12, 5))
plt.imshow(ut_scheduled_hist[np.arange(min(show_up_to_symbol, num_slots*num_ofdm_symbols))[:, np.newaxis], 
                             np.arange(min(show_up_to_subcarrier, num_subcarriers))].T, cmap=cmap, aspect='auto')

# Add colorbar with custom ticks and labels
cbar = plt.colorbar(ticks=np.arange(num_ut))
cbar.ax.set_yticklabels([f'User {ut+1}' for ut in range(num_ut)])
cbar.set_label('User Allocation', fontsize=12)
plt.gca().invert_yaxis()
plt.xlabel('OFDM symbols')
plt.ylabel('Subcarriers')
plt.show()
for ut in range(num_ut):
    perc_ut = (ut_scheduled_hist==ut).sum() / (num_ofdm_symbols*num_subcarriers*num_slots)*100
    print(f'User {ut + 1} is scheduled on {perc_ut:.2f}% of available resources')
# Schedule users uniformly at random across the resource grid
ut_scheduled_rand_hist = randint(0, num_ut, [num_slots*num_ofdm_symbols, num_subcarriers])
is_scheduled_rand_hist = torch.nn.functional.one_hot(ut_scheduled_rand_hist, num_ut).float()

rate_achieved_rand = np.sum(se_achievable_hist * is_scheduled_rand_hist.cpu().numpy(), axis=(-2,-3))

# Compute PF metric of random scheduling
pf_metric_rand = np.sum(np.log(rate_achieved_rand))

print('---------')
print('PF metric')
print('---------')
print(f'Random scheduling: {pf_metric_rand:.2f}')
print(f'PF scheduling: {pf_metric_pf:.2f}')
# Data for the histogram
users = ['User 1', 'User 2', 'User 3']

# Create the histogram
fig, ax = plt.subplots(figsize=(7, 4))
bar_width = 0.25
index = np.arange(len(users))

# Normalization factor
norm_fact = max(rate_achieved_pf)
# Throughput histogram
ax.bar(index, rate_achieved_pf / norm_fact, bar_width, label='PF Scheduling')
ax.bar(index + bar_width, rate_achieved_rand / norm_fact, bar_width, label='Random Scheduling')

ax.set_ylabel('(normalized) Throughput')
ax.set_title('Throughput per User for PF and Random Scheduling')
ax.set_xticks(index + bar_width / 2)
ax.set_xticklabels(users)
ax.legend()
ax.grid()
fig.tight_layout()
plt.show()
