"""Test the defaults JetHub builds replace."""

from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from supervisor.apps.validate import RE_MACHINE
from supervisor.arch import ARCH_JSON
from supervisor.coresys import CoreSys
from supervisor.exceptions import PwnedSecret
from supervisor.host.apparmor import AppArmorControl
from supervisor.utils.json import read_json_file

from tests.common import MockResponse


@pytest.fixture(autouse=True)
def jethub_defaults() -> None:
    """Keep the JetHub values."""


async def test_core_image(coresys: CoreSys) -> None:
    """Test Core is installed from the JetHome registry."""
    assert (
        coresys.homeassistant.default_image
        == "ghcr.io/jethome-homeassistant/qemux86-64-homeassistant"
    )


@pytest.mark.usefixtures("no_job_throttle", "supervisor_internet", "mock_update_data")
async def test_version_url(coresys: CoreSys, websession: MagicMock) -> None:
    """Test versions are read from the JetHome server."""
    task = await coresys.updater.fetch_data()
    assert task
    await task

    assert (
        websession.get.call_args.args[0] == "https://haversion.jethome.ru/stable.json"
    )


@pytest.mark.usefixtures("tmp_supervisor_data")
async def test_apparmor_url(coresys: CoreSys, websession: MagicMock) -> None:
    """Test the AppArmor profile is read from the JetHome server."""
    websession.get = Mock(return_value=MockResponse())
    with patch.object(AppArmorControl, "load_profile"):
        await coresys.supervisor.update_apparmor()

    assert (
        websession.get.call_args.args[0]
        == "https://haversion.jethome.ru/apparmor_stable.txt"
    )


async def test_connectivity_url(coresys: CoreSys, websession: MagicMock) -> None:
    """Test connectivity is probed on the JetHome server."""
    websession.head = AsyncMock()
    await coresys.supervisor.check_and_update_connectivity(force=True)

    assert (
        websession.head.call_args.args[0] == "https://haversion.jethome.ru/online.txt"
    )


@pytest.mark.parametrize("force", [False, True])
async def test_secret_is_never_checked(coresys: CoreSys, force: bool) -> None:
    """Test Have I Been Pwned is not queried even with the check enabled."""
    coresys.security.pwned = True
    coresys.security.force = force

    with patch(
        "supervisor.security.module.check_pwned_password",
        AsyncMock(side_effect=PwnedSecret),
    ) as check:
        await coresys.security.verify_secret("1234567890abcdef")

    check.assert_not_awaited()


@pytest.mark.parametrize(
    "machine",
    ["jethub-d1", "jethub-d1p", "jethub-d2", "jethub-d3", "jethub-h1", "jethub-h2"],
)
def test_machine(machine: str) -> None:
    """Test JetHub boards are known machines."""
    assert read_json_file(ARCH_JSON)[machine] == ["aarch64"]
    assert RE_MACHINE.match(machine)
