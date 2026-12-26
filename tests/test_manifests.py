"""plugin.json contracts, checked against the pinned Tesserae host."""

import json

import pytest

from bin_day_core.bin_logic import parse_cutoff
from conftest import HAVE_TESSERAE, REPO, TESSERAE_SRC

pytestmark = pytest.mark.skipif(not HAVE_TESSERAE, reason="needs a Tesserae checkout")


def manifest(folder):
    return json.loads((REPO / folder / "plugin.json").read_text())


def cell_option(name):
    return next(o for o in manifest("bin_day")["cell_options"] if o["name"] == name)


@pytest.mark.parametrize("folder", ["bin_day", "bin_day_core"])
def test_manifest_validates_against_the_host_schema(folder):
    import jsonschema

    schema = json.loads((TESSERAE_SRC / "schema" / "plugin.schema.json").read_text())
    jsonschema.validate(manifest(folder), schema)


def test_both_plugins_share_one_version():
    assert manifest("bin_day")["version"] == manifest("bin_day_core")["version"]


def test_both_need_the_tesserae_that_lets_ha_core_reach_home_assistant():
    # Older ones refuse the connection unless the core declares network:*.
    assert {manifest(f)["tesserae_min"] for f in ("bin_day", "bin_day_core")} == {"0.513.0"}


def test_the_widget_declares_it_fetches_through_its_core():
    assert manifest("bin_day")["requires"] == ["plugin:bin_day_core"]


def test_the_core_reaches_the_network_only_through_home_assistant_core():
    assert manifest("bin_day_core")["requires"] == [
        "plugin:ha_core",
        "settings:plugin/ha_core",
        "settings:app",
    ]


def test_cells_have_no_source_option_core_holds_it():
    assert "source" not in {o["name"] for o in manifest("bin_day")["cell_options"]}


def test_every_cutoff_choice_is_honoured_and_default_is_ten():
    option = cell_option("cutoff")
    values = [c["value"] for c in option["choices"]]
    assert option["default"] == "10:00"
    assert "10:00" in values
    assert [parse_cutoff(v).strftime("%H:%M") for v in values] == values


def test_title_options_come_first_and_title_shows_only_with_its_row():
    options = manifest("bin_day")["cell_options"]
    assert [o["name"] for o in options[:2]] == ["show_title", "title"]
    assert cell_option("show_title")["default"] is True
    title = cell_option("title")
    assert title["default"] == ""
    assert title["show_if"] == {"show_title": True}


def test_small_cells_offer_chips_by_default_or_the_wheelie_bins_client_js_draws():
    option = cell_option("small_cells")
    assert option["default"] == "chips"
    assert [c["value"] for c in option["choices"]] == ["chips", "bins"]


def test_show_names_defaults_on_and_follows_small_cells():
    names = [o["name"] for o in manifest("bin_day")["cell_options"]]
    assert names.index("show_names") == names.index("small_cells") + 1
    assert cell_option("show_names")["default"] is True


def test_widget_offers_the_daily_refresh(registry):
    from app.scheduled_refresh import _supported

    assert _supported("bin_day", "daily", registry)
