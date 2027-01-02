"""Translations: strings/*.json in each plugin, the bin words each language
needs beside them, how Bin Day Core picks a language, and that none of its
page's words are left out of the strings file."""

import json
import re
import sys
from html.parser import HTMLParser

import pytest

from bin_day_core.bin_logic import load_strings, translator
from bin_day_core.bin_logic.palette import SCREEN_PALETTE
from bin_day_core.bin_logic.resolve import BIN_WORDS, MATERIAL_STYLES
from conftest import PLUGIN_FOLDERS, REPO

INDEX = "/plugins/bin_day_core/"
FILES = [
    path for folder in PLUGIN_FOLDERS for path in sorted((REPO / folder).glob("strings/*.json"))
]
OPTION_KEY = re.compile(r"cell_options\.\w+\.(label|help|placeholder)")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def placeholders(text):
    return sorted(re.findall(r"\{\w+\}", text))


class TestFiles:
    @pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.parent.name}-{p.stem}")
    def test_a_language_has_every_english_key_and_its_placeholders(self, path):
        english, strings = read(path.with_name("en.json")), read(path)
        # The widget's editor labels are optional, and only where Tesserae looks.
        own = {key: text for key, text in strings.items() if not OPTION_KEY.fullmatch(key)}
        assert own.keys() == english.keys()
        for key, text in own.items():
            assert text.strip(), f"{key} is empty"
            assert placeholders(text) == placeholders(english[key]), key

    def test_the_widget_declares_the_languages_it_ships(self):
        manifest = read(REPO / "bin_day" / "plugin.json")
        shipped = {path.stem for path in (REPO / "bin_day" / "strings").glob("*.json")}
        assert set(manifest["locales"]) == shipped


class TestBinWords:
    def test_every_language_shipped_has_its_bin_words(self):
        shipped = {path.stem for path in FILES}
        missing = {tag for tag in shipped if not {tag, tag.split("-")[0]} & BIN_WORDS.keys()}
        assert not missing, "add bin_day_core/bin_words/<tag>.json"

    @pytest.mark.parametrize("tag", BIN_WORDS)
    def test_a_language_names_every_material_and_colour(self, tag):
        words = BIN_WORDS[tag]
        assert words.keys() == {"materials", "colours", "lid", "joined_endings"}
        assert words["materials"].keys() == MATERIAL_STYLES.keys()
        assert words["colours"].keys() == SCREEN_PALETTE.keys()
        lists = [*words["materials"].values(), *words["colours"].values(), words["lid"]]
        assert all(lists)
        for word in [word for words_ in lists for word in words_] + words["joined_endings"]:
            assert word == word.strip().lower() != ""


class TestTranslator:
    STRINGS = {
        "en": {"save": "Save", "remove": "Remove", "bin": "Bin {number}"},
        "pt": {"save": "Guardar", "remove": "Remover"},
        "pt-BR": {"save": "Salvar"},
    }

    @pytest.mark.parametrize(
        ("locale", "save", "remove"),
        [
            ("en", "Save", "Remove"),
            ("pt", "Guardar", "Remover"),
            ("pt-BR", "Salvar", "Remover"),
            ("pt-AO", "Guardar", "Remover"),
            ("fi", "Save", "Remove"),
        ],
    )
    def test_falls_back_to_the_base_language_then_english(self, locale, save, remove):
        t = translator(self.STRINGS, locale)
        assert (t("save"), t("remove")) == (save, remove)

    def test_fills_in_values_and_leaves_other_braces(self):
        t = translator({"en": {"bin": "Bin {number} {typo} {"}}, "en")
        assert t("bin", number=2) == "Bin 2 {typo} {"

    @pytest.mark.parametrize(
        ("locale", "lang"), [("pt-BR", "pt-BR"), ("pt-AO", "pt"), ("fi", "en")]
    )
    def test_names_the_language_it_found(self, locale, lang):
        assert translator(self.STRINGS, locale).lang == lang

    def test_an_unknown_key_reads_as_itself(self):
        assert translator(self.STRINGS, "en")("nope") == "nope"

    def test_unreadable_files_are_skipped(self, tmp_path):
        (tmp_path / "en.json").write_text('{"save": "Save", "odd": 3}')
        (tmp_path / "nl.json").write_text('{"save": "Opslaan",')
        (tmp_path / "fr.json").write_text("[]")
        assert load_strings(tmp_path) == {"en": {"save": "Save"}}


class Words(HTMLParser):
    """Every text and spoken or shown attribute inside the page's <main>."""

    SHOWN = ("aria-label", "title", "placeholder", "data-reading", "data-unreadable")

    def __init__(self, html):
        super().__init__()
        self.found, self.inside = [], False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.inside = self.inside or tag == "main"
        if self.inside:
            self.found += [text for name, text in attrs if name in self.SHOWN and text]

    def handle_endtag(self, tag):
        self.inside = self.inside and tag != "main"

    def handle_data(self, data):
        if self.inside and data.strip():
            self.found.append(data.strip())


@pytest.fixture
def core(registry):
    return registry.get("bin_day_core").server_module


@pytest.fixture
def speak(app, core, monkeypatch):
    """Set Tesserae's language to a made-up one: each string is its key in ⟦⟧."""
    keys = core.STRINGS["en"]
    made_up = {k: f"⟦{k}{''.join(placeholders(text))}⟧" for k, text in keys.items()}
    monkeypatch.setitem(core.STRINGS, "xx", made_up)
    app.config["SETTINGS_STORE"].patch_section("app", {"locale": "xx"})


@pytest.mark.usefixtures("speak")
class TestPage:
    # Names, examples of what to type, and bins' own names: the same everywhere.
    SAME = {"Bin Day Core", "Waste Collection Schedule", "armchair", "#7a3e9d", "1"}

    @staticmethod
    def without_strings(text):
        """``text`` less its ⟦strings⟧, innermost first as one can hold another."""
        found = 1
        while found:
            text, found = re.subn(r"⟦[^⟦⟧]*⟧", "", text)
        # A link splits its sentence's ⟦ and ⟧ into separate texts.
        return re.sub(r"⟦[a-z_]+|⟧", "", text).strip()

    def test_words_between_two_strings_count_as_left_in_english(self):
        assert self.without_strings("⟦a⟦b⟧⟧ left ⟦c⟧") == "left"

    def left_in_english(self, html, *names):
        texts = [self.without_strings(text) for text in Words(html).found]
        return {text for text in texts if text} - self.SAME - set(names)

    def test_every_word_on_the_page_is_translated(self, client):
        html = client.get(INDEX).get_data(as_text=True)
        assert "⟦schedule_heading⟧" in html
        assert "⟦colour_dark_grey⟧" in html
        assert "⟦connect_ha" in html
        assert self.left_in_english(html) == set()

    def test_a_failed_save_is_explained_in_that_language(self, client):
        form = {"source": "schedule", "schedule-0-first_date": "soon"}
        resp = client.post(f"{INDEX}save", data={**form, "schedule-0-label": ""})
        html = resp.get_data(as_text=True)
        assert resp.status_code == 400
        for text in ("⟦error_bin_name1⟧", "⟦error_bin_date1⟧", "⟦error_bin_weeks", "⟦not_saved⟧"):
            assert text in html
        assert self.left_in_english(html) == set()

    def test_saved_is_said_in_that_language(self, client):
        form = {
            "source": "schedule",
            "schedule-0-label": "Blue bin",
            "schedule-0-first_date": "2026-10-07",
            "schedule-0-every_weeks": "2",
        }
        html = client.post(f"{INDEX}save", data=form, follow_redirects=True).get_data(as_text=True)
        assert "⟦saved⟧" in html
        assert "⟦automatic_gives⟦colour_blue⟧⟧" in html
        assert self.left_in_english(html) == set()

    def test_a_calendars_rows_and_status_are_translated(self, client, ha_connected):
        ha_connected.add_calendar("calendar.bins", "Bins", [])
        data = client.get(f"{INDEX}rows?calendar=calendar.bins").get_json()
        assert data["status"] == "⟦no_collections⟧"
        missing = client.get(f"{INDEX}rows?calendar=calendar.gone").get_json()
        assert missing["status"].startswith("⟦calendar_not_readcalendar.gone")

    def test_a_calendars_bins_are_translated_on_the_page(self, app, core, client, ha_connected):
        today = core._now().date().isoformat()
        event = {"summary": "Refuse", "start": {"date": today}, "end": {"date": today}}
        ha_connected.add_calendar("calendar.bins", "Bins", [event])
        saved = {"match": "Garden", "label": "", "icon": "", "body_colour": "", "lid_colour": ""}
        with app.app_context():
            core.save_config(
                {
                    **core.DEFAULT_CONFIG,
                    "source": "calendar",
                    "calendar": "calendar.bins",
                    "mappings": {"calendar.bins": [{**saved, "hide": True}]},
                }
            )
        html = client.get(INDEX).get_data(as_text=True)
        assert 'value="Garden"' in html
        assert "⟦renamed_step_find⟧" in html
        assert self.left_in_english(html, "Refuse", "Garden", "Bins (calendar.bins)") == set()

    def test_home_assistant_being_unreachable_is_translated(self, client, ha_connected):
        ha_connected.stop()
        assert "⟦ha_unreachable⟧" in client.get(INDEX).get_data(as_text=True)

    def test_the_translated_parts_name_their_language(self, client):
        html = client.get(INDEX).get_data(as_text=True)
        assert re.search(r'<form[^>]*class="form bd-form" lang="xx"', html)

    def test_a_cells_errors_are_translated(self, app, core):
        with app.app_context():
            assert core.collections("10:00") == {"error": "⟦needs_bins⟧"}
            core.save_config({**core.DEFAULT_CONFIG, "source": "calendar"})
            assert core.collections("10:00") == {"error": "⟦needs_calendar⟧"}
            core.save_config(
                {**core.DEFAULT_CONFIG, "source": "calendar", "calendar": "calendar.bins"}
            )
            assert core.collections("10:00") == {"error": "⟦needs_ha_core⟧"}


def test_words_are_english_if_the_host_helper_is_missing(app, core, speak, monkeypatch):
    # Asked of the core directly: Tesserae's own pages need the helper too.
    monkeypatch.setitem(sys.modules, "app.locale_resolve", None)
    with app.app_context():
        assert core._translator()("schedule_heading") == "Your bins"
