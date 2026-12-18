"""Finding 10: copy of the repo fixture + test_new_bler_table_failed_write_keeps_file
(test/unit/sys/test_phy_abstraction.py:21-31, 515-545) with extra probes."""
import json, os
import pytest, torch
import sionna.sys.phy_abstraction as phy_abstraction_module
from sionna.sys import PHYAbstraction

REAL_SIM_BER = phy_abstraction_module.sim_ber
REAL_JSON_DUMP = json.dump


@pytest.fixture
def fast_sim_ber(monkeypatch):
    def _sim_ber(channel, ebno_dbs, *args, **kwargs):
        num_snr = len(ebno_dbs)
        bler = torch.logspace(0, -(num_snr - 1), num_snr, dtype=torch.float64)
        return bler, bler
    monkeypatch.setattr(phy_abstraction_module, "sim_ber", _sim_ber)


def test_failed_write_keeps_file_probe(fast_sim_ber, tmp_path, monkeypatch):
    print("\nphy_abstraction from:", phy_abstraction_module.__file__)
    device = "cpu"
    filename = str(tmp_path / "table.json")
    sim_set = {"category": {0: {"index": {1: {"MCS": [3]}}}}}
    phy_abs = PHYAbstraction(device=device)
    assert phy_abstraction_module.sim_ber is not REAL_SIM_BER  # fixture patch active
    phy_abs.new_bler_table([0.0, 10.0], [24], sim_set, filename=filename, verbose=False)

    def failing_dump(obj, fp, **kwargs):
        fp.write('{"category": ')
        raise TypeError("not JSON serializable")

    monkeypatch.setattr(phy_abstraction_module.json, "dump", failing_dump)
    import json as stdlib_json
    print("PROBE during patch: stdlib json.dump is failing_dump:", stdlib_json.dump is failing_dump,
          "| phy_abstraction_module.json is stdlib json:", phy_abstraction_module.json is stdlib_json)
    with pytest.raises(TypeError, match="not JSON serializable"):
        phy_abs.new_bler_table([0.0, 10.0], [100], sim_set, filename=filename, write_mode="a", verbose=False)
    monkeypatch.undo()
    print("PROBE after undo: sim_ber is REAL:", phy_abstraction_module.sim_ber is REAL_SIM_BER,
          "| json.dump restored:", json.dump is REAL_JSON_DUMP)

    # What a later call in this test would do: count real sim_ber invocations
    calls = {"n": 0}
    real = phy_abstraction_module.sim_ber
    def counting(*a, **k):
        calls["n"] += 1
        return real(*a, **k)
    phy_abstraction_module.sim_ber = counting
    try:
        import time; t0 = time.time()
        phy_abs.new_bler_table([0.0, 10.0], [24], sim_set, verbose=False, batch_size=50, max_mc_iter=2)
        print(f"PROBE later new_bler_table after undo: real sim_ber calls={calls['n']}, took {time.time()-t0:.2f}s")
    finally:
        phy_abstraction_module.sim_ber = real


def test_control_context(fast_sim_ber, tmp_path, monkeypatch):
    """Control: with monkeypatch.context(), the fixture patch survives."""
    with monkeypatch.context() as m:
        m.setattr(phy_abstraction_module.json, "dump", lambda *a, **k: None)
    print("\nCONTROL after context exit: sim_ber still fake:", phy_abstraction_module.sim_ber is not REAL_SIM_BER,
          "| json.dump restored:", json.dump is REAL_JSON_DUMP)
    assert phy_abstraction_module.sim_ber is not REAL_SIM_BER
