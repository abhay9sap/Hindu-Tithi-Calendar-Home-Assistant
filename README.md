# Hindu Tithi Calendar for Home Assistant

Tithi (lunar day) sensors, observance days and calendars for Home Assistant, calculated for your home location. Use them to trigger automations on Amavasya, Purnima, Ekadasi, or any other tithi.

Everything is computed locally. No internet access or extra Python packages are needed.

## What you get

| Entity | What it shows |
|---|---|
| `sensor.hindu_calendar_tithi` | The tithi right now, e.g. `Shukla Dwadasi`. Changes at the exact moment the tithi changes. |
| `sensor.hindu_calendar_udaya_tithi` | The tithi at today's sunrise at your location. Changes at midnight. |
| `binary_sensor.hindu_calendar_<tithi>` | One per tracked tithi. **On for the whole day the tithi is observed**, using the rules below. |
| `calendar.hindu_calendar_tithis` | Every tithi with its exact start and end time. |
| `calendar.hindu_calendar_observances` | An all-day event on each observance day of your tracked tithis. |

Tithi names: Shukla Pratipada … Shukla Chaturdashi, Purnima, Krishna Pratipada … Krishna Chaturdashi, Amavasya.

## Which day is the observance day?

A tithi lasts about 20 to 27 hours, so it doesn't line up with calendar days.

- **Present at exactly one sunrise:** that day is the observance day. This is the usual case.
- **Present at no sunrise (kshaya):** the tithi starts after one sunrise and ends before the next. You choose the day:
  - the day it covers most (default)
  - the day it begins
  - the day it ends
  - skip it that month
- **Present at two sunrises (vriddhi):** you choose:
  - the day it covers most (default)
  - the first day
  - the second day
  - both days

"Covers most of the day" can be measured over the whole day (midnight to midnight, the default) or over daytime only (sunrise to sunset).

For example, Amavasya on 9 Feb 2024 ran from 08:02 to 04:29 the next morning (Tirupati time), so it was present at no sunrise. It covered 16 hours of the 9th and 4½ hours of the 10th, so with the default rule it is observed on the 9th.

The binary sensors show which rule applied in their `rule` attribute (`udaya`, `kshaya` or `vriddhi`), along with the tithi's start and end times and the `next_date` it will be observed.

## Installation

### HACS (recommended)
1. In HACS, open the menu (⋮) and choose **Custom repositories**.
2. Add `https://github.com/abhay9sap/Hindu-Tithi-Calendar-Home-Assistant` with type **Integration**.
3. Install **Hindu Tithi Calendar** and restart Home Assistant.

### Manual
Copy `custom_components/hindu_tithi` into your Home Assistant `config/custom_components/` folder and restart.

## Setup

1. Go to **Settings → Devices & services → Add integration** and search for **Hindu Tithi Calendar**.
2. Pick the tithis to track and the rules for kshaya and vriddhi tithis.
3. To change these later, open the integration and click **Configure**.

The integration uses the home location and time zone set in **Settings → System → General**. If you change them, it reloads automatically.

## Example automations

Turn on the pooja room lights at sunset on Amavasya and Shukla Dwadasi:

```yaml
alias: Lights on Amavasya and Shukla Dwadasi
triggers:
  - trigger: sun
    event: sunset
conditions:
  - condition: or
    conditions:
      - condition: state
        entity_id: binary_sensor.hindu_calendar_amavasya
        state: "on"
      - condition: state
        entity_id: binary_sensor.hindu_calendar_shukla_dwadasi
        state: "on"
actions:
  - action: light.turn_on
    target:
      entity_id: light.pooja_room
```

Send a reminder the evening before each observance, using the calendar's offset trigger:

```yaml
alias: Observance reminder
triggers:
  - trigger: calendar
    event: start
    entity_id: calendar.hindu_calendar_observances
    offset: "-04:00:00"   # 20:00 the evening before
actions:
  - action: notify.notify
    data:
      message: "Tomorrow is {{ trigger.calendar_event.summary }}"
```

React the moment a tithi begins, whatever the day:

```yaml
triggers:
  - trigger: state
    entity_id: sensor.hindu_calendar_tithi
    to: "Purnima"
```

## Accuracy and data range

Tithi start times are calculated to the second from the apparent positions of the Sun and Moon, using the JPL DE421 ephemeris. A tithi changes at the same instant everywhere on Earth. Only sunrise, and therefore the observance day, depends on your location; it is calculated with the same astronomy library Home Assistant uses.

The bundled data covers **May 2023 to December 2040**. Outside that range the sensors are unavailable, and a warning is written to the log. The current tithi sensor's `data_valid_until` attribute shows the end date.

## Development

The tithi data is exported from a SQLite database produced by a separate Skyfield-based calculator:

```bash
python tools/export_db.py path/to/hindu_lunar_calender.db
```

The integration's icon in `custom_components/hindu_tithi/brand/` is drawn by `python tools/make_brand_icons.py`. It needs Pillow.

Run the tests:

```bash
pip install -r requirements_test.txt
pytest
```

The tests that compare against the database run only when `hindu_lunar_calender.db` is in the repository root. Home Assistant doesn't support Windows, so to run the tests there, first run `python tools/windows_test_stubs.py` inside your test virtual environment.

`custom_components/hindu_tithi/tithi_data.py` holds all the tithi and observance logic and has no Home Assistant imports. The other modules wire it into Home Assistant.
