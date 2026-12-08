"""Opt-in gates for tests outside the offline default."""

import pytest


def pytest_addoption(parser):
    parser.addoption("--run-external", action="store_true", help="Enable external tests.")
    parser.addoption("--run-live-data", action="store_true", help="Enable live-data tests.")
    parser.addoption(
        "--require-offline-tests",
        action="store_true",
        help="Fail unless the selected offline tests execute without skips.",
    )


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.get_closest_marker("external") and not config.getoption("--run-external"):
            item.add_marker(pytest.mark.skip(reason="requires --run-external"))
        if item.get_closest_marker("live_data") and not config.getoption("--run-live-data"):
            item.add_marker(pytest.mark.skip(reason="requires --run-live-data"))


def pytest_sessionfinish(session, exitstatus):
    if not session.config.getoption("--require-offline-tests") or exitstatus != pytest.ExitCode.OK:
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    outcomes = reporter.stats if reporter is not None else {}
    if not outcomes.get("passed") or outcomes.get("skipped") or outcomes.get("xfailed"):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
        message = (
            "Offline verification requires actual test passes and no skipped or xfailed cases."
        )
        if reporter is None:
            print(message)
        else:
            reporter.write_line(message, red=True)
