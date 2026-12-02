"""Config entry diagnostics (this fork): what the controller knows about heating.

Lists every project function in a heating zone (thermostat, relay, mode,
sensors) and each zone's parsed values and last raw thermostat fields, so it
can be checked which values (active mode, floor temperature, ...) the
controller offers. Reads the cached project data only; sends nothing.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_KEY, STORAGE_VERSION

_FIELDS = ("address", "subType", "name", "displayName", "zoneId", "subGroupId", "type", "properties")


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    data = await Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}_{entry.unique_id}").async_load() or {}
    functions = data.get("functions", []) if isinstance(data, dict) else []
    heating_zone_ids = {f.get("zoneId") for f in functions if f.get("subType") == "Thermostat"}
    hub = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    zones = hub.get_climate_zones() if hub is not None else []
    return {
        "heating_functions": [{k: f.get(k) for k in _FIELDS} for f in functions if f.get("zoneId") in heating_zone_ids],
        "subtypes": sorted({str(f.get("subType")) for f in functions}),
        "zones": [
            {
                "name": z.name, "zone_id": z.zone_id, "thermostat_address": z.thermostat_address,
                "relay_address": z.relay_address, "mode_address": z.mode_address,
                "measured": z.measured_temperature, "setpoint": z.setpoint, "adjustment": z.adjustment,
                "effective_setpoint": z.effective_setpoint, "mode_index": z.mode_index,
                "heat_demand": z.heat_demand, "relay_on": z.relay_on,
                "last_thermostat_fields": z.last_thermostat_fields,
            }
            for z in zones
        ],
    }
