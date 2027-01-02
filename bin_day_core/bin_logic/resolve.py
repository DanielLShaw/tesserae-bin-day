"""Stream resolution: an event title -> {id, label, icon, body, lid colours}.

UK councils use no standard bin colours, so a title is read for colour words
and material keywords, after any user mapping. Colours are palette names
("light_blue") or user hex values; converting names to hex happens later.

Many councils give every bin the same body (usually black or dark grey) and
tell them apart by lid, naming them by it: "blue-lidded bin", "pink lid". A
colour word followed by "lid" colours only the lid.

The words come from ``bin_words/<tag>.json`` beside plugin.json, one file per
language. Every language is read at once, whatever Tesserae is set to: a
calendar's bin names come from the council, not from Tesserae.
"""

import json
import re
from pathlib import Path

WORDS_DIR = Path(__file__).resolve().parent.parent / "bin_words"

# Material stream -> (Phosphor icon, default colour name).
MATERIAL_STYLES = {
    "refuse": ("trash", "black"),
    "recycling": ("recycle", "blue"),
    "garden": ("leaf", "green"),
    "food": ("fork-knife", "light_grey"),
    "glass": ("wine", "light_blue"),
    "paper": ("newspaper", "white"),
}

FALLBACK_COLOUR = "grey"
LID_CODED_BODY = "dark_grey"  # the body of a bin named by its lid colour


def _whole_word(regex):
    return re.compile(rf"\b{regex}\b", re.IGNORECASE)


def _any_of(words):
    return "(?:" + "|".join(map(re.escape, words)) + ")"


def _phrase(text):
    """A regex for ``text``. A space also matches a hyphen or nothing, so
    "tuin afval" finds "tuin-afval" and "tuinafval"."""
    return r"[\s-]?".join(map(re.escape, text.split()))


def load_words(folder=WORDS_DIR):
    """``{locale: words}`` for every language's file in ``folder``."""
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.json"))
    }


def _patterns(languages):
    """The words of every language as ``(regex, value)`` lists: materials,
    colours and lid colours ("blue lid", "red-lidded", "groen deksel")."""
    materials, colours, lids = [], [], []
    for words in languages.values():
        endings = _any_of(words["joined_endings"]) + "*" if words["joined_endings"] else ""
        lid = r"[\s-]*" + _any_of(words["lid"])
        for material, phrases in words["materials"].items():
            materials += [(_whole_word(_phrase(p) + endings), material) for p in phrases]
        for colour, phrases in words["colours"].items():
            colours += [(_whole_word(_phrase(p)), colour) for p in phrases]
            lids += [(_whole_word(_phrase(p) + lid), colour) for p in phrases]
    return materials, colours, lids


BIN_WORDS = load_words()
_MATERIALS, _COLOURS, _LIDS = _patterns(BIN_WORDS)

# Stream ids in display order: the materials, then anything unrecognised.
STREAM_ORDER = (*MATERIAL_STYLES, "other")

ICON_MATERIALS = {icon: material for material, (icon, _) in MATERIAL_STYLES.items()}

# Fields a fixed-rule stream may set on itself, over any title mapping.
OVERRIDE_FIELDS = ("icon", "body_colour", "lid_colour")

# Accepted spellings of a palette colour in a user mapping: the colour words
# ("Light blue", "gray") and the palette names themselves ("light_blue").
_COLOUR_LOOKUP = {
    spelling: name
    for words in BIN_WORDS.values()
    for name, phrases in words["colours"].items()
    for spelling in (name, *phrases)
}
_HEX_COLOUR = re.compile(r"#(?:[0-9a-f]{3}|[0-9a-f]{6})", re.IGNORECASE)


def clean_text(value):
    """``value`` stripped, or "" for anything that is not a string."""
    return value.strip() if isinstance(value, str) else ""


def _colour(value):
    """A palette name or lower-case hex for a mapping colour, else None."""
    text = clean_text(value)
    if _HEX_COLOUR.fullmatch(text):
        return text.lower()
    return _COLOUR_LOOKUP.get(text.lower())


def _icon(value):
    text = clean_text(value).lower()
    return text.removeprefix("ph-") or None


def _spaced(text):
    """``text`` with underscores as spaces, for names like "residual_waste"."""
    return text.replace("_", " ")


def _matches(text, patterns):
    """(start, end, value) for every hit of ``(regex, value)`` patterns."""
    for regex, value in patterns:
        for m in regex.finditer(text):
            yield m.start(), m.end(), value


def _first_match(text, patterns):
    """The earliest hit in ``text``, or None."""
    return min(_matches(text, patterns), key=lambda hit: hit[0], default=None)


def _name_in(match, title):
    """Whether ``title`` has a mapping's ``match`` in it as whole words."""
    return bool(_whole_word(re.escape(_spaced(match))).search(_spaced(title)))


def _find_mapping(title, mappings):
    """The user mapping for ``title``: an exact match, else the first whole-word
    "contains" match in list order. Matching ignores case."""
    usable = [m for m in mappings if clean_text(m.get("match"))]
    for mapping in usable:
        if clean_text(mapping["match"]).lower() == title.lower():
            return mapping
    for mapping in usable:
        if _name_in(clean_text(mapping["match"]), title):
            return mapping
    return {}


def _blank(text, start, end):
    return text[:start] + " " * (end - start) + text[end:]


def _mask_materials(title):
    """Blank out material phrases so "green waste" is not read as a colour."""
    for start, end, _ in _matches(title, _MATERIALS):
        title = _blank(title, start, end)
    return title


def resolve_stream(title, mappings=(), overrides=None):
    """Resolve an event title to a stream. Icon and colour are resolved
    separately; for each, the first rule that applies wins:

    1. ``overrides`` (a fixed-rule stream's own fields), then the user's
       mapping for this title
    2. a colour word in the title (colour only; material phrases masked):
       "<colour> lid" for the lid, any other colour word for the body
    3. a material keyword in the title (its icon and default colour); a bin
       named by its lid colour gets a dark grey body instead
    4. no icon, grey
    """
    title = title.strip()
    mapping = _find_mapping(title, mappings) | {
        field: value
        for field, value in (overrides or {}).items()
        if field in OVERRIDE_FIELDS and clean_text(value)
    }

    text = _spaced(title)
    material_hit = _first_match(text, _MATERIALS)
    material = material_hit[2] if material_hit else "other"
    icon = MATERIAL_STYLES[material][0] if material in MATERIAL_STYLES else None
    mapped_icon = _icon(mapping.get("icon"))
    if mapped_icon:
        icon = mapped_icon
        material = ICON_MATERIALS.get(mapped_icon, material)

    colour_text = _mask_materials(text)
    lid_hit = _first_match(colour_text, _LIDS)
    if lid_hit:
        colour_text = _blank(colour_text, lid_hit[0], lid_hit[1])
        default_colour = LID_CODED_BODY
    else:
        default_colour = MATERIAL_STYLES.get(material, (None, FALLBACK_COLOUR))[1]
    colour_hit = _first_match(colour_text, _COLOURS)
    body = _colour(mapping.get("body_colour")) or (colour_hit[2] if colour_hit else default_colour)
    return {
        "id": material,
        "label": clean_text(mapping.get("label")) or title,
        "icon": icon,
        "body_colour": body,
        "lid_colour": _colour(mapping.get("lid_colour")) or (lid_hit[2] if lid_hit else body),
    }


def is_hidden(title, mappings):
    """True when the user mapping for ``title``, the one that would style it,
    has Hide ticked: that collection is left off the widget entirely."""
    return _find_mapping(title.strip(), mappings).get("hide") is True


def unused_names(mappings, titles):
    """The names in the user mappings that none of ``titles`` is or contains,
    so their settings style nothing: a calendar's bins may have been renamed.
    A mapping with nothing set is left out, as it has nothing to lose."""
    settings = ("label", *OVERRIDE_FIELDS, "hide")
    names = [clean_text(m.get("match")) for m in mappings if any(m.get(s) for s in settings)]
    return [
        name
        for name in names
        if name and not any(name.lower() == t.lower() or _name_in(name, t) for t in titles)
    ]
