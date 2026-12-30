"""Config flow for Stundenplan."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    ObjectSelector,
    ObjectSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TimeSelector,
)

from .const import (
    CONF_DESCRIPTION,
    CONF_END_DATE,
    CONF_END_PERIOD,
    CONF_ENTRY_TYPE,
    CONF_HOLIDAY_CALENDAR,
    CONF_LESSONS,
    CONF_LOCATION,
    CONF_PERIOD,
    CONF_PERIOD_END,
    CONF_PERIOD_NAME,
    CONF_PERIOD_START,
    CONF_PERIODS,
    CONF_START_DATE,
    CONF_SUBJECT,
    CONF_SUBJECT_NAME,
    CONF_SUBJECTS,
    CONF_TEACHER,
    CONF_TIMETABLES,
    CONF_WEEKDAY,
    CONF_WEEKS,
    DOMAIN,
    TYPE_CALENDAR,
    TYPE_TIMETABLE,
    WEEKDAYS,
)
from .schedule import (
    ItemError,
    apply_renames,
    clean_lessons,
    clean_periods,
    clean_subjects,
    format_periods,
    guess_renames,
    orphaned_names,
    parse_periods,
)

WEEKDAY_NAMES = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
}

# which lesson fields refer to the entries of a list
_REFERENCES = {
    CONF_PERIODS: (CONF_PERIOD, CONF_END_PERIOD),
    CONF_SUBJECTS: (CONF_SUBJECT,),
}

def _text(multiline: bool = False) -> TextSelector:
    return TextSelector(TextSelectorConfig(multiline=multiline))


def _select(options: list[SelectOptionDict], **kwargs: Any) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN, **kwargs)
    )


def _suggest(value: Any) -> dict[str, Any] | None:
    """Prefill an optional field without making the empty value a default."""
    return {"suggested_value": value} if value else None


def _list(translation_key: str, fields: dict[str, Any], label: str, detail: str) -> ObjectSelector:
    """Editable list of entries: add, edit, remove in one form."""
    return ObjectSelector(
        ObjectSelectorConfig(
            fields=fields,
            multiple=True,
            label_field=label,
            description_field=detail,
            translation_key=translation_key,
        )
    )


def _field(selector: Any, required: bool = False, default: Any = None) -> dict[str, Any]:
    field: dict[str, Any] = {"selector": selector.serialize()["selector"], "required": required}
    if default is not None:
        field["default"] = default
    return field


def _names(items: list[dict[str, str]]) -> SelectSelector:
    return _select([SelectOptionDict(value=i["name"], label=i["name"]) for i in items])


def _timetable_options(hass, exclude: str | None = None) -> list[SelectOptionDict]:
    return [
        SelectOptionDict(value=e.entry_id, label=e.title)
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.data.get(CONF_ENTRY_TYPE) == TYPE_TIMETABLE and e.entry_id != exclude
    ]


def _timetables_schema(hass, default: list[str]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_TIMETABLES, default=default): _select(
                _timetable_options(hass), multiple=True
            )
        }
    )


class StundenplanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create timetables and named calendars."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        if config_entry.data.get(CONF_ENTRY_TYPE) == TYPE_CALENDAR:
            return CalendarOptionsFlow()
        return TimetableOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["timetable", "calendar"])

    async def async_step_timetable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create a timetable (data only, no entity)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_END_DATE] < user_input[CONF_START_DATE]:
                errors["base"] = "end_before_start"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={CONF_ENTRY_TYPE: TYPE_TIMETABLE},
                    options={
                        CONF_START_DATE: user_input[CONF_START_DATE],
                        CONF_END_DATE: user_input[CONF_END_DATE],
                        CONF_HOLIDAY_CALENDAR: user_input.get(CONF_HOLIDAY_CALENDAR),
                        CONF_PERIODS: [],
                        CONF_SUBJECTS: [],
                        CONF_LESSONS: [],
                    },
                )
        return self.async_show_form(
            step_id="timetable",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME): str,
                    vol.Required(CONF_START_DATE): DateSelector(),
                    vol.Required(CONF_END_DATE): DateSelector(),
                    vol.Optional(CONF_HOLIDAY_CALENDAR): EntitySelector(
                        EntitySelectorConfig(domain="calendar")
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_calendar(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create a named calendar from one or more timetables."""
        if not _timetable_options(self.hass):
            return self.async_abort(reason="no_timetables")
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input[CONF_TIMETABLES]:
                errors["base"] = "no_timetable_selected"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={CONF_ENTRY_TYPE: TYPE_CALENDAR},
                    options={CONF_TIMETABLES: user_input[CONF_TIMETABLES]},
                )
        schema = _timetables_schema(self.hass, []).schema
        return self.async_show_form(
            step_id="calendar",
            data_schema=vol.Schema({vol.Required(CONF_NAME): str, **schema}),
            errors=errors,
        )


class CalendarOptionsFlow(OptionsFlow):
    """Change which timetables a calendar shows."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self.async_step_timetables()

    async def async_step_timetables(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = self.config_entry.options.get(CONF_TIMETABLES, [])
        if user_input is not None:
            if not user_input[CONF_TIMETABLES]:
                errors["base"] = "no_timetable_selected"
            else:
                return self.async_create_entry(data={CONF_TIMETABLES: user_input[CONF_TIMETABLES]})
        valid = {o["value"] for o in _timetable_options(self.hass)}
        return self.async_show_form(
            step_id="timetables",
            data_schema=_timetables_schema(self.hass, [t for t in current if t in valid]),
            errors=errors,
        )


class TimetableOptionsFlow(OptionsFlow):
    """Edit a timetable: settings, time grid, subjects and lessons."""

    def __init__(self) -> None:
        self._opts: dict[str, Any] | None = None
        # an edited list waiting for the decision about renamed or removed names
        self._pending: tuple[str, list[dict[str, str]], list[str]] | None = None

    @property
    def opts(self) -> dict[str, Any]:
        if self._opts is None:
            self._opts = deepcopy(dict(self.config_entry.options))
            self._sort_all(self._opts)
        return self._opts

    @staticmethod
    def _sort_all(opts: dict[str, Any]) -> None:
        """Keep lists ordered: periods by start time, subjects by name, lessons by day and time."""
        opts[CONF_PERIODS].sort(key=lambda p: (p[CONF_PERIOD_START], p[CONF_PERIOD_NAME]))
        opts[CONF_SUBJECTS].sort(key=lambda s: s[CONF_SUBJECT_NAME].casefold())
        starts = {p[CONF_PERIOD_NAME]: p[CONF_PERIOD_START] for p in opts[CONF_PERIODS]}
        opts[CONF_LESSONS].sort(
            key=lambda x: (
                x[CONF_WEEKDAY],
                starts.get(x[CONF_PERIOD], "99:99"),
                x[CONF_SUBJECT].casefold(),
            )
        )

    def _commit(self) -> None:
        """Store the current state right away (closing the dialog loses nothing)."""
        self._sort_all(self.opts)
        self.hass.config_entries.async_update_entry(
            self.config_entry, options=deepcopy(self.opts)
        )

    # -- menus -------------------------------------------------------------
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["periods", "subjects", "lessons", "settings", "time_grid", "save"],
            description_placeholders={
                "periods": str(len(self.opts[CONF_PERIODS])),
                "subjects": str(len(self.opts[CONF_SUBJECTS])),
                "lessons": str(len(self.opts[CONF_LESSONS])),
            },
        )

    async def async_step_lessons(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self.opts[CONF_SUBJECTS] or not self.opts[CONF_PERIODS]:
            return self.async_show_menu(step_id="lessons_unavailable", menu_options=["back"])
        counts = Counter(x[CONF_WEEKDAY] for x in self.opts[CONF_LESSONS])
        return self.async_show_menu(
            step_id="lessons",
            menu_options=[*WEEKDAYS, "back"],
            description_placeholders={day: str(counts[i]) for i, day in enumerate(WEEKDAYS)},
        )

    async def async_step_lessons_unavailable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_lessons()

    async def async_step_back(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self.async_step_init()

    async def async_step_save(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_create_entry(data=self.opts)

    # -- settings ----------------------------------------------------------
    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_END_DATE] < user_input[CONF_START_DATE]:
                errors["base"] = "end_before_start"
            else:
                self.opts[CONF_START_DATE] = user_input[CONF_START_DATE]
                self.opts[CONF_END_DATE] = user_input[CONF_END_DATE]
                self.opts[CONF_HOLIDAY_CALENDAR] = user_input.get(CONF_HOLIDAY_CALENDAR)
                self._commit()
                return await self.async_step_init()
        current = user_input or self.opts
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_START_DATE, default=current[CONF_START_DATE]): DateSelector(),
                    vol.Required(CONF_END_DATE, default=current[CONF_END_DATE]): DateSelector(),
                    vol.Optional(
                        CONF_HOLIDAY_CALENDAR,
                        description=_suggest(current.get(CONF_HOLIDAY_CALENDAR)),
                    ): EntitySelector(EntitySelectorConfig(domain="calendar")),
                }
            ),
            errors=errors,
        )

    # -- the lists ---------------------------------------------------------
    def _list_form(
        self,
        step_id: str,
        key: str,
        selector: ObjectSelector,
        items: list[dict[str, Any]],
        error: ItemError | None,
    ) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {vol.Optional(key, description={"suggested_value": items}): selector}
            ),
            errors={"base": error.key} if error else {},
            description_placeholders={"item": error.item if error else ""},
        )

    async def async_step_periods(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        error = None
        if user_input is not None:
            try:
                new = clean_periods(user_input.get(CONF_PERIODS, []))
            except ItemError as err:
                error = err
            else:
                return await self._replace(CONF_PERIODS, new)
        items = (
            user_input.get(CONF_PERIODS, [])
            if user_input is not None
            else self.opts[CONF_PERIODS]
        )
        selector = _list(
            "period",
            {
                CONF_PERIOD_NAME: _field(_text(), required=True),
                CONF_PERIOD_START: _field(TimeSelector(), required=True),
                CONF_PERIOD_END: _field(TimeSelector(), required=True),
            },
            CONF_PERIOD_NAME,
            CONF_PERIOD_START,
        )
        return self._list_form("periods", CONF_PERIODS, selector, items, error)

    async def async_step_subjects(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        error = None
        if user_input is not None:
            try:
                new = clean_subjects(user_input.get(CONF_SUBJECTS, []))
            except ItemError as err:
                error = err
            else:
                return await self._replace(CONF_SUBJECTS, new)
        items = (
            user_input.get(CONF_SUBJECTS, [])
            if user_input is not None
            else self.opts[CONF_SUBJECTS]
        )
        selector = _list(
            "subject",
            {
                CONF_SUBJECT_NAME: _field(_text(), required=True),
                CONF_TEACHER: _field(_text()),
            },
            CONF_SUBJECT_NAME,
            CONF_TEACHER,
        )
        return self._list_form("subjects", CONF_SUBJECTS, selector, items, error)

    # -- renamed or removed names ------------------------------------------
    async def _replace(self, key: str, new: list[dict[str, str]]) -> ConfigFlowResult:
        """Store a new list, asking first if lessons refer to names that are gone."""
        orphans = orphaned_names(
            self.opts[CONF_LESSONS], _REFERENCES[key], [i["name"] for i in new]
        )
        if orphans:
            self._pending = (key, new, orphans)
            return await self.async_step_resolve()
        self.opts[key] = new
        self._commit()
        return await self.async_step_init()

    async def async_step_resolve(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._pending is not None
        key, new, orphans = self._pending
        if user_input is not None:
            renames = {name: user_input.get(name) or "" for name in orphans}
            self.opts[CONF_LESSONS] = apply_renames(
                self.opts[CONF_LESSONS], _REFERENCES[key], renames
            )
            self.opts[key] = new
            self._pending = None
            self._commit()
            return await self.async_step_init()
        match = (CONF_PERIOD_START, CONF_PERIOD_END) if key == CONF_PERIODS else (CONF_TEACHER,)
        guesses = guess_renames(self.opts[key], new, orphans, match)
        return self.async_show_form(
            step_id="resolve",
            data_schema=vol.Schema(
                {
                    vol.Optional(name, description=_suggest(guesses.get(name))): _names(new)
                    for name in orphans
                }
            ),
            description_placeholders={"names": ", ".join(orphans)},
        )

    # -- lessons, one list per weekday -------------------------------------
    async def _day(
        self, weekday: int, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        error = None
        if user_input is not None:
            try:
                new = clean_lessons(user_input.get(CONF_LESSONS, []), self.opts[CONF_PERIODS])
            except ItemError as err:
                error = err
            else:
                others = [x for x in self.opts[CONF_LESSONS] if x[CONF_WEEKDAY] != weekday]
                self.opts[CONF_LESSONS] = others + new
                self._commit()
                return await self.async_step_lessons()
        if user_input is not None:
            items = user_input.get(CONF_LESSONS, [])
        else:
            items = [
                {k: v for k, v in {**x, CONF_WEEKDAY: str(weekday)}.items() if v != ""}
                for x in self.opts[CONF_LESSONS]
                if x[CONF_WEEKDAY] == weekday
            ]
        # dropdowns inside a list entry are not translated by the frontend: label them here
        periods = _select(
            [
                SelectOptionDict(
                    value=p[CONF_PERIOD_NAME],
                    label=f"{p[CONF_PERIOD_NAME]} ({p[CONF_PERIOD_START]}-{p[CONF_PERIOD_END]})",
                )
                for p in self.opts[CONF_PERIODS]
            ]
        )
        day_names = WEEKDAY_NAMES.get(self.hass.config.language[:2], WEEKDAY_NAMES["en"])
        selector = _list(
            "lesson",
            {
                CONF_SUBJECT: _field(_names(self.opts[CONF_SUBJECTS]), required=True),
                CONF_PERIOD: _field(periods, required=True),
                CONF_END_PERIOD: _field(periods),
                CONF_LOCATION: _field(_text()),
                CONF_DESCRIPTION: _field(_text(multiline=True)),
                CONF_WEEKS: _field(_text(), default="all"),
                CONF_WEEKDAY: _field(
                    _select(
                        [SelectOptionDict(value=str(i), label=n) for i, n in enumerate(day_names)]
                    ),
                    required=True,
                    default=str(weekday),
                ),
            },
            CONF_SUBJECT,
            CONF_PERIOD,
        )
        return self._list_form(WEEKDAYS[weekday], CONF_LESSONS, selector, items, error)

    async def async_step_mon(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(0, user_input)

    async def async_step_tue(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(1, user_input)

    async def async_step_wed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(2, user_input)

    async def async_step_thu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(3, user_input)

    async def async_step_fri(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(4, user_input)

    async def async_step_sat(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(5, user_input)

    async def async_step_sun(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._day(6, user_input)

    # -- the time grid as text (copy between timetables) -------------------
    async def async_step_time_grid(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the grid as text; edit or paste it, or take it from another timetable."""
        errors: dict[str, str] = {}
        current = format_periods(self.opts[CONF_PERIODS])
        others = _timetable_options(self.hass, exclude=self.config_entry.entry_id)
        if user_input is not None:
            text = user_input.get("text", "").strip()
            if source_id := user_input.get("source"):
                source = self.hass.config_entries.async_get_entry(source_id)
                periods = deepcopy(source.options.get(CONF_PERIODS, [])) if source else []
                if periods:
                    return await self._replace(CONF_PERIODS, periods)
                errors["base"] = "invalid_periods"
            elif text == current:
                return await self.async_step_init()
            else:
                try:
                    return await self._replace(CONF_PERIODS, parse_periods(text))
                except ValueError:
                    errors["text"] = "invalid_periods"
        schema: dict[Any, Any] = {}
        if others:
            schema[vol.Optional("source")] = _select(others)
        schema[
            vol.Optional(
                "text",
                description={"suggested_value": user_input.get("text", "") if user_input else current},
            )
        ] = _text(multiline=True)
        return self.async_show_form(step_id="time_grid", data_schema=vol.Schema(schema), errors=errors)
