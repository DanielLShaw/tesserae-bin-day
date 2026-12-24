"""Bin Day Core's own words, in the language Tesserae is set to.

Each ``strings/<locale>.json`` beside plugin.json is a flat map of key to
text, like the ones Tesserae reads for widgets. Tesserae only does that for
widgets, so Bin Day Core reads its own; a new file is all a language needs.
"""

import json
from pathlib import Path

STRINGS_DIR = Path(__file__).resolve().parent.parent / "strings"
DEFAULT_LOCALE = "en"


def load_strings(folder=STRINGS_DIR):
    """``{locale: {key: text}}`` for every readable file in ``folder``. A file
    that isn't a JSON object is skipped, as is any text that isn't a string."""
    found = {}
    for path in sorted(folder.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(raw, dict):
            found[path.stem] = {key: text for key, text in raw.items() if isinstance(text, str)}
    return found


def translator(strings, locale):
    """``t(key, **values)`` for ``locale``: its own text ("pt-BR"), else its
    base language's ("pt"), else English. ``{name}`` in the text is replaced by
    ``values["name"]``; anything else in braces is left as it is. ``t.lang`` is
    the language found, for the page's ``lang``."""
    tags = [tag for tag in (locale, locale.split("-")[0], DEFAULT_LOCALE) if strings.get(tag)]
    tables = [strings[tag] for tag in tags]

    def t(key, **values):
        text = next((table[key] for table in tables if table.get(key)), key)
        for name, value in values.items():
            text = text.replace(f"{{{name}}}", str(value))
        return text

    t.lang = tags[0] if tags else DEFAULT_LOCALE
    return t


english = translator(load_strings(), DEFAULT_LOCALE)
