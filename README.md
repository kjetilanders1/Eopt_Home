# Eopt Home

A [Home Assistant](https://www.home-assistant.io/) custom component for controlling the Sensio / Eopt Home X1 xComfort controller via [sensio_lib](https://pypi.org/project/sensio-lib/).

## Features

- **Lights** — on/off
- **Dimmers** — brightness 0–100 % for xComfort dimmer actuators (this fork, v1.4.0)
- **Scenes** — activate scenes configured in your xComfort project
- **Sync button** — re-fetch your project data from Eopt Home at any time

### Connection and state (this fork)

- The controller connection is read continuously and **reconnects automatically** (backoff 1–60 s). Entities only become *unavailable* if the connection stays down for more than 15 s (the controller closes idle connections about every two minutes and the integration reconnects within a second).
- **Real light state**: the controller pushes a notification for every change, also from wall switches. Lights with a state function in the project show their real state; room "All Lights" are on when any light in the room is on. State is unknown until the first change after (re)connecting.
- The library is vendored (`custom_components/eopt_home/sensio_lib`, v1.5.1), so no PyPI requirement is installed.
- At setup the integration reads the current dimmer levels and heating values with `d_obj` (read-only) instead of waiting for the next change.

### Heating (read-only, this fork)

Per thermostat zone: temperature and setpoint sensors, plus *heat demand* and *heat relay* binary sensors; for the house: power (W) and energy (kWh, usable in the Energy dashboard). Values come from the controller's notifications and stay unknown until the first one after (re)connecting — thermostats only report when the temperature changes, the meter every 10 minutes. Nothing is sent to the controller; heating control is not implemented.

Since v1.6.0 each zone is also a read-only **climate entity** (`climate.<device>_<zone>`): mode `heat` only, no settable target (setting a temperature or mode raises an error), `current_temperature` = measured, `hvac_action` heating/idle from the heat relay (or heat demand without a relay). Attributes: `setpoint`, `adjustment` (manual offset on the thermostat), `effective_setpoint` (setpoint + adjustment, what the zone regulates to), `program_mode` (comfort/saving/frost_protection from `ThermCur`, if the project has it), `comfort_setpoint`/`saving_setpoint`/`frost_setpoint` (since v1.6.2 read from the zone's `ThermSc` with `d_obj` at setup and every 15 minutes; before that the setpoint last seen in each mode, which went wrong when the controller sent the new setpoint before the mode change), `heat_demand`, `heat_relay`, `read_only: true`. The sensors and binary sensors above are unchanged.

**eopt_home.read_objects** (fork-only, v1.6.1): sends `d_obj` (read only) for up to 20 of the project's function addresses and returns the controller's answers as raw text. Addresses outside the project are refused.

**Diagnostics** (Settings → Devices & Services → Eopt Home → Download diagnostics) lists every project function in the heating zones and each zone's values and last raw thermostat fields, to see what the controller offers (e.g. floor temperature). Reads only.

### Dimmers (this fork, v1.4.0)

One brightness light per dimmer actuator in the project (`dim_set` + `dim_value` with the same subGroupId; named after the actuator, e.g. *LysLoftstueDimmeaktuator*). Setting a level sends `set_value <dim_value> <level>` and then `new_state <dim_set> 0`; turning on without a brightness goes back to the last level, off is level 0. The level comes from the controller, also when the wall switch is used, and above 0 counts as on. The actuator's `S_…` value does not follow the light (checked on an SC-1 on 2026-11-13) and is not used. Room "All Lights" buttons are unchanged and stay on/off. Ported from sk0zzi/Eopt_Home and sk0zzi/sensio_lib.

### Limitations

- Lights (on/off), dimmers and scenes are supported; heating is read-only (sensors and climate entities).

## Releases (this fork)

Home Assistant installs this fork from its marketplace (HACS), which only offers GitHub
releases. Fork versions must not reuse upstream's numbers (sk0zzi/Eopt_Home has its own
v1.4.1-v1.5.2; the fork went 1.3.0 -> 1.4.0 -> 1.6.0). Publish every version with `./release.sh <version> "<title>"` (checks branch,
clean tree, manifest version and tests, then tags and creates the release). Never push a
version tag without a release.

## Installation

This integration is possible to install through HACS via a manual steps:

1. Go to hack in your home assistant installation.
2. Press the menu button in the right top corner.
3. Select "Custom reposotories".
4. Add this URL to the reposotory field: https://github.com/sk0zzi/Eopt_Home and select integration in type and press add.
5. Search for "eopt home" in hacs and install it from there. 

To install manually:

1. Copy the `custom_components/eopt_home` folder from this repository into the `custom_components` directory of your Home Assistant installation.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and search for **Eopt Home**.

## Configuration

The integration works 100% locally but needs to fetch your project information from Eopt Home on first setup. It logs in, retrieves your project data, and stores it in Home Assistant. A button entity is provided so you can trigger a re-sync whenever needed. Running a re-sync is only needed if your have changed your configuration in the installation itself. 

You will be prompted for:

| Field | Description |
|---|---|
| **Username** | Your Eopt Home username |
| **Password** | Your Eopt Home password |
| **Hub IP** | The local IP address of your X1 controller |
| **HA-Pilot** | If you use HA-Pilot, enable this. Otherwise, Unity is used by default. |

> **Tip:** The hub can be difficult to spot on your local network if you don't already know its IP. In my case the hostname started with something like `X-1...` when I looked for the unit in my routers DHCP leases. 

## Disclaimer

This integration has only been tested on a single device. It is currently unknown if it will work with all kind of installations using the X1 controller. Feedback / reporting issues are welcome!