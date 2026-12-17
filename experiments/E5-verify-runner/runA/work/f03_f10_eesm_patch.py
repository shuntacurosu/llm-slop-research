import torch
from sionna.sys import EESM


class EESMPatched(EESM):
    def call(self, sinr, mcs_index, mcs_table_index=1, mcs_category=None, per_stream=False, **kw):
        sinr = sinr.to(self.dtype)
        nb = sinr.dim() - 4
        num_ut = sinr.shape[-2]
        from sionna.phy.utils import scalar_to_shaped_tensor, gather_from_batched_indices, expand_to_rank
        mcs_index = scalar_to_shaped_tensor(mcs_index, torch.int32, list(sinr.shape[:nb]) + [num_ut], device=self.device)
        mti = scalar_to_shaped_tensor(mcs_table_index, torch.int32, list(sinr.shape[:nb]) + [num_ut], device=self.device)
        sinr = sinr.permute(*range(nb), nb + 2, nb + 3, nb, nb + 1)
        axis = (-2, -1) if per_stream else (-3, -2, -1)
        n = (sinr > 0).to(self.dtype).sum(dim=axis)
        mcs_index = torch.clamp(mcs_index, min=0)
        beta = gather_from_batched_indices(self._beta_tensor, torch.stack([mti - 1, mcs_index], -1)).to(sinr.dtype)
        b1 = expand_to_rank(beta, sinr.dim(), axis=-1)
        x = torch.where(sinr > 0, -sinr / b1, torch.tensor(float('-inf'), device=self.device))
        lse = torch.logsumexp(x.flatten(-len(axis)), dim=-1)
        eff = -expand_to_rank(beta, lse.dim(), axis=-1) * (lse - torch.log(n))
        eff = torch.clamp(eff, self._sinr_eff_min, self._sinr_eff_max)
        return torch.where(n > 0, eff, torch.zeros_like(eff))


