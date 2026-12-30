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

Timetable options flow: periods, subjects and one list per weekday, each an `ObjectSelector`
with `multiple`. A submitted list replaces the stored one and is committed immediately
(`_commit()`). Entries have no id, so when lessons use a name that is gone, the `resolve` step
asks for the new name (empty = drop the lessons). Validation and renaming live in
`schedule.py`. Keep `en.json` and `de.json` in step.

## Gotchas

* Config entry update listeners must be coroutine functions. Do not combine them with the
  reloading flow helpers (`async_update_reload_and_abort`, `OptionsFlowWithReload`): HA raises.
* Inside `ObjectSelector` fields the frontend translates field names (`selector.<key>.fields`)
  but not dropdown options: give those explicit labels.
* Every menu `step_id` needs an `async_step_<id>` method, or the flow fails with a 500.
* `OptionsFlow.self.config_entry` comes from the base class; do not set it in `__init__`.
* Hassfest requires sorted manifest keys (`domain`, `name`, then alphabetical).
* Windows checkouts may be CRLF; normalise line endings in scripted multi-line edits.
