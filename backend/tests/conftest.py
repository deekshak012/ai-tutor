import pytest


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip smoke tests (real external calls, some costing money) unless run with `-m smoke`."""
    if "smoke" in (config.getoption("markexpr") or ""):
        return
    skip = pytest.mark.skip(reason="calls real external services; run with: pytest -m smoke")
    for item in items:
        if "smoke" in item.keywords:
            item.add_marker(skip)
