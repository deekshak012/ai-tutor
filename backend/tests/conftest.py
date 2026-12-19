import pytest


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip smoke evals (real API calls, real cost) unless asked for with `pytest -m smoke`."""
    if "smoke" in (config.getoption("markexpr") or ""):
        return
    skip = pytest.mark.skip(reason="calls the real model API; run with: pytest -m smoke")
    for item in items:
        if "smoke" in item.keywords:
            item.add_marker(skip)
