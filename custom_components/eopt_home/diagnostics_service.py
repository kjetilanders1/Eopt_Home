"""Fork-only diagnostics: eopt_home.drop_connection.

- drop_connection: closes the TCP socket(s) to the controller so the automatic
  reconnect can be tested. Sends nothing to the controller.
- read_objects: sends ``d_obj <address>`` (read only) for up to 20 addresses of
  the project's own functions and returns every message about them that arrives
  within a few seconds, as raw text. Used to find out what a function holds
  (e.g. ThermSc, the comfort/saving setpoints). Never sends anything else.

Not intended for upstream.
"""

from __future__ import annotations

import logging

import asyncio

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_KEY, STORAGE_VERSION
from .sensio_lib.messages import EndMessage, RsnMessage, UnknownMessage

_LOGGER = logging.getLogger(__name__)
SERVICE_DROP_CONNECTION = "drop_connection"
SERVICE_READ_OBJECTS = "read_objects"
READ_WAIT_S = 3.0
READ_MAX = 20


@callback
def async_register_drop_connection(hass: HomeAssistant) -> None:
    """Register the service once."""
    if hass.services.has_service(DOMAIN, SERVICE_DROP_CONNECTION):
        return

    async def _drop(call: ServiceCall) -> None:
        hubs = hass.data.get(DOMAIN, {})
        _LOGGER.warning("drop_connection called: closing %d controller socket(s) to test reconnect", len(hubs))
        for hub in hubs.values():
            await hub.force_reconnect()

    hass.services.async_register(DOMAIN, SERVICE_DROP_CONNECTION, _drop)


def _describe(message) -> str | None:
    if isinstance(message, RsnMessage):
        kind = "SSN" if message.queried else "RSN"
        return f"{kind} {message.address} {message.name} {message.type} {' '.join(message.fields)}".rstrip()
    if isinstance(message, EndMessage):
        return f"end {message.address}"
    if isinstance(message, UnknownMessage):
        return message.raw
    return None


@callback
def async_register_read_objects(hass: HomeAssistant) -> None:
    """Register eopt_home.read_objects once (d_obj only)."""
    if hass.services.has_service(DOMAIN, SERVICE_READ_OBJECTS):
        return

    async def _read(call: ServiceCall) -> ServiceResponse:
        wanted = list(dict.fromkeys(call.data["addresses"]))
        entries = hass.config_entries.async_entries(DOMAIN)
        hubs = hass.data.get(DOMAIN, {})
        if len(entries) != 1 or entries[0].entry_id not in hubs:
            raise HomeAssistantError("Expected exactly one loaded Eopt Home entry")
        entry, hub = entries[0], hubs[entries[0].entry_id]
        data = await Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}_{entry.unique_id}").async_load() or {}
        known = {f.get("address"): f for f in data.get("functions", [])}
        unknown = [a for a in wanted if a not in known]
        if unknown:
            raise HomeAssistantError(f"Not functions in the project: {unknown}")
        texts = {str(a) for a in wanted}
        seen: list[str] = []

        def _collect(message) -> None:
            text = _describe(message)
            if text is None:
                return
            if (isinstance(message, (RsnMessage, EndMessage)) and message.address in wanted) or (
                isinstance(message, UnknownMessage) and any(t in text.split() for t in texts)
            ):
                seen.append(text)

        unsubscribe = hub._socket_manager.add_message_listener(_collect)
        try:
            for address in wanted:
                _LOGGER.warning("read_objects: d_obj %s (%s)", address, known[address].get("name"))
                await hub._socket_manager.send_command(f"d_obj {address}")
            await asyncio.sleep(READ_WAIT_S)
        finally:
            unsubscribe()
        return {
            "functions": [{k: known[a].get(k) for k in ("address", "subType", "name", "type")} for a in wanted],
            "messages": seen,
        }

    hass.services.async_register(
        DOMAIN, SERVICE_READ_OBJECTS, _read,
        schema=vol.Schema({vol.Required("addresses"): vol.All([vol.Coerce(int)], vol.Length(min=1, max=READ_MAX))}),
        supports_response=SupportsResponse.ONLY,
    )
