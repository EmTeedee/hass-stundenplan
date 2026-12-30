# Architecture

## Model

Two kinds of config entries (n:m):

* **Timetable**: data only, no entities (date range, optional holiday calendar, periods,
  subjects with teachers, lessons).
* **Calendar**: a device showing one or more timetables, with `calendar.<name>`,
  `sensor.<name>_today` and `sensor.<name>_tomorrow`.

## Layout

```
custom_components/stundenplan/
  schedule.py     pure logic, NO homeassistant imports (weeks, events, holidays,
                  period text export/import), unit tested
  provider.py     LessonProvider: builds events for N timetables, reads holidays via the
                  calendar.get_events service (cached 1 h for polling)
  __init__.py     entry setup; calendar entries reload when one of their timetables changes
  calendar.py     CalendarEntity (polls every minute)
  sensor.py       today/tomorrow sensors (`lessons` attribute is not recorded)
  config_flow.py  config flow and options flows
  const.py, manifest.json, translations/{en,de}.json, brand/icon.png (placeholder)
tests/test_schedule.py   pytest for schedule.py (loaded via importlib, no HA needed)
```

Timetable options flow: a two-level menu. Every change is committed immediately
(`_commit()`), lists are kept sorted, renaming a period or subject cascades into lessons,
removing one removes the dependent lessons. Edit pickers use list indices as values.
Keep `en.json` and `de.json` in step.

## Gotchas

* Config entry update listeners must be coroutine functions.
* Multi-select `vol.Required("items")` needs `default=[]`, or it comes up pre-selected.
* `OptionsFlow.self.config_entry` comes from the base class; do not set it in `__init__`.
* Hassfest requires sorted manifest keys (`domain`, `name`, then alphabetical).
* Windows checkouts may be CRLF; normalise line endings in scripted multi-line edits.
