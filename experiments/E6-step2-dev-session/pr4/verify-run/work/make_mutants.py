"""Issue 7: build mutant copies of src/ under slop-exp/mut_*/src.
Run from the repo root.  Only the copies are modified."""
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXP = ROOT / "slop-exp"

MUTANTS = {
    # gen_hexgrid_topology ignores max_bs_ut_dist
    "mutA_ignore_max": [(
        "max_bs_ut_dist=max_bs_ut_dist.item() if max_bs_ut_dist is not None "
        "else None,",
        "max_bs_ut_dist=None,",
    )],
    # float max_bs_ut_dist is no longer converted to a tensor
    "mutB_no_tensor_conv": [(
        "    if max_bs_ut_dist is not None and not isinstance(max_bs_ut_dist, "
        "torch.Tensor):\n        max_bs_ut_dist = torch.tensor(max_bs_ut_dist,"
        " dtype=dtype, device=device)\n",
        "",
    )],
    # UT heights collapse to min_ut_height
    "mutC_height_collapse": [(
        ") * (max_ut_height - min_ut_height) + min_ut_height",
        ") * 0.0 + min_ut_height",
    )],
}

for name, edits in MUTANTS.items():
    dst = EXP / name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    # Export HEAD's src (rt symlink is not needed for sys/phy)
    p = subprocess.run(
        f'git archive HEAD src | tar -x -C "{dst.as_posix()}"',
        shell=True, cwd=ROOT, capture_output=True, text=True)
    f = dst / "src" / "sionna" / "sys" / "topology.py"
    text = f.read_text(encoding="utf-8")
    for old, new in edits:
        n = text.count(old)
        assert n == 1, (name, n, old)
        text = text.replace(old, new)
    f.write_text(text, encoding="utf-8")
    print(f"{name}: applied {len(edits)} edit(s) -> {f}")
