# Developing Bin Day

How to set up a development copy of Bin Day, run its tests, try it in a
local Tesserae, and render its screenshots. For installing and using the
widget, see the [README](../README.md).

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 and the dev tools for you)
- Node.js 22.8 or newer, for the client tests (no npm packages needed)
- git

## Setup

The integration tests and the screenshot tool run the plugins inside a real
Tesserae app, so clone the pinned Tesserae release into `.tesserae/`
(gitignored), then install everything:

```sh
git clone --depth 1 --branch v0.579.0 https://github.com/dmellok/tesserae .tesserae
uv sync
```

`uv sync` installs pytest, ruff and the Tesserae checkout (editable) with its
dependencies into `.venv/`. To test against a different checkout, set
`TESSERAE_SRC=/path/to/tesserae`.

## Running the tests

### Everything

```sh
uv run pytest     # Python: unit + integration tests, with branch coverage
npm test          # client.js tests, with coverage
```

`uv run pytest` fails if branch coverage of `bin_day/` and `bin_day_core/`
drops below 95%, and prints a missing-lines report. The admin page's browser
tests drive headless Chromium through Playwright and skip, saying how to
install it, when none is found (see [Screenshots](#screenshots) for the
fallback to an installed build). `npm test` runs Node's
built-in test runner over `tests/js/` and fails below 95% line, 90% branch
or 95% function coverage of `bin_day/client.js`.

### Narrower runs

```sh
uv run pytest tests/test_resolve.py          # one file
uv run pytest -k cutoff                      # tests whose name matches
uv run pytest --no-cov -x                    # no coverage gate, stop at first failure
node --test tests/js/client.test.js          # client tests without coverage
```

Run a subset with `--no-cov`, or the coverage gate fails on the code that
subset doesn't reach.

### The plugins' smoke tests

`bin_day/tests/test_smoke.py` and `bin_day_core/tests/test_smoke.py` follow
Tesserae's smoke test pattern and ship in the release, as Tesserae's own
widgets' do. They render the widget at each size and as each canvas fragment,
and open and save the admin page. They use only the `client` fixture, which
the root `conftest.py` defines just as Tesserae's own root conftest does, so
they run unchanged in a Tesserae checkout with both folders in its
`plugins/`:

```sh
./.venv/bin/python -m pytest plugins/bin_day plugins/bin_day_core -q
```

### Without a Tesserae checkout

The pure-logic tests need nothing but Python:

```sh
uv run --frozen --no-group host pytest --no-cov
```

The integration tests skip with a message pointing here.

### Lint

```sh
uv run ruff check . && uv run ruff format --check .
node --check bin_day/client.js bin_day_core/static/admin.js
```

### What the tests cover

| Tests | Covers |
| --- | --- |
| `test_resolve.py` | Event title to icon and colours: user mappings, colour words, lid colours ("blue lid"), material keywords, fallback; a second language's words; Liverpool and Stockport titles; hiding a title |
| `test_schedule.py` | Fixed-rule dates: 1 to 8 weekly cycles and their phase, future start, year boundary, clock changes |
| `test_collections.py` | The 0 to 7 day window, the cutoff time, same-day merge, de-duplication, the `next_change_at` refresh hint |
| `test_palette.py` | Colour names to hex, a black or white icon that contrasts with each bin and chip fill, and each bin's black-and-white fill |
| `test_config.py` | Parsing and validating the admin form: source, calendar, bins, each calendar's title mappings, custom icons and colours, hidden rows |
| `test_payload.py` | The data a cell receives from `fetch()`, with the next collection in brief for canvas bindings |
| `test_calendar.py` | Home Assistant events to dates (all-day and timed, across clock changes), the query range, cache freshness |
| `test_ha_source.py` | The calendar source end to end against a fake Home Assistant: the calendar chosen in Core, query, renamed calendar, not connected, an answer that isn't a list, the 1-hour cache and 24-hour fallback, and the calls getting through Tesserae's network checks with the declared `requires` (and failing without `plugin:ha_core`) |
| `test_plugins_load.py`, `test_manifests.py` | Both plugins load in Tesserae, validate against its schema, declare their `requires`, offer the title, cutoff, colour, small-cell and bin-name options in order, and a daily refresh |
| `test_widget.py` | `fetch()` end to end, including every error tile, and the `data_schema` matching its fields, with a sample in its shape |
| `test_admin.py`, `test_core_server.py` | The admin page (source, bins, a calendar's bin names and its own saved settings, the rows endpoint, saving and its errors, links under Home Assistant's ingress prefix), config storage and its older shape, timezone and plugin reload |
| `test_admin_browser.py` | The admin page in headless Chromium: switching source, adding, removing and hiding rows, the custom icon and colour fields, switching calendars (only that calendar's bins show, unsaved edits survive, every calendar shown is saved), the page opened through Home Assistant's sidebar (ingress), and phone, tablet and 1000px widths, where each bin becomes a card with every control on screen, its fields labelled beside them and buttons big enough to tap, while a desktop keeps the table |
| `test_preview_scenarios.py` | Each screenshot scenario shows what it is named for; the docs have each docs scenario's images, and the README a picture of the admin page for each source |
| `test_release.py` | Every root folder other than the two plugins is left out of the release tarball, as is the root `conftest.py`; the plugins' smoke tests ship |
| `test_widget_browser.py` | The widget in headless Chromium at the cell sizes dashboards give it: every layout reading title bar, bins, then days left from the top left, fitting its cell; text following the style's type scale; black and white in the theme's inks; dividers only where the style draws rules; day labels never cut short, nor the bottoms of letters such as "g"; Auto colours following a theme set on the cell; small cells' wheelie bins taller than their count; bins growing when names are hidden; a long title; each canvas fragment fitting its box from the top left at its default size and smaller and larger, the bins and countdown growing with it |
| `tests/js/client.test.js` | Day labels, chip overflow, the markup order of every layout, the title bar and its options, Show bin names, small cells with wheelie bins, each canvas fragment's markup, every word coming from `strings/en.json`, HTML and CSS escaping |
| `test_strings.py` | Every language's strings files have the English keys and placeholders, and it has a bin words file naming every material and colour; falling back to the base language, then English; and, in a made-up language, that no word on Bin Day Core's page, or in a cell's errors, is left in English |
| `bin_day/tests/`, `bin_day_core/tests/` | The plugins' smoke tests (above) |

### How the integration tests work

The root `conftest.py` creates a Tesserae app in testing mode with a throwaway
data folder per test, and symlinks `bin_day/` and `bin_day_core/` into it as
pushed widgets, the same way a developer push installs them. Tests render a
cell through Tesserae's `/_test/render` route and read back the JSON that
`fetch()` handed it. The clock is pinned by patching `_now()` on the
`bin_day_core` server module, so date-dependent results are fixed.

The Home Assistant tests run a small fake Home Assistant HTTP server (the
`FakeHA` class in `preview/fake_ha.py`, shared with the screenshot tool) on a local port and point the bundled
Home Assistant Core plugin at it, so the real request code, auth header and
Tesserae's network permission checks all run. It answers like Home Assistant
does, including a 400 for an unknown calendar, and can be told to fail or
stop.

## Adding a language

Each language has three files, named by its tag (`nl.json`, `pt-BR.json`): its
strings for each plugin, and the words Bin Day looks for in bins' names:

1. Copy `bin_day/strings/en.json` to `bin_day/strings/<tag>.json` (the words
   on the widget), and add the tag to `locales` in `bin_day/plugin.json`.
2. Copy `bin_day_core/strings/en.json` to `bin_day_core/strings/<tag>.json`
   (Bin Day Core's page and the errors a cell shows, except the one saying
   Bin Day Core itself is missing, which stays in English). Nothing else to declare:
   Tesserae accepts `locales` only from widgets, so Bin Day Core reads its own
   files.
3. Translate the text on the right of each line. Keep the keys and anything in
   braces, such as `{n}` or `{link}`, as they are. Keep the names of Tesserae's
   own menus ("Settings, Widgets, Home Assistant Core") as Tesserae shows them.
   Keep `automatic_gives` short ("(auto)"), or the dropdowns cut it off.
4. Copy `bin_day_core/bin_words/en.json` to `bin_day_core/bin_words/<tag>.json`
   and replace its words with your language's (see [Bin words](#bin-words)). A
   regional language such as `pt-BR` can do without, if `pt` has one.

Tesserae can also translate the widget's options in the dashboard editor
(their labels and help, not the choices in a dropdown). To include them, add
keys such as `cell_options.show_title.label` and `cell_options.show_title.help`
to the widget's file. They are optional, and `en.json` doesn't list them: the
English is in `bin_day/plugin.json`.

The widget uses each device's language. Bin Day Core's page and errors use the
one in Tesserae's Settings, Server. Anything missing falls back to English.

### Bin words

Bin Day picks a bin's icon and colours from the words in its name, listed in
`bin_day_core/bin_words/`. It reads every language's words at once, whatever
language Tesserae is set to. In each file:

- `materials` and `colours`: the words for each, in lower case, with every form
  a name might use ("blauw", "blauwe"). A space also matches a hyphen or
  nothing: "tuin afval" finds "tuin-afval" and "tuinafval". Otherwise only
  whole words count. Underscores in a bin's name are read as spaces.
- `lid`: the words for a lid, which follow a colour ("groen deksel").
- `joined_endings`: words that may be joined to the end of a material, for
  languages that write "papierbak" as one word. Leave it empty (`[]`) if yours
  doesn't.

Leave out a word that means something else in another language's bin names.
"Plastic" as recycling, for example, would turn the English "Plastic and glass"
from glass into recycling.

With its words in place, translate the example names in `schedule_help` too, and
check they come out as the sentence says. Translate "Green" in
`calendar_bins_help` too: it stands for a name that is only a colour.

`uv run pytest --no-cov tests/test_strings.py` checks the files.

## Trying it by hand

```sh
uv run preview/serve.py      # then open http://127.0.0.1:8765/
```

Runs Tesserae's own dev server from `.tesserae/` with both plugins linked in,
listening on this machine only, with reload on. Everything it stores (the
admin password it asks for on first visit, your bins, a Home Assistant URL
and token) lives in `.devdata/` (gitignored); delete that folder to start over.

- Where the bins come from and how each looks: Widgets menu, Admin pages,
  Bin Day Core.
- Home Assistant calendars: Settings, Widgets, Home Assistant Core, then your
  HA URL and a long-lived access token (HA: your profile, Security).
- Every size at once, with a form for the cell options:
  <http://127.0.0.1:8765/_test/preview?plugin=bin_day>

## Screenshots

```sh
uv run preview/shoot.py
```

Renders the widget in every scenario in `preview/scenarios.py` at every size
(xs 180×180, sm 380×240, md 640×400, lg 1200×800) and writes:

```
screenshots/                 gitignored, always the latest run
  index.html                 contact sheet: one row per scenario
  next-week/xs.png ... lg.png
  dark-mode/  eink-colours/
  today/  after-cutoff/  colour-names/  busy-day/  busy-second-day/
  overflow/  overflow-second-day/  black-and-white/  palette-dark/  palette-light/
  solid-bins/  no-names/  custom-title/  solid-bins-dark/  solid-bins-mono/
  lid-colours/  lid-colours-mono/
  mixed-bins/  set-by-hand/  wheelie-small/  wheelie-small-one/  wheelie-small-busy/
  empty/  error/
```

Open `screenshots/index.html` to compare everything at once. Options, all
repeatable:

```sh
uv run preview/shoot.py -s today -s empty     # only these scenarios
uv run preview/shoot.py -z xs -z sm           # only these sizes
uv run preview/shoot.py -t dark -t paper      # other themes, saved as <size>-<theme>.png
uv run preview/shoot.py --e6                  # also <size>-e6.png: as a Spectra 6 panel prints it
uv run preview/shoot.py -d 400x240 -d 800x480 # cells of any size, saved as <W>x<H>.png
```

A `-d` cell gets the size class Tesserae would give it on a panel (from its
longer side), so `-d 400x240` shows what a quarter of the E1002's 800x480
screen looks like.

`--e6` runs each shot through Tesserae's own quantiser, dithering it to the
six Spectra 6 inks as the reTerminal E1002's packer does, and draws each ink
in its measured colour: a preview of the printed panel. The `palette-dark`
and `palette-light` scenarios lay out every bin colour for checking this.

A full run replaces the folder; a narrower run updates only the shots it
takes. Each scenario has its own bins and pinned clock; to add
one, add a `Scenario` to `preview/scenarios.py` with the days and icons it
should show, which `test_preview_scenarios.py` checks.

`uv run preview/shoot.py --docs` renders each scenario at the sizes in its
`docs` field into `docs/images/`, the images in the README and
[bin-colours.md](bin-colours.md). It also shoots the Bin Day Core admin
page, 1280 wide, for each `AdminScenario` in `preview/scenarios.py`: one per
source, the calendar one read from a fake Home Assistant. Unlike
`screenshots/`, these are committed; render them again when a change alters
how those bins or the admin page look. A run writes every image again, so
commit only those whose pictures changed.

`docs/images/bin-day-on-reterminal-e1002.jpg` is a photo of a real panel,
not a render, with its metadata (location included) removed; `--docs`
leaves it alone.

The tool drives Chromium through Playwright. If Playwright's matching
Chromium build is missing it falls back to the newest one installed and
says so; install the matching build with
`uv run playwright install chromium --only-shell`, or point
`BIN_DAY_CHROMIUM` at a Chromium binary.

## Repository layout

```
bin_day/              display widget (plugin.json, server.py, client.js, client.css)
bin_day_core/         admin + data plugin
  bin_logic/          pure logic, no Tesserae imports; server.py loads it by path
  strings/            its words, a file per language
  bin_words/          the words read in bins' names, a file per language
  templates/          admin page
  static/             admin page script and styles
tests/                pytest suites; tests/js/ for client.js
conftest.py           the Tesserae app fixtures, shared with each plugin's tests/
preview/              screenshot scenarios and tool, local dev server
docs/                 bin colours and this guide, with example images
```

`tests/`, `preview/`, `docs/`, `.github/` and the root `conftest.py` are
export-ignored, so the release tarball holds only the plugin folders (with
their smoke tests) and root files.
