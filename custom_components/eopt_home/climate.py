"""Read-only climate entities for Eopt Home heating zones (this fork).

One climate entity per Sensio thermostat zone, so the zones show up next to
other thermostats. Nothing is sent to the controller: there is no target
temperature feature and the only hvac mode is ``heat``. What the controller
reports is in the state and attributes:

- current_temperature: the measured room temperature
- hvac_action: heating while the heat relay (or, without a relay, the heat
  demand) is on, otherwise idle
- setpoint: the setpoint of the active program slot
- adjustment: the manual offset set on the thermostat itself
- effective_setpoint: setpoint + adjustment, what the zone regulates to
- program_mode: comfort, saving or frost_protection (from ThermCur)
- comfort_setpoint / saving_setpoint: the setpoint last seen in that mode,
  kept across restarts
- heat_demand / heat_relay
- read_only: true
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .sensio_lib import Hub
from .sensio_lib.climate import ClimateZone

READ_ONLY_MESSAGE = "Eopt Home heating is read-only; change it in the Eopt Home app or on the thermostat"
_MODE_SETPOINT_ATTR = {"comfort": "comfort_setpoint", "saving": "saving_setpoint"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up one read-only climate entity per heating zone."""
    hub: Hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(ZoneClimate(hub, entry, zone) for zone in hub.get_climate_zones())


class ZoneClimate(ClimateEntity, RestoreEntity):
    """One Sensio thermostat zone. Read-only."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_hvac_mode = HVACMode.HEAT
    _attr_supported_features = ClimateEntityFeature(0)
    _attr_temperature_unit = UnitOfTemperature.CELSIUS

    def __init__(self, hub: Hub, entry: ConfigEntry, zone: ClimateZone) -> None:
        self._hub = hub
        self._zone = zone
        self._attr_unique_id = f"{DOMAIN}_{zone.unique_id}"
        self._attr_name = zone.name
        self._mode_setpoints: dict[str, float | None] = {"comfort": None, "saving": None}
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"Eopt Home ({entry.data.get('project_name', 'Hub')})",
            "manufacturer": "Eopt Home",
            "model": "Sensio Controller",
        }

    async def async_added_to_hass(self) -> None:
        if (last := await self.async_get_last_state()) is not None:
            for mode, attr in _MODE_SETPOINT_ATTR.items():
                value = last.attributes.get(attr)
                if isinstance(value, (int, float)):
                    self._mode_setpoints[mode] = float(value)
        self._remember_mode_setpoint()
        self.async_on_remove(self._zone.add_listener(self._handle_update))
        self.async_on_remove(self._hub.add_availability_listener(self._handle_availability))

    def _remember_mode_setpoint(self) -> None:
        if self._zone.mode in self._mode_setpoints and self._zone.setpoint is not None:
            self._mode_setpoints[self._zone.mode] = self._zone.setpoint

    @callback
    def _handle_update(self) -> None:
        self._remember_mode_setpoint()
        self.async_write_ha_state()

    @callback
    def _handle_availability(self, available: bool) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._hub.available

    @property
    def current_temperature(self) -> float | None:
        return self._zone.measured_temperature

    @property
    def hvac_action(self) -> HVACAction | None:
        on = self._zone.relay_on if self._zone.relay_address is not None else self._zone.heat_demand
        if on is None:
            return None
        return HVACAction.HEATING if on else HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self._zone
        return {
            "setpoint": z.setpoint,
            "adjustment": z.adjustment,
            "effective_setpoint": z.effective_setpoint,
            "program_mode": z.mode,
            "comfort_setpoint": self._mode_setpoints["comfort"],
            "saving_setpoint": self._mode_setpoints["saving"],
            "heat_demand": z.heat_demand,
            "heat_relay": z.relay_on,
            "read_only": True,
        }

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        raise HomeAssistantError(READ_ONLY_MESSAGE)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        raise HomeAssistantError(READ_ONLY_MESSAGE)
