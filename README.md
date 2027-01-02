# Bin Day for Tesserae

A [Tesserae](https://github.com/dmellok/tesserae) widget that shows which bins
are collected in the next 7 days, and how many days until each collection.
The bins come from a Home Assistant calendar, such as the one
[Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule)
creates, or from a schedule you enter yourself.

![Bin Day at LG: tomorrow's purple refuse bin and green garden bin, and the blue recycling bin in 6 days](docs/images/solid-bins-lg.png)

It fits any cell size, from a single tile up to a full panel:

| XS | SM | MD |
| --- | --- | --- |
| ![XS: two bins, 1 day](docs/images/solid-bins-xs.png) | ![SM: a row per collection day](docs/images/solid-bins-sm.png) | ![MD: a column per collection day](docs/images/solid-bins-md.png) |

- Counts down to each collection ("Today", "Tomorrow", "6 days"), with the
  date on larger cells.
- Draws each bin in its real colours, lid included. Many councils give every
  bin the same body and tell them apart by lid, and Bin Day reads names like
  "Blue lid bin" too. See [Bin colours](docs/bin-colours.md).
- Picks an icon from the bin's name: refuse, recycling, garden, food, glass,
  paper. You can change any bin's name, icon and colours, or hide a bin you
  don't have.
- On collection day, the bins drop off at a time you choose (10:00 unless
  you change it) and the next collection shows.
- Colour for screens, exact inks for colour e-ink panels such as the Seeed
  reTerminal E1002, or black and white for mono panels.

## Examples

A real panel, then the Liverpool bins above in the dark theme, in Black &
white, and a council that tells its bins apart by lid.

**On a Seeed reTerminal E1002**, a colour e-ink panel, from a Waste
Collection Schedule calendar: a large cell and two small ones, with the
recycling collected tomorrow.

![Bin Day on a reTerminal E1002: a large cell with a blue recycling bin, Tomorrow, Tue 3 Nov; a small cell with a recycling chip and Tomorrow; and a small cell with the bin, 1 day and the date](docs/images/bin-day-on-reterminal-e1002.jpg)

**Dark theme.** Outlines follow the theme, so dark bins stay clear on a dark
background.

![Bin Day at LG in the dark theme: purple refuse and green garden bins tomorrow, recycling in 6 days](docs/images/solid-bins-dark-lg.png)

**Black & white**, for mono panels and themes. Each bin gets a fill instead
of a colour: refuse solid, garden hatched, recycling white.

![The same bins in black and white: a solid refuse bin, a hatched garden bin and a white recycling chip](docs/images/solid-bins-mono-lg.png)

**Coloured lids.** Milton Keynes' bins all have the same body, with black,
blue and red lids. Bin Day reads the lid colours from names like "Blue lid
recycling", and each chip takes its bin's lid colour.

![Dark grey bins with black and blue lids tomorrow, and a red chip for the paper bin in 6 days](docs/images/lid-colours-lg.png)

More schemes, and how to set each up: [Bin colours](docs/bin-colours.md).

## Install

Bin Day needs Tesserae 0.513 or newer.

In Tesserae, open the **Widgets** menu, choose **Browse catalog**, find **Bin
Day** and install it, then click **Restart required** at the top of the
page.

You get two widgets:

- **Bin Day**, the cell you place on a dashboard.
- **Bin Day Core**, where you set up your bins. It has a page of its own but
  no cell.

## Set up

Open Bin Day Core: **Widgets** menu, **Admin pages**, **Bin Day Core**. Choose
where your bins come from, then save.

### From a Home Assistant calendar

1. Connect Home Assistant, if you haven't already for another widget: in
   Tesserae, go to **Settings**, **Widgets**, **Home Assistant Core**, and
   enter your Home Assistant URL (such as `http://homeassistant.local:8123`)
   and a long-lived access token. To make a token in Home Assistant, open
   your profile, then the **Security** tab, then **Long-lived access tokens**.
2. In Bin Day Core, choose **Home Assistant calendar**, then your bins
   calendar.
3. Each bin in the calendar's next 8 weeks gets a row. Leave its icon and
   colours on auto, or set them. Auto names what Bin Day makes of the bin's
   name, such as "Blue (auto)". The eye button hides a bin from the
   widget. **Add a name** sets up a bin that hasn't appeared in the calendar
   yet. Each calendar keeps its own settings, so switching calendar loses
   nothing.

![Bin Day Core set to Liverpool's calendar: Refuse with a purple bin, Green with the Garden icon, and Recycling left on auto as a blue bin](docs/images/admin-calendar.png)

Bin Day checks the calendar at most once an hour. If Home Assistant can't be
reached, it keeps showing the last bins it had, for up to a day.

### From a schedule you enter

Choose **Manual schedule**, then **Add a bin** for each bin: its name, its
first collection date (any past collection date works too), and how often
it's collected (every 1 to 8 weeks). Bin Day works out the rest of the dates
from those.

![Bin Day Core with a manual schedule: Refuse, Blue recycling bin and Green lidded garden waste, each with its first collection, every 2 weeks, and its icon and colours on auto](docs/images/admin-schedule.png)

### Place the widget

Add a **Bin Day** cell to a dashboard. It has six options:

| Option | What it does |
| --- | --- |
| Show title row | Tesserae's title bar across the top of the cell, styled like every other widget's. On unless you turn it off. |
| Title | The title bar's text. Leave it empty for Bins. |
| Collection done by | After this time on collection day, that day's bins count as collected and the next collection shows instead. 10:00 unless you change it. |
| Colours | **Colour** suits screens. **Colour for e-ink** uses the exact inks of colour e-ink panels such as the reTerminal E1002, so bins print as solid ink. **Black & white** draws each bin solid, outlined or patterned, for mono panels. **Auto** uses Colour, Black & white on black and white themes such as Paper and Newsprint, or Colour for e-ink on flat ink themes such as Poster and Primary. |
| Small cells show | **Chips**, the default, shows the next two collection days in XS and SM cells, each bin as a coloured square. **Wheelie bins** shows only the next collection there, its bins drawn as large as the cell allows, for a small cell you read at a glance. MD and LG cells always draw wheelie bins. |
| Show bin names | The names above the wheelie bins, and in LG's list of later days. Turn it off and the bins grow into the space. |

With Small cells show set to Wheelie bins:

| XS | SM |
| --- | --- |
| ![XS with wheelie bins: two bins, 1 day](docs/images/wheelie-small-xs.png) | ![SM with wheelie bins: tomorrow's two bins, then the count and date](docs/images/wheelie-small-sm.png) |

Every Bin Day cell shows the same bins, from Bin Day Core.

### On a freeform canvas

On a freeform canvas dashboard, place the whole widget or one of its pieces
on its own. Each piece takes the widget's options, such as Colours and Show
bin names.

| Piece | What it shows |
| --- | --- |
| Bins | The whole widget, as in a cell. |
| Next collection | The next collection's wheelie bins, then the days left and the date. |
| Bins only | The next collection's wheelie bins and nothing else, for a layout of your own. |
| Countdown | The days left until the next collection, as large as its box allows, and the date. |
| Next two days | The next two collection days, each bin a coloured square. |

Canvas elements that read a widget's data, such as a code element, get these
fields from Bin Day:

| Field | What it holds |
| --- | --- |
| `next_days_until` | Days until the next collection: 0 for today. Empty when nothing is due in the next 7 days. |
| `next_bins` | The bins in the next collection, such as "Refuse, Green". |
| `next_date` | The next collection's date, such as 2026-10-07. |
| `days` | Each collection day in the next 7 days, with its bins' names, icons and colours. |

## Waste Collection Schedule

[Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule)
fetches collection dates from hundreds of councils and waste companies, and
creates a Home Assistant calendar for each source. Choose that calendar in
Bin Day Core. Bin Day needs every bin in the one calendar, so choose the
source's main calendar rather than one made with `use_dedicated_calendar`.

**Tip: name your bins in Waste Collection Schedule.** Its `alias` option
renames a waste type, and the new name is what its calendar events are
called, so it's also what Bin Day reads. A name that says what goes in the
bin, and its colour, needs no setting up in Bin Day Core. Its `type` can be
your council's own name for the bin, in every version. For Liverpool, whose
council calls its bins Refuse, Recycling and Green:

```yaml
waste_collection_schedule:
  sources:
    - name: liverpool_gov_uk
      args:
        uprn: "YOUR_UPRN"
      customize:
        - type: Refuse
          alias: Purple refuse bin  # the trash icon on a purple bin
        - type: Green
          alias: Garden waste       # the garden icon on a green bin
```

The same options are under **Customize** when you set Waste Collection
Schedule up in Home Assistant's UI. Aliases rename the bins everywhere in
Home Assistant. To change only how the widget shows them, use Bin Day Core
instead.

### Updating to Waste Collection Schedule 3

Waste Collection Schedule 3.0 gives most bins a standard name in Home
Assistant's language, in place of the council's own. Liverpool's "Refuse"
becomes "General Waste", and Stockport's "Blue bin" becomes "Paper &
Cardboard". Your calendar stays chosen and its dates still load, but
anything you set in Bin Day Core for an old name no longer applies, so **a bin
you had hidden can come back** and a bin you had coloured goes back to
Automatic. Bins you gave an `alias` keep it.

After updating, do one of these:

- Open Bin Day Core, set up the new names listed there, and save. The old names
  are listed below them, to copy from and then remove.
- Or give each bin its old name as its `alias` in Waste Collection Schedule, and
  leave Bin Day Core as it is.

Two bins that now share a name, such as two sizes of refuse bin, show as one
when they're collected on the same day. Give them different aliases to tell
them apart.

## Example: Liverpool

Waste Collection Schedule 3 calls Liverpool's bins **General Waste**,
**Recycling** and **Garden Waste**. On its own, Bin Day reads these as a black
refuse bin, a blue recycling bin and a green garden bin. Liverpool's refuse
bins are purple, so in Bin Day Core, set the bin colour of **General Waste** to
Purple. If you don't have a garden waste bin, hide **Garden Waste** with the
eye button.

Before version 3, the same bins are called **Refuse**, **Recycling** and
**Green**, as in the pictures above. Set **Refuse** to Purple, and give
**Green** the Garden icon, since "Green" is only a colour.

## Messages

| The cell says | What to do |
| --- | --- |
| Nothing this week | Nothing is collected in the next 7 days. |
| Add your bins in Bin Day Core | Add your bins, or choose a calendar, in Bin Day Core. |
| Choose your bin calendar in Bin Day Core | Bin Day Core is set to a Home Assistant calendar but none is chosen. |
| Needs Home Assistant Core | Connect Home Assistant (see [Set up](#from-a-home-assistant-calendar)). |
| Calendar ... wasn't found in Home Assistant | The calendar was renamed or removed. Choose it again in Bin Day Core. |
| Couldn't load ... from Home Assistant | Home Assistant can't be reached, and Bin Day has no bins from it in the last day. Check Home Assistant is running, and the URL and token in Home Assistant Core. |
| Fix your bins in Bin Day Core | A saved bin has a problem, named in the message. |
| Install the Bin Day Core plugin | Bin Day Core is missing. Install Bin Day again from the catalog; Bin Day Core comes with it. |

## Privacy

Bin Day only talks to your own Home Assistant, through Tesserae's Home
Assistant Core widget, and only when you use a calendar. It makes no other
network requests.

Tesserae checks each widget's network requests against what its
`plugin.json` declares. Bin Day Core declares only that it uses Home Assistant
Core, so Tesserae lets it reach the address of your Home Assistant and no
other.

## Languages

Bin Day is in English and Dutch, following the language set in Tesserae. It
picks icons and colours from bin names in either, whichever is set. Names in
other languages show as they are, on a grey bin with no icon until you set them
in Bin Day Core. To add your language, translate three short files and raise a
pull request: see
[Adding a language](docs/development.md#adding-a-language).

## Development

To run the tests, try changes in a local Tesserae, or render the
screenshots, see [Developing Bin Day](docs/development.md).

## Licence

MIT, see [LICENSE](LICENSE).
