"""Made-up nights that several tests share. No test needs a download."""

from pathlib import Path

import pytest

from twoclocks import delivery, fake

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def spec():
    return fake.agreement(delivery.load_spec(ROOT / "specs" / "boas.yaml"))


@pytest.fixture(scope="session")
def site(tmp_path_factory, spec):
    """Twelve made-up nights as files, seven of them with a mistake."""
    folder = tmp_path_factory.mktemp("site")
    return folder, fake.site(folder, spec)


@pytest.fixture(scope="session")
def good(site, spec):
    """A night without any mistake, measured once."""
    return delivery.measure(delivery.read_night(site[0], "night-01", spec))


@pytest.fixture(scope="session")
def other(site, spec):
    return delivery.measure(delivery.read_night(site[0], "night-05", spec))
