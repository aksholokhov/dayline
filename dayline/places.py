"""Places: look them up, and remember home and the current one.

~/.config/dayline/places.json (private to the user, never in git) holds
{"home": PLACE or null, "away": PLACE or null}; the current place is "away" if set, otherwise home.
"""
import json
import os
import re
import tempfile
import urllib.parse

from . import weather

GEOCODER = "https://geocoding-api.open-meteo.com/v1/search"


def base(var, default):
    root = os.environ.get(var) or os.path.expanduser(default)
    return os.path.join(root, "dayline")


def private_dir(path):
    os.makedirs(path, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def write(path, data):
    """Replace a file in one step, readable only by the user."""
    private_dir(os.path.dirname(path))
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")   # mode 0600
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def config_path():
    return os.path.join(base("XDG_CONFIG_HOME", "~/.config"), "places.json")


def load():
    try:
        with open(config_path()) as f:
            cfg = json.load(f)
        return {"home": cfg.get("home"), "away": cfg.get("away")}
    except FileNotFoundError:
        return {"home": None, "away": None}


def save(cfg):
    write(config_path(), json.dumps(cfg, ensure_ascii=False, indent=1) + "\n")


def current():
    cfg = load()
    return cfg["away"] or cfg["home"]


def label(place):
    """What the hover text calls it. Home is just "Home", so it doesn't reveal the town."""
    return "Home" if place == load()["home"] else place["name"]


def search(query, country):
    """Matches in one country, as places. A ZIP or postcode must match exactly; for a name, exact
    matches come before similar ones."""
    country = country.upper()
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise ValueError("the country must be a two-letter code, such as US")
    found = weather.get_json(GEOCODER + "?" + urllib.parse.urlencode(
        {"name": query, "countryCode": country, "count": 10, "language": "en", "format": "json"}))
    rows = [r for r in found.get("results", []) if r.get("country_code") == country]
    if any(ch.isdigit() for ch in query):
        def norm(code):
            return code.replace(" ", "").upper()
        rows = [r for r in rows if norm(query) in map(norm, r.get("postcodes") or [])]
    else:
        rows = [r for r in rows if r["name"].casefold() == query.casefold()] or rows
    return [{"name": ", ".join(dict.fromkeys(filter(None, (r["name"], r.get("admin1"), r["country_code"])))),
             "lat": round(r["latitude"], 2), "lon": round(r["longitude"], 2), "timezone": r["timezone"]}
            for r in rows]
