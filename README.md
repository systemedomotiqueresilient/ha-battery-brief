# Battery Brief

🇬🇧 **English** · 🇫🇷 [Français](README.fr.md)

<!-- ha-marketplace:exclude-start -->
[![Validate](https://github.com/systemedomotiqueresilient/ha-battery-brief/actions/workflows/validate.yml/badge.svg)](https://github.com/systemedomotiqueresilient/ha-battery-brief/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/systemedomotiqueresilient/ha-battery-brief)](https://github.com/systemedomotiqueresilient/ha-battery-brief/releases)
<!-- ha-marketplace:exclude-end -->

**Every battery of your Home Assistant devices on one page, and an alert before one runs flat.**

Battery Brief finds the battery entities of your devices on its own, including the ones you add later, and shows them as color bars from red to green. It warns your phone when a battery is low or when a battery device stops responding, and it learns from each battery change: a device that shuts down while it still reports 40% gets its own, higher threshold. Everything stays local: no cloud, no third-party service, no YAML to write.

- **No setup per device**: every battery level sensor and "battery low" binary sensor is tracked automatically; phones and rechargeable devices are left out.
- **Readings you can trust**: a device that goes silent and comes back with a much fuller battery is flagged as an unreliable reading, and its threshold follows.
- **Battery life**: each battery's age, drain per day and a warning when a device drains its battery far faster than expected or than identical devices.

**Status:** Submitted to the Marketplace catalog, under review.

📖 **Integration page** (in French): <https://www.systemedomotiqueresilient.fr/integrations/battery-brief/>

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace (Home Assistant 2026.11+)

*Settings → Marketplace* → search for **Battery Brief** → Install.

While it is not in the catalog yet: *Settings → Marketplace* → **Add from link** (top right) → `https://github.com/systemedomotiqueresilient/ha-battery-brief` → Add. The Marketplace asks you to connect a GitHub account to add a custom repository.

### HACS (Home Assistant before 2026.11)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=systemedomotiqueresilient&repository=ha-battery-brief&category=integration)

### Manual

Copy `custom_components/battery_brief/` into `/config/custom_components/` and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

*Settings → Devices & services → Add integration → Battery Brief*. Home Assistant 2026.3 or later. The last screen tells you where to find its page: in the sidebar under its name, or in **Hub SDR** once the SDR pages are grouped.

| Option | Effect | Default |
|---|---|---|
| Admin phone | Notification service or entity that receives the alerts. Leave empty for no notification. | Pre-filled from another SDR integration |
| Default low battery threshold | A battery at or below this level is low (10 to 30%). | 15% |
| Delay before the "not responding" alert | A battery device silent for this long is reported (6 to 168 h). | 24 h |

All three can be changed later with the integration's options (gear icon).

## Usage

### The Battery Brief page

Battery Brief adds a **Battery Brief** page to the sidebar (administrators only). It has three sections:

- **Batteries**: one bar per battery, from red (empty) to green (full), the threshold marked on the bar, the level written in figures. Click a battery to set its own threshold (10 to 30%), the lifetime announced by its maker, or to exclude it. Excluded batteries are listed at the bottom.
- **Alerts**: low batteries, silent devices, unreliable readings and devices to watch.
- **History**: every battery change recorded, with the life of each battery.

### Questions

Battery Brief asks you three kinds of question, in a repair (*Settings → System → Repairs*) and in a banner on its page. Answer in either place; the other one updates.

- **New batteries?** When batteries are found: tick the ones that have just been fitted. Their lifetime is measured from today. The others are tracked too, but their first cycle is partial and never used to judge the device.
- **Battery replaced?** When a level goes up by 25 points or more, or a "battery low" sensor clears. Yes closes the old battery's cycle and records the date.
- **Threshold derogation?** When a device shuts down above 30% (see below).

### Notifications

Alerts go to the admin phone as **one grouped message**, only for what is new: low batteries, devices silent for longer than the delay, and the number of pending questions. When several devices of the same integration go silent at once (at least 3, and at least half of its batteries), you get a single "check the gateway" line instead of one alert per device.

### Entities

All on the **Battery Brief** service device:

- **Low batteries**, **Silent battery devices**, **Pending questions** (counts, with the device names as attributes);
- **Weakest battery** (%), with the device name;
- **Battery age** of each battery (days since it was fitted or first found), with its level, threshold, drain per day, estimated days left and flags as attributes;
- **Admin phone** (diagnostic), shared convention of the SDR integrations.

## How readings are judged

### Unreliable readings

Many devices report a battery level that is only an estimate. Some shut down while they still report 30 or 40%. Battery Brief notices it when a device that was **silent for longer than the delay** comes back with a level **25 points higher**, while it was **above its threshold** before going silent: the battery died before the alert could fire.

- If the level at shutdown plus 5 points stays within the range (30% or less), the device's threshold is raised to that value.
- Above 30%, Battery Brief **proposes a derogation** (for example 45%). Once you confirm it, the device's threshold is locked (greyed out on the page) until the next battery change; then you choose to keep it or to go back to 30%. If you refuse, the threshold becomes 30%.

A battery changed early (device silent for a few minutes) is a normal replacement, not an unreliable reading.

### Battery life and devices to watch

Battery Brief keeps one reading per day for the battery in place and computes its drain in % per day once there are at least 7 days and 5 points of drop. A device is flagged **to watch** when its battery drains **3 times faster** than the lifetime announced by its maker (optional, set on the page) or than the median of identical devices (same maker and model) in your installation. Typical causes: a device that reports too often, or a weak radio link that makes it repeat itself.

## Supported devices

Any entity of another integration, enabled and in the entity registry, that is:

- a **sensor** with the *battery* device class, in % (Zigbee, Z-Wave, Matter, Bluetooth, ESPHome…);
- a **binary sensor** with the *battery* device class ("battery low").

Left out automatically, and can be included by hand: the mobile app (phones), devices that have a "battery charging" sensor (rechargeable), the battery sensors created by Battery Notes (they copy another device's battery), and the "battery low" binary sensor of a device that already reports its level in % (Matter and Zigbee2MQTT often give both).

## Known limitations

- Entities without a unique ID are not in the entity registry and are not tracked.
- *Number* entities with the battery device class are not tracked.
- A binary "battery low" sensor gives no level: no bars, no unreliable reading, no drain rate.
- Battery Brief is **not a safety device**. Smoke, gas and carbon monoxide detectors must warn of their low battery themselves; Home Assistant can show it in addition, never instead.

## Troubleshooting

- **A battery is missing**: check that its entity has the *battery* device class, is enabled, and has a unique ID (it appears in *Settings → Entities* with its settings). If it is a rechargeable device, look in the excluded batteries at the bottom of the page.
- **Too many "not responding" alerts**: battery devices wake up rarely; raise the delay in the options.
- **A question keeps coming back**: each rise of 25 points or more asks again. Answer *No* if the battery was not changed.
- **No notification**: check the admin phone in the options; diagnostics tell whether it is set.

## Admin phone

Battery Brief sends its alerts to the administrator's phone, a setting shared by the SDR integrations: it is pre-filled from another SDR integration if one already has it, and can be changed in the options.

## Hub SDR

When several SDR integrations are installed, Home Assistant offers to group their panels under a single **Hub SDR** sidebar entry. Battery Brief then has its own page there, with its three sections. Its *Complements* page suggests [Battery Notes](https://github.com/andrew-codechimp/HA-Battery-Notes) (battery type of each device) and [Battery State Card](https://github.com/maxwroc/battery-state-card) (a battery card for your dashboards).

## Removal

1. *Settings → Devices & services → Battery Brief → ⋮ → Delete*.
2. Uninstall it: *Settings → Marketplace → Battery Brief → ⋮ → Uninstall* (or HACS before 2026.11).
3. Nothing is left behind: deleting the integration removes its data file (`.storage/battery_brief`), its entities and its repairs.

## Development

```bash
pip install -r requirements_test.txt
pytest --cov
ruff check custom_components/ tests/
python tools/iqs_check.py custom_components/battery_brief
```

## Contributing

Issues are welcome. Pull requests only after the maintainer's explicit approval in an issue: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
