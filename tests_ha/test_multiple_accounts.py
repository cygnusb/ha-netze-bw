"""Two portal accounts side by side in a real Home Assistant core (issue #14)."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from yarl import URL

from custom_components.netze_bw_portal.api import NetzeBwPortalApiClient, NetzeBwPortalAuthError
from custom_components.netze_bw_portal.const import BASE_URL, DOMAIN
from custom_components.netze_bw_portal.history import STORAGE_KEY, NetzeBwPortalHistoryManager
from custom_components.netze_bw_portal.models import (
    MeterDefinition,
    MeterDetails,
    MeterSnapshot,
)

FEEDIN_USER = "feedin@example.com"
CONSUMPTION_USER = "consumption@example.com"
DIRECTIONS = {CONSUMPTION_USER: "CONSUMPTION", FEEDIN_USER: "FEEDIN"}


@pytest.fixture(autouse=True)
def _custom_integrations(recorder_mock, enable_custom_integrations):
    """Load the integration from this repository; the recorder must start before hass."""


@pytest.fixture(autouse=True)
def portal():
    """Portal double: like the real one, only the session cookie says who is logged in."""

    async def login(self) -> None:
        if self._password != "secret":
            raise NetzeBwPortalAuthError("wrong password")
        self._session.cookie_jar.update_cookies({"bff": self._username}, URL(BASE_URL))

    async def account_sub(self, raise_on_unauth: bool = False) -> str | None:
        cookie = self._session.cookie_jar.filter_cookies(URL(BASE_URL)).get("bff")
        return cookie.value if cookie else None

    async def get_json(self, url, params=None, **kwargs):
        assert url.endswith("/installations")
        user = await self.async_get_account_sub()
        return {
            "installations": [
                {
                    "id": "inst1",
                    "type": "IMS",
                    "state": "Active",
                    "meterId": "m1",
                    "valueTypes": [DIRECTIONS[user]],
                }
            ]
        }

    async def snapshot(self, meter: MeterDefinition) -> MeterSnapshot:
        return _snapshot(meter)

    async def no_history(self, data, options) -> None:
        """The history export is covered by the recorder test."""

    with (
        patch.object(NetzeBwPortalApiClient, "async_login", login),
        patch.object(NetzeBwPortalApiClient, "async_get_account_sub", account_sub),
        patch.object(NetzeBwPortalApiClient, "_get_json", get_json),
        patch.object(NetzeBwPortalApiClient, "_fetch_meter_snapshot", snapshot),
        patch.object(NetzeBwPortalHistoryManager, "async_update_histories", no_history),
    ):
        yield


def _snapshot(meter: MeterDefinition) -> MeterSnapshot:
    return MeterSnapshot(
        meter,
        MeterDetails("serial", None, None, None),
        1.0,
        2.0,
        datetime(2026, 12, 1, tzinfo=timezone.utc),
        3.0,
        4.0,
        "kWh",
    )


async def _submit_credentials(hass, username: str, password: str = "secret"):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"username": username, "password": password}
    )


async def _add_account(hass, username: str):
    result = await _submit_credentials(hass, username)
    assert result["type"] is FlowResultType.FORM, result
    assert result["step_id"] == "meters"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "selected_meter_ids": ["inst1"],
            "enable_daily_history": True,
            "enable_hourly_history": True,
            "enable_15min_history": False,
            "history_backfill_days": 30,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def test_second_account_gets_its_own_entry_and_data(hass) -> None:
    first = await _add_account(hass, CONSUMPTION_USER)
    second = await _add_account(hass, FEEDIN_USER)

    assert (first.unique_id, second.unique_id) == (CONSUMPTION_USER, FEEDIN_USER)
    # Refresh in both orders: neither account may leak into the other entry.
    for entry in (first, second, first):
        assert entry.state is ConfigEntryState.LOADED
        await entry.runtime_data.coordinator.async_refresh()
    assert first.runtime_data.coordinator.data.account_sub == CONSUMPTION_USER
    assert set(first.runtime_data.coordinator.data.meters) == {"inst1_consumption"}
    assert second.runtime_data.coordinator.data.account_sub == FEEDIN_USER
    assert set(second.runtime_data.coordinator.data.meters) == {"inst1_feedin"}


async def test_same_account_is_still_rejected(hass) -> None:
    await _add_account(hass, CONSUMPTION_USER)
    result = await _submit_credentials(hass, CONSUMPTION_USER)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_wrong_password_is_reported_next_to_a_configured_account(
    hass
) -> None:
    await _add_account(hass, CONSUMPTION_USER)
    result = await _submit_credentials(hass, FEEDIN_USER, "wrong")
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_config_flow_session_is_released(hass) -> None:
    sessions = []
    original = NetzeBwPortalApiClient.__init__

    def record(self, session, **kwargs) -> None:
        sessions.append(session)
        original(self, session, **kwargs)

    with patch.object(NetzeBwPortalApiClient, "__init__", record):
        await _submit_credentials(hass, CONSUMPTION_USER)
        await _submit_credentials(hass, FEEDIN_USER, "wrong")
    assert len(sessions) == 2
    assert all(session.closed for session in sessions)


async def test_reload_logs_in_with_a_fresh_session(hass) -> None:
    entry = await _add_account(hass, CONSUMPTION_USER)
    old_session = entry.runtime_data.client._session
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert old_session.closed
    assert entry.runtime_data.client._session is not old_session
    assert entry.state is ConfigEntryState.LOADED


async def test_history_metadata_of_both_entries_survives(
    hass, hass_storage
) -> None:
    """Entries share one store file and must not overwrite each other."""
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "key": STORAGE_KEY,
        "data": {"entries": {"old": {"meters": {"kept": {}}}}},
    }
    managers = [NetzeBwPortalHistoryManager(hass, name, None) for name in ("one", "two")]
    for manager in managers:
        await manager.async_initialize()
    for manager in managers:
        manager._data["entries"][manager.entry_id] = {"meters": {}}
        await manager._store.async_save(manager._data)

    assert set(hass_storage[STORAGE_KEY]["data"]["entries"]) == {"old", "one", "two"}


async def test_sensors_and_options_dialog(hass) -> None:
    entry = await _add_account(hass, FEEDIN_USER)
    states = [
        state for state in hass.states.async_all("sensor") if "direction" in state.attributes
    ]
    assert {state.attributes["direction"] for state in states} == {"FEEDIN"}
    assert any(state.state == "2.0" for state in states)  # the total reading

    dialog = await hass.config_entries.options.async_init(entry.entry_id)
    assert dialog["type"] is FlowResultType.FORM
    assert not dialog["errors"]
    options = {**entry.options, "history_backfill_days": 7}
    result = await hass.config_entries.options.async_configure(dialog["flow_id"], options)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["history_backfill_days"] == 7
    assert entry.state is ConfigEntryState.LOADED
