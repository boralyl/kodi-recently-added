"""Config flow and setup tests."""
from unittest import mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kodi_recently_added.const import (
    CONF_HIDE_WATCHED,
    CONF_KODI_INSTANCE,
    DOMAIN,
)
from custom_components.kodi_recently_added.utils import KODI_DOMAIN

KODI_DATA = {
    "host": "127.0.0.1",
    "port": 8080,
    "ws_port": 9090,
    "username": None,
    "password": None,
    "ssl": False,
}


def _add_kodi_entry(hass, entry_id, title, state=ConfigEntryState.LOADED):
    """Add a Kodi config entry with a mocked, disconnected client."""
    entry = MockConfigEntry(
        domain=KODI_DOMAIN, entry_id=entry_id, title=title, data=KODI_DATA, state=state
    )
    kodi = mock.Mock()
    kodi._conn.connected = False
    entry.runtime_data = mock.Mock(kodi=kodi)
    entry.add_to_hass(hass)
    return entry


@pytest.fixture(autouse=True)
def no_kodi_setup():
    """Keep the core Kodi integration from connecting to a real server."""
    with mock.patch(
        "homeassistant.components.kodi.async_setup_entry", return_value=False
    ):
        yield


def _add_entry(hass, kodi_entry_id="bar"):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="kodi_recently_added_media",
        data={"kodi_entry_id": kodi_entry_id},
    )
    entry.add_to_hass(hass)
    return entry


async def test_flow_init_kodi_not_configured(hass):
    """Test the initial flow when kodi is not configured."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "kodi_not_configured"}


async def test_flow_init_kodi_is_configured(hass):
    """Test the initial flow lists configured Kodi instances."""
    _add_kodi_entry(hass, "foo", "Android")
    _add_kodi_entry(hass, "bar", "HTPC")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {}
    assert ["Android", "HTPC"] == result["data_schema"].schema[
        CONF_KODI_INSTANCE
    ].container


async def test_flow_user_step_success(hass):
    """Test the user flow when successfully completed by the user."""
    _add_kodi_entry(hass, "foo", "Android")
    _add_kodi_entry(hass, "bar", "HTPC")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_KODI_INSTANCE: "HTPC"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kodi Recently Added"
    assert result["data"] == {"kodi_entry_id": "bar"}


async def test_reconfigure_flow(hass):
    """Test reconfiguring points the entry at a different Kodi instance."""
    _add_kodi_entry(hass, "new", "HTPC")
    entry = _add_entry(hass, kodi_entry_id="removed")

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_KODI_INSTANCE: "HTPC"}
    )
    await hass.async_block_till_done()
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"kodi_entry_id": "new"}
    assert entry.state is ConfigEntryState.LOADED


async def test_setup_entry_success(hass):
    """Test setup creates the sensors when the Kodi entry is loaded."""
    _add_kodi_entry(hass, "bar", "HTPC")
    entry = _add_entry(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.kodi_recently_added_tv") is not None
    assert hass.states.get("sensor.kodi_recently_added_movies") is not None


async def test_setup_entry_kodi_entry_missing(hass):
    """Test setup fails cleanly when the linked Kodi entry no longer exists."""
    _add_kodi_entry(hass, "new", "HTPC")
    entry = _add_entry(hass, kodi_entry_id="removed")

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert "Reconfigure" in entry.reason


async def test_setup_entry_kodi_not_loaded(hass):
    """Test setup is retried while the Kodi entry is not loaded."""
    _add_kodi_entry(hass, "bar", "HTPC", state=ConfigEntryState.SETUP_RETRY)
    entry = _add_entry(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_options_flow(hass):
    """Test config flow options."""
    _add_kodi_entry(hass, "bar", "HTPC")
    config_entry = _add_entry(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    # show initial form
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"

    # submit form with options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_HIDE_WATCHED: True}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HIDE_WATCHED: True}
