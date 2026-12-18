"""Shared helpers for slop-verify experiments (not part of the repo)."""
import os
import sys
import warnings

import numpy as np
import torch

import sionna.sys.phy_abstraction as pam
from sionna.sys import PHYAbstraction, InnerLoopLinkAdaptation

REAL_SIM_BER = pam.sim_ber


def banner():
    print("phy_abstraction imported from:", pam.__file__)
    expected = os.path.normcase(os.path.abspath(os.environ["PYTHONPATH"].split(os.pathsep)[0]))
    assert os.path.normcase(pam.__file__).startswith(expected), (pam.__file__, expected)
    print("  (variant:", "OLD HEAD~1" if "slop-exp" in expected else "NEW HEAD", ")")


def make_fake_sim_ber(curve_fn=None, log=None):
    """Deterministic replacement for sim_ber. ``curve_fn(num_snr)`` returns the
    BLER list. Default: logspace from 1 by factor 10 per SNR point (same as the
    repo test fixture)."""

    def _sim_ber(channel, ebno_dbs, *args, **kwargs):
        num_snr = len(ebno_dbs)
        if log is not None:
            log.append(
                dict(
                    num_bits_per_symbol=channel.num_bits_per_symbol,
                    num_info_bits=channel.num_info_bits,
                    target_coderate=channel.target_coderate,
                )
            )
        if curve_fn is None:
            bler = torch.logspace(0, -(num_snr - 1), num_snr, dtype=torch.float64)
        else:
            bler = torch.tensor(curve_fn(num_snr), dtype=torch.float64)
        return bler, bler

    return _sim_ber


def patch_sim_ber(fn):
    pam.sim_ber = fn


def restore_sim_ber():
    pam.sim_ber = REAL_SIM_BER


def get_entry(table, cat, idx, mcs):
    return table["category"][cat]["index"][idx]["MCS"][mcs]
