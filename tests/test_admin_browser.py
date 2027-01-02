"""The Bin Day Core admin page's scripts, driven in a real browser."""

from datetime import datetime, timedelta
from urllib.parse import urlsplit

import pytest

ADMIN = "/plugins/bin_day_core/"
LIVERPOOL = "calendar.liverpool_city_council"


def wcs_event(summary, day):
    end = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
    return {"summary": summary, "start": {"date": day}, "end": {"date": end}}


@pytest.fixture
def core(app, registry):
    module = registry.get("bin_day_core").server_module

    def save(**config):
        with app.app_context():
            module.save_config(
                {"source": "schedule", "calendar": "", "schedule": [], "mappings": {}, **config}
            )

    def load():
        with app.app_context():
            return module.load_config()

    module.save, module.load = save, load
    return module


def open_admin(tab):
    tab.goto(tab.base_url + ADMIN)
    tab.wait_for_load_state("networkidle")


def bin_rows(tab):
    return tab.locator('[data-rows="schedule"] [data-row]')


def test_choosing_a_source_shows_its_section(tab, core):
    core.save(source="schedule")
    open_admin(tab)
    calendar, schedule = (
        tab.locator(f'section[data-show-for="{k}"]') for k in ("calendar", "schedule")
    )
    assert schedule.is_visible() and not calendar.is_visible()
    tab.check('input[name="source"][value="calendar"]')
    assert calendar.is_visible() and not schedule.is_visible()


def test_add_reveals_a_new_bin_row_with_placeholders(tab, core):
    core.save(schedule=[{"label": "Refuse", "first_date": "2026-09-01", "every_weeks": 1}])
    open_admin(tab)
    tab.click('[data-add-row="schedule"]')
    assert bin_rows(tab).count() == 2
    new_name = bin_rows(tab).nth(1).locator('input[aria-label="Bin name"]')
    assert new_name.get_attribute("name") == "schedule-1-label"
    assert new_name.get_attribute("placeholder") == "Refuse"
    assert new_name.evaluate("el => el === document.activeElement")


def test_the_x_button_removes_a_row(tab, core):
    core.save(
        schedule=[
            {"label": "Refuse", "first_date": "2026-09-01", "every_weeks": 1},
            {"label": "Green", "first_date": "2026-09-01", "every_weeks": 2},
        ]
    )
    open_admin(tab)
    bin_rows(tab).nth(0).locator("[data-remove-row]").click()
    assert bin_rows(tab).count() == 1
    assert bin_rows(tab).nth(0).locator('input[aria-label="Bin name"]').input_value() == "Green"


def test_the_eye_button_hides_and_shows_a_row(tab, core):
    core.save(schedule=[{"label": "Green", "first_date": "2026-09-01", "every_weeks": 2}])
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    row.locator("[data-toggle-hide]").click()
    assert row.locator("[data-hide-input]").input_value() == "on"
    assert "is-disabled" in row.get_attribute("class")
    assert row.locator("[data-toggle-hide] i").get_attribute("class") == "ph ph-eye-slash"
    row.locator("[data-toggle-hide]").click()
    assert row.locator("[data-hide-input]").input_value() == ""


def test_custom_icon_reveals_a_name_field_with_a_live_preview(tab, core):
    core.save(schedule=[{"label": "Bulky", "first_date": "2026-09-01", "every_weeks": 1}])
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    field = row.locator("[data-icon-input]")
    browse = row.get_by_role("link", name="Browse icon names")
    assert not field.is_visible() and not browse.is_visible()
    row.locator('select[aria-label="Icon"]').select_option("custom")
    assert field.is_visible() and browse.is_visible()
    field.fill("ph-armchair")
    assert (
        row.locator(".bd-icon-preview").get_attribute("class")
        == "ph-bold ph-armchair bd-icon-preview"
    )


def test_the_icon_dropdown_shows_the_icon_chosen(tab, core):
    core.save(schedule=[{"label": "Recycling", "first_date": "2026-09-01", "every_weeks": 1}])
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    shown = row.locator(".bd-icon-preview")
    assert shown.get_attribute("class") == "ph-bold ph-recycle bd-icon-preview"
    row.locator('select[aria-label="Icon"]').select_option("leaf")
    assert shown.get_attribute("class") == "ph-bold ph-leaf bd-icon-preview"
    row.locator('select[aria-label="Icon"]').select_option("")
    assert shown.get_attribute("class") == "ph-bold ph-recycle bd-icon-preview"
    row.locator('select[aria-label="Icon"]').select_option("custom")
    assert shown.get_attribute("class") == "ph-bold ph-question bd-icon-preview"


def test_custom_colour_reveals_a_picker_kept_in_step_with_its_hex(tab, core):
    core.save(schedule=[{"label": "Bulky", "first_date": "2026-09-01", "every_weeks": 1}])
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    row.locator('select[aria-label="Bin colour"]').select_option("custom")
    hex_field = row.locator('input[aria-label="Bin colour hex code"]')
    assert hex_field.is_visible()
    picker = row.locator('input[aria-label="Bin colour picker"]')
    hex_field.fill("#7a3e9d")
    assert picker.input_value() == "#7a3e9d"
    picker.fill("#1f4fd1")
    assert hex_field.input_value() == "#1f4fd1"


def test_a_new_row_is_saved(tab, core):
    open_admin(tab)
    tab.click('[data-add-row="schedule"]')
    row = bin_rows(tab).nth(0)
    row.locator('input[aria-label="Bin name"]').fill("Recycling")
    row.locator('input[aria-label="First collection"]').fill("2026-10-07")
    row.locator('input[aria-label="Every (weeks)"]').fill("2")
    tab.click('[data-bd-form] button[type="submit"]')
    tab.wait_for_load_state("networkidle")
    [saved] = core.load()["schedule"]
    assert (saved["label"], saved["first_date"], saved["every_weeks"]) == (
        "Recycling",
        "2026-10-07",
        2,
    )


COTTAGE = "calendar.cottage"
EMPTY = "calendar.nothing_due"


@pytest.fixture
def two_calendars(ha_connected):
    ha_connected.add_calendar(
        LIVERPOOL,
        "Liverpool City Council",
        [wcs_event("Refuse", "2026-10-07"), wcs_event("Green", "2026-10-07")],
    )
    ha_connected.add_calendar(COTTAGE, "Cottage", [wcs_event("Garden waste", "2026-10-09")])
    ha_connected.add_calendar(EMPTY, "Nothing due", [])
    return ha_connected


def shown_list(tab):
    """The rows of the calendar now chosen."""
    return tab.locator("[data-calendar-rows]:not([hidden])")


def shown_titles(tab, count):
    titles = shown_list(tab).locator("[data-title-text]")
    titles.nth(count - 1).wait_for()
    return [t.inner_text() for t in titles.all()]


def choose(tab, calendar):
    tab.select_option("[data-calendar-select]", calendar)


def test_choosing_a_calendar_lists_its_bins(tab, core, two_calendars):
    core.save(source="calendar")
    open_admin(tab)
    assert not tab.locator("[data-calendar-bins]").is_visible()
    choose(tab, LIVERPOOL)
    assert shown_titles(tab, 2) == ["Refuse", "Green"]
    names = [i.get_attribute("name") for i in shown_list(tab).locator("[name$=-match]").all()]
    assert names == ["mappings-0-match", "mappings-1-match"]
    assert tab.locator("[data-calendar-bins]").is_visible()


def test_switching_calendar_shows_only_that_calendars_bins(tab, core, two_calendars):
    core.save(source="calendar", calendar=LIVERPOOL)
    open_admin(tab)
    assert shown_titles(tab, 2) == ["Refuse", "Green"]
    choose(tab, COTTAGE)
    assert shown_titles(tab, 1) == ["Garden waste"]
    assert shown_list(tab).count() == 1
    choose(tab, LIVERPOOL)
    assert shown_titles(tab, 2) == ["Refuse", "Green"]
    choose(tab, "")
    assert not tab.locator("[data-calendar-bins]").is_visible()


def test_the_line_above_the_bins_follows_the_chosen_calendar(tab, core, two_calendars):
    core.save(source="calendar", calendar=LIVERPOOL)
    open_admin(tab)
    status = tab.locator("[data-titles-status]")
    choose(tab, EMPTY)
    tab.wait_for_function(
        "document.querySelector('[data-titles-status]').textContent.startsWith('No bin')"
    )
    assert status.inner_text() == "No bin collections in the next 8 weeks."
    choose(tab, LIVERPOOL)
    assert status.text_content() == ""
    choose(tab, EMPTY)
    assert status.inner_text() == "No bin collections in the next 8 weeks."


def test_a_calendars_saved_settings_come_with_its_bins(tab, core, two_calendars):
    refuse = {"match": "refuse", "label": "", "icon": "", "body_colour": "purple"}
    core.save(
        source="calendar",
        mappings={LIVERPOOL: [{**refuse, "lid_colour": "", "hide": False}]},
    )
    open_admin(tab)
    choose(tab, LIVERPOOL)
    assert shown_titles(tab, 2) == ["Refuse", "Green"]
    body = shown_list(tab).locator('select[aria-label="Bin colour"]').first
    assert body.input_value() == "purple"


def test_the_steps_for_renamed_bins_show_only_with_their_calendar(tab, core, two_calendars):
    old = {"match": "Brown bin", "label": "", "icon": "leaf", "body_colour": "", "lid_colour": ""}
    core.save(source="calendar", calendar=LIVERPOOL, mappings={COTTAGE: [{**old, "hide": False}]})
    open_admin(tab)
    steps = tab.locator(".bd-renamed")
    shown_titles(tab, 2)
    assert steps.count() == 0
    choose(tab, COTTAGE)
    shown_titles(tab, 1)
    assert steps.is_visible()
    assert steps.locator("ul li").all_inner_texts() == ["Brown bin"]
    choose(tab, LIVERPOOL)
    assert not steps.is_visible()


@pytest.mark.parametrize("width", [1280, 390])
def test_a_bin_not_in_the_calendar_has_a_triangle_that_explains_it(tab, core, two_calendars, width):
    old = {"match": "Brown bin", "label": "", "icon": "leaf", "body_colour": "", "lid_colour": ""}
    core.save(source="calendar", calendar=LIVERPOOL, mappings={LIVERPOOL: [{**old, "hide": False}]})
    tab.set_viewport_size({"width": width, "height": 844})
    open_admin(tab)
    shown_titles(tab, 2)
    mark = shown_list(tab).locator(".bd-unused")
    assert mark.count() == 1
    row = shown_list(tab).locator("[data-row]", has=tab.locator(".bd-unused"))
    name = row.locator("input[name$=-match]")
    assert name.input_value() == "Brown bin"
    button, help_text = mark.locator("button"), mark.locator("[role=tooltip]")
    assert button.bounding_box()["x"] < name.bounding_box()["x"]
    assert not help_text.is_visible()
    button.click()
    assert help_text.is_visible()
    assert "your choices here aren't being used" in help_text.inner_text()
    scroll = tab.locator(".bd-scroll:visible")
    assert help_text.bounding_box()["y"] >= scroll.bounding_box()["y"]
    assert off_screen(tab, [help_text]) == []
    tab.keyboard.press("Escape")
    help_text.wait_for(state="hidden")  # Tesserae animates it shut


def test_edits_survive_switching_and_every_calendar_shown_is_saved(tab, core, two_calendars):
    core.save(source="calendar", calendar=LIVERPOOL)
    open_admin(tab)
    shown_titles(tab, 2)
    shown_list(tab).locator('select[aria-label="Bin colour"]').first.select_option("purple")
    choose(tab, COTTAGE)
    shown_titles(tab, 1)
    shown_list(tab).locator("[data-toggle-hide]").click()
    choose(tab, LIVERPOOL)
    assert shown_list(tab).locator('select[aria-label="Bin colour"]').first.input_value() == (
        "purple"
    )
    tab.click('[data-bd-form] button[type="submit"]')
    tab.wait_for_load_state("networkidle")
    saved = core.load()
    assert saved["calendar"] == LIVERPOOL
    liverpool = {m["match"]: m for m in saved["mappings"][LIVERPOOL]}
    assert liverpool["Refuse"]["body_colour"] == "purple"
    assert [(m["match"], m["hide"]) for m in saved["mappings"][COTTAGE]] == [("Garden waste", True)]


def test_add_a_name_adds_to_the_chosen_calendar(tab, core, two_calendars):
    core.save(source="calendar", calendar=LIVERPOOL)
    open_admin(tab)
    shown_titles(tab, 2)
    choose(tab, COTTAGE)
    shown_titles(tab, 1)
    tab.click('[data-add-row="mappings"]')
    added = shown_list(tab).locator("[data-row]").last
    assert added.locator("[data-calendar-input]").input_value() == COTTAGE
    assert added.locator("[name$=-match]").get_attribute("name") == "mappings-3-match"
    assert added.locator("[name$=-match]").evaluate("el => el === document.activeElement")


def test_behind_home_assistant_ingress_the_page_is_styled_and_works(tab, core, two_calendars):
    """Home Assistant's sidebar serves Tesserae under an ingress prefix, and anything
    asked for outside that prefix reaches Home Assistant, which answers 404."""
    ingress = "/api/hassio_ingress/abc123"
    tab.route(
        lambda url: url.startswith(tab.base_url) and not urlsplit(url).path.startswith(ingress),
        lambda route: route.fulfill(status=404),
    )
    tab.context.set_extra_http_headers({"X-Ingress-Path": ingress})
    core.save(source="schedule")
    tab.goto(tab.base_url + ingress + ADMIN)
    tab.wait_for_load_state("networkidle")
    assert tab.locator(".bd-sources").evaluate("el => getComputedStyle(el).display") == "grid"
    tab.check('input[name="source"][value="calendar"]')
    choose(tab, LIVERPOOL)
    assert shown_titles(tab, 2) == ["Refuse", "Green"]
    tab.click('[data-bd-form] button[type="submit"]')
    tab.wait_for_load_state("networkidle")
    assert urlsplit(tab.url).path == ingress + ADMIN
    saved = core.load()
    assert (saved["source"], saved["calendar"]) == ("calendar", LIVERPOOL)


# ---- phones, tablets and desktops ----------------------------------------------

PHONE = {"width": 390, "height": 844}
TABLET = {"width": 768, "height": 1024}
LAPTOP = {"width": 1000, "height": 800}  # too narrow for the schedule's 7 columns
NARROW = pytest.mark.parametrize("window", [PHONE, TABLET, LAPTOP], ids=["phone", "tablet", "1000"])


def off_screen(tab, locators):
    """The aria-labels of those of ``locators`` that run past the window's edges."""
    width = tab.viewport_size["width"]
    off = []
    for locator in locators:
        box = locator.bounding_box()
        if box["x"] < 0 or box["x"] + box["width"] > width:
            off.append(locator.get_attribute("aria-label"))
    return off


@NARROW
def test_narrow_every_control_in_a_bin_row_is_on_screen(tab, core, window):
    core.save(schedule=[{"label": "Recycling", "first_date": "2026-09-01", "every_weeks": 2}])
    tab.set_viewport_size(window)
    open_admin(tab)
    controls = bin_rows(tab).nth(0).locator("input:visible, select:visible, button:visible")
    assert controls.count() == 8
    assert off_screen(tab, controls.all()) == []


@NARROW
def test_narrow_every_control_in_a_calendar_row_is_on_screen(tab, core, two_calendars, window):
    core.save(source="calendar", calendar=LIVERPOOL)
    tab.set_viewport_size(window)
    open_admin(tab)
    shown_titles(tab, 2)
    row = shown_list(tab).locator("[data-row]").first
    controls = row.locator("input:visible, select:visible, button:visible")
    assert controls.count() == 5
    assert off_screen(tab, controls.all()) == []


def test_on_a_phone_each_field_is_labelled_beside_it_in_place_of_the_headings(tab, core):
    core.save(schedule=[{"label": "Recycling", "first_date": "2026-09-01", "every_weeks": 2}])
    tab.set_viewport_size(PHONE)
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    shown = [label.inner_text() for label in row.locator(".bd-label").all() if label.is_visible()]
    assert shown == [
        "First collection",
        "Every (weeks)",
        "Icon",
        "Bin colour",
        "Lid colour",
    ]
    assert not tab.locator(".bd-head.bd-bin").is_visible()
    label = row.locator(".bd-label", has_text="Lid colour").bounding_box()
    select = row.locator('select[aria-label="Lid colour"]').bounding_box()
    assert label["x"] + label["width"] <= select["x"]
    middle = label["y"] + label["height"] / 2
    assert select["y"] < middle < select["y"] + select["height"]


def test_on_a_phone_the_row_buttons_are_big_enough_to_tap(tab, core):
    core.save(schedule=[{"label": "Recycling", "first_date": "2026-09-01", "every_weeks": 2}])
    tab.set_viewport_size(PHONE)
    open_admin(tab)
    for button in bin_rows(tab).nth(0).locator("button").all():
        box = button.bounding_box()
        assert box["width"] >= 40 and box["height"] >= 40


def test_on_a_desktop_the_bins_are_a_table_that_fits_the_window(tab, core):
    core.save(schedule=[{"label": "Recycling", "first_date": "2026-09-01", "every_weeks": 2}])
    width = 1280
    tab.set_viewport_size({"width": width, "height": 800})
    open_admin(tab)
    row = bin_rows(tab).nth(0)
    assert tab.locator(".bd-head.bd-bin").is_visible()
    assert not any(label.is_visible() for label in row.locator(".bd-label").all())
    name = row.locator('input[aria-label="Bin name"]').bounding_box()
    for control in row.locator("input:visible, select:visible, button:visible").all():
        box = control.bounding_box()
        assert box["y"] < name["y"] + name["height"] and name["y"] < box["y"] + box["height"]
    card = tab.locator('section[data-show-for="schedule"]').bounding_box()
    assert card["x"] + card["width"] <= width


TEXT_ROOM = """el => {
  const style = getComputedStyle(el), pen = document.createElement("canvas").getContext("2d");
  pen.font = style.font;
  const room = el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
  return room - pen.measureText(el.selectedOptions[0].text).width;
}"""


@pytest.mark.parametrize("design", ["paper", "classic"])
def test_a_desktop_tables_dropdowns_show_their_whole_choice(app, tab, core, design):
    app.config["SETTINGS_STORE"].patch_section("app", {"ui_design": design})
    names = ["Blue recycling bin", "Green lidded garden waste"]
    core.save(schedule=[{"label": n, "first_date": "2026-09-01", "every_weeks": 2} for n in names])
    tab.set_viewport_size({"width": 1280, "height": 800})
    open_admin(tab)
    dropdowns = bin_rows(tab).locator("select")
    assert dropdowns.count() == 6
    for dropdown in dropdowns.all():
        assert dropdown.evaluate(TEXT_ROOM) >= 0, dropdown.input_value()
