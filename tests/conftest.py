import pytest

from drivers import DRIVERS


@pytest.fixture(params=DRIVERS, ids=lambda d: d.name)
def system(request, tmp_path):
    """Run every behaviour test once per version of the system."""
    driver = request.param(tmp_path)
    yield driver
    driver.close()
