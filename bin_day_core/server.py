"""Bin Day Core: shared config and data for the bin_day widget.

Holds the one source every bin_day cell shows, chosen on this plugin's admin
page: a manual schedule of bins, or a Home Assistant calendar (read through
the bundled Home Assistant Core plugin) styled by title mappings. Builds the
collection-days payload a cell shows; the bin_day widget reaches this module
through the plugin registry.
"""

import importlib.util
import json
import re
import sys
import threading
import urllib.error
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

PLUGIN_ID = "bin_day_core"
_HERE = Path(__file__).resolve().parent


def _load_logic():
    """Load the bin_logic package by path: Tesserae imports this file with no
    parent package, so a normal relative import cannot reach it. Any copy
    from an earlier load is dropped first, so a plugin reload or update
    picks up the new code."""
    name = "_tesserae_plugins.bin_day_core.bin_logic"
    for loaded in [n for n in sys.modules if n == name or n.startswith(f"{name}.")]:
        del sys.modules[loaded]
    package = _HERE / "bin_logic"
    spec = importlib.util.spec_from_file_location(
        name, package / "__init__.py", submodule_search_locations=[str(package)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


logic = _load_logic()

DEFAULT_CONFIG = {"source": "schedule", "calendar": "", "schedule": [], "mappings": {}}
DISCOVERY_DAYS = 56  # how far ahead the admin page looks for a calendar's bin titles
STRINGS = logic.load_strings()
# A dashboard's cells load at once and share files, and Windows won't replace an open one.
_FILES = threading.Lock()


def _translator():
    """``t(key, **values)`` in the language chosen in Tesserae's settings. A
    cell's fetch isn't told its device's language, so its errors use this too."""
    try:
        from app.locale_resolve import resolve_locale

        locale = resolve_locale(current_app.config["SETTINGS_STORE"].get_section("app") or {})
    except Exception:  # noqa: BLE001 - internal host API; fall back to English
        locale = "en"
    return logic.translator(STRINGS, locale)


def _data_dir():
    # This plugin's own registry entry, named by a constant: Studio's linter
    # reads a quoted id here as fetching through another plugin.
    return current_app.config["PLUGIN_REGISTRY"].get(PLUGIN_ID).data_dir


def _config_path():
    return _data_dir() / "config.json"


def load_config():
    """The saved config, with defaults for anything missing or unreadable."""
    try:
        raw = _read_json(_config_path())
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    calendar = raw.get("calendar") if isinstance(raw.get("calendar"), str) else ""
    return {
        "source": raw.get("source") if raw.get("source") in logic.config.SOURCES else "schedule",
        "calendar": calendar,
        "schedule": raw.get("schedule") if isinstance(raw.get("schedule"), list) else [],
        "mappings": _mappings_by_calendar(raw.get("mappings"), calendar),
    }


def _mappings_by_calendar(mappings, calendar):
    """``{calendar: [mapping, ...]}``. Mappings saved before each calendar
    had its own were one list: they belong to the calendar saved with them."""
    if isinstance(mappings, list):
        return {calendar: mappings} if calendar else {}
    if not isinstance(mappings, dict):
        return {}
    return {cal: rows for cal, rows in mappings.items() if isinstance(rows, list)}


def _read_json(path):
    with _FILES:
        return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path, value):
    """Write atomically so a crash mid-write never leaves a corrupt file."""
    tmp = path.with_suffix(".json.tmp")
    with _FILES:
        tmp.write_text(json.dumps(value, indent=2), encoding="utf-8")
        tmp.replace(path)


def save_config(config):
    _write_json(_config_path(), config)


def _now():
    """Now in the Tesserae server's timezone."""
    try:
        from app.tz_resolve import app_timezone

        return datetime.now(app_timezone())
    except Exception:  # noqa: BLE001 - internal host API; fall back to local time
        return datetime.now().astimezone()


def _ha_core():
    """Home Assistant Core's module once it is installed and connected, else None."""
    plugin = current_app.config["PLUGIN_REGISTRY"].get("ha_core")
    ha = plugin.server_module if plugin is not None else None
    return ha if ha is not None and ha.is_configured() else None


def _cache_path(entity_id):
    folder = _data_dir() / "ha_cache"
    folder.mkdir(exist_ok=True)
    return folder / f"{re.sub(r'[^a-z0-9_.]', '_', entity_id)}.json"


def _read_cache(entity_id):
    """The last HA answer for ``entity_id`` as ``{fetched_at, events}``, or {}."""
    try:
        cached = _read_json(_cache_path(entity_id))
    except (OSError, ValueError):
        return {}
    if not isinstance(cached, dict) or not isinstance(cached.get("events"), list):
        return {}
    return cached


def _fetch_events(ha, entity_id, now, days=logic.calendar.QUERY_DAYS):
    """The calendar's events, or None if HA answered with something other than
    a list of them. ha_core's own errors are left to the caller."""
    start, end = logic.calendar_query_range(now, days)
    events = ha.request_json(f"/api/calendars/{quote(entity_id)}?start={start}&end={end}")
    return events if isinstance(events, list) else None


def _calendar_missing(ha, entity_id, err):
    """HA answers a 400 for an unknown calendar (and for a bad query), so a
    400 is only "missing" when the entity's state is a 404 too."""
    if not (isinstance(err, urllib.error.HTTPError) and err.code == 400):
        return False
    try:
        ha.get_state(entity_id)
    except Exception as state_err:  # noqa: BLE001 - any failure: not provably missing
        return isinstance(state_err, urllib.error.HTTPError) and state_err.code == 404
    return False


def _calendar_payload(entity_id, mappings, cutoff, fresh, eink, t):
    """Payload from a Home Assistant calendar. Answers are cached for an hour;
    if HA fails, a cached answer up to a day old is used instead."""
    ha = _ha_core()
    if ha is None:
        return {"error": t("needs_ha_core")}
    now = _now()
    cached = _read_cache(entity_id)
    state = logic.cache_state(cached.get("fetched_at"), now)
    if state == "fresh" and not fresh:
        events = cached["events"]
    else:
        try:
            events = _fetch_events(ha, entity_id, now)
        except Exception as err:  # noqa: BLE001 - ha_core raises urllib, OS and runtime errors
            if _calendar_missing(ha, entity_id, err):
                return {"error": t("calendar_missing", calendar=entity_id)}
            events, problem = None, ha.coerce_error(err)
        else:
            problem = t("not_a_list")  # what None from _fetch_events means
        if events is not None:
            _write_json(_cache_path(entity_id), {"fetched_at": now.isoformat(), "events": events})
        elif state == "expired":
            return {"error": t("calendar_not_loaded", calendar=entity_id, problem=problem)}
        else:
            events = cached["events"]
    return logic.calendar_payload(events, mappings, now, logic.parse_cutoff(cutoff), eink)


def collections(cutoff, fresh=False, colours=None):
    """The bin_day payload for Bin Day Core's source and a cell's ``cutoff``
    and ``colours`` options, or ``{"error": ...}`` for the cell's error tile.
    ``fresh`` skips the Home Assistant cache. Never raises."""
    t = _translator()
    eink = colours == "eink"
    config = load_config()
    if config["source"] == "calendar":
        if not config["calendar"]:
            return {"error": t("needs_calendar")}
        mappings = config["mappings"].get(config["calendar"], [])
        return _calendar_payload(config["calendar"], mappings, cutoff, fresh, eink, t)
    if not config["schedule"]:
        return {"error": t("needs_bins")}
    try:
        return logic.fixed_rule_payload(
            config["schedule"], _now(), logic.parse_cutoff(cutoff), eink
        )
    except ValueError as err:
        return {"error": t("fix_bins", problem=err)}


# ---- admin page --------------------------------------------------------------

ICON_NAMES = {
    icon: f"icon_{material}" for material, (icon, _) in logic.resolve.MATERIAL_STYLES.items()
}
COLOUR_NAMES = {name: f"colour_{name}" for name in logic.palette.SCREEN_PALETTE}
# Each style's dropdown: the values it lists, and the string that names each.
_STYLE_NAMES = {"icon": ICON_NAMES, "body_colour": COLOUR_NAMES, "lid_colour": COLOUR_NAMES}


def _choices(names, t):
    """A dropdown's ``(value, name)`` options."""
    return [("", t("automatic"))] + [(value, t(key)) for value, key in names.items()]


def _automatic(title, row, field, t):
    """``(value, name)``: what ``field`` left on Automatic comes out as for a
    bin called ``title``, given the row's other choices, and its name on the
    page: ("blue", "Blue"), ("trash", "Refuse"), ("", "No icon")."""
    others = {f: row.get(f) for f in _STYLE_NAMES if f != field}
    value = logic.resolve_stream(title, overrides=others)[field] or ""
    key = _STYLE_NAMES[field].get(value)
    return value, t(key) if key else value or t("no_icon")


def _row_view(row, t, title="", **extra):
    """A saved row for the page: each style as a dropdown choice, or "custom"
    with the typed value alongside, and, for a bin called ``title``, what
    Automatic would give (``<field>_auto``) and its name (``<field>_auto_name``)."""
    view = {**row, **extra}
    title = logic.resolve.clean_text(title)
    for field, known in _STYLE_NAMES.items():
        value = row.get(field) or ""
        custom = bool(value) and value not in known
        view[f"{field}_choice"] = logic.config.CUSTOM if custom else value
        view[f"{field}_custom"] = value if custom else ""
        auto = _automatic(title, row, field, t) if title else ("", "")
        view[f"{field}_auto"], view[f"{field}_auto_name"] = auto
    return view


def _calendar_options():
    """``(options, problem)``: HA's calendar entities as ``(value, label)``, or
    a sentence saying why there are none."""
    ha = _ha_core()
    if ha is None:
        return [], "unconfigured"
    entries = ha.entity_choices(domains=("calendar",))
    options = [(e["value"], e["label"]) for e in entries if e["value"]]
    return options, (None if options or not entries else "unreachable")


def discover_titles(entity_id, t):
    """``(titles, error)``: each bin title in the calendar's next weeks."""
    ha = _ha_core()
    if ha is None:
        return [], t("needs_ha_core")
    try:
        events = _fetch_events(ha, entity_id, _now(), DISCOVERY_DAYS)
    except Exception as err:  # noqa: BLE001 - surfaced on the page, never raised
        problem = ha.coerce_error(err)
        return [], t("calendar_not_read", calendar=entity_id, problem=problem)
    if events is None:
        return [], t("calendar_not_read", calendar=entity_id, problem=t("not_a_list"))
    return logic.distinct_titles(events), None


def _mapping_views(mappings, titles, t, unused=()):
    """A row per title in the calendar, carrying its saved mapping, then the
    saved mappings for other names as editable rows, marked if ``unused``
    names them."""
    saved = {m["match"].casefold(): m for m in mappings}
    blank = dict.fromkeys(("label", *_STYLE_NAMES), "")
    rows = []
    for title in titles:
        row = saved.pop(title.casefold(), None) or {**blank, "hide": False}
        rows.append(_row_view({**row, "match": title}, t, title, discovered=True))
    rows += [_row_view(m, t, discovered=False, unused=m["match"] in unused) for m in saved.values()]
    return rows


def _row_list(calendar, mappings, titles, t):
    """What _rows.html's calendar_rows shows for one calendar. ``unused`` names
    the saved bins it doesn't have; with no titles to go by, none. They look
    ``renamed`` if it also has a name never saved: a save keeps a row for every
    bin in the calendar, so one only out of season leaves no new name."""
    unused = logic.unused_names(mappings, titles) if titles else []
    saved = {m["match"].casefold() for m in mappings}
    return {
        "calendar": calendar,
        "rows": _mapping_views(mappings, titles, t, unused),
        "unused": unused,
        "renamed": bool(unused) and any(title.casefold() not in saved for title in titles),
        "start": 0,
    }


def _titles_status(titles, error, t):
    """The line shown above a calendar's rows."""
    if error:
        return error
    return "" if titles else t("no_collections")


def _mapping_lists(config, ha_problem, posted, t):
    """``(lists, status)``: the chosen calendar's rows, with its bins read from
    Home Assistant unless ``ha_problem``, and the line above them. After a
    failed save (``posted``), every other calendar's posted rows too, so no
    edit is lost."""
    calendar, lists, status = config["calendar"], [], ""
    if calendar:
        titles = []
        if config["source"] == "calendar" and not ha_problem:
            titles, error = discover_titles(calendar, t)
            status = _titles_status(titles, error, t)
        lists.append(_row_list(calendar, config["mappings"].get(calendar, []), titles, t))
    for other, mappings in config["mappings"].items() if posted else ():
        if other != calendar:
            lists.append(_row_list(other, mappings, [], t))
    start = 0
    for row_list in lists:
        row_list["start"], start = start, start + len(row_list["rows"])
    return lists, status


def _row_context(t):
    """What _rows.html's macros read."""
    return {
        "t": t,
        "icon_choices": _choices(ICON_NAMES, t),
        "colour_choices": _choices(COLOUR_NAMES, t),
        "max_every_weeks": logic.schedule.MAX_EVERY_WEEKS,
    }


def _render_admin(config, t, errors=(), posted=False):
    options, ha_problem = _calendar_options()
    lists, status = _mapping_lists(config, ha_problem, posted, t)
    return render_template(
        "bin_day_core/index.html",
        bin_config=config,  # not ``config``: Tesserae's page frame reads its own
        errors=errors,
        calendar_options=options,
        ha_problem=ha_problem,
        titles_status=status,
        schedule_rows=[_row_view(row, t, row.get("label")) for row in config["schedule"]],
        mapping_lists=lists,
        blank_row=_row_view(dict.fromkeys(("label", *_STYLE_NAMES), ""), t, hide=False),
        **_row_context(t),
    )


def blueprint():
    bp = Blueprint("bin_day_core_admin", __name__, template_folder="templates")

    @bp.get("/")
    def index():
        return _render_admin(load_config(), _translator())

    @bp.post("/save")
    def save():
        t = _translator()
        config, errors = logic.parse_admin_form(request.form, t)
        if errors:
            return _render_admin(config, t, errors, posted=True), 400
        # Calendars the page didn't show keep their saved mappings.
        config["mappings"] = {**load_config()["mappings"], **config["mappings"]}
        save_config(config)
        flash(t("saved"), "ok")
        return redirect(url_for("bin_day_core_admin.index"))

    @bp.get("/rows")
    def rows():
        """One calendar's rows, for when it is chosen on the page: its bins
        from Home Assistant with that calendar's saved mappings. The page
        renumbers them to follow its other rows."""
        t = _translator()
        calendar = request.args.get("calendar", "")
        titles, error = discover_titles(calendar, t)
        row_list = _row_list(calendar, load_config()["mappings"].get(calendar, []), titles, t)
        html = render_template("bin_day_core/calendar_rows.html", list=row_list, **_row_context(t))
        return jsonify({"html": html.strip(), "status": _titles_status(titles, error, t)})

    return bp
