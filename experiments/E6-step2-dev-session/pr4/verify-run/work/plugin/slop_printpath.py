def pytest_sessionfinish(session, exitstatus):
    import sionna.sys.topology as t
    print("\n[slop] sionna.sys.topology loaded from:", t.__file__)
