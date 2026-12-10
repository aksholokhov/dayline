#!/usr/bin/env python3
"""Make the README's images (needs Pillow; the widget doesn't).

  docs/make_images.py           everything with made-up weather
  docs/make_images.py cities    the current window for six big cities, from Open-Meteo

Made-up days are windows like the real thing: 24 hours from 3 hours ago, "now" in the fourth hour.
"""
import datetime as dt
import html
import os
import re
import sys
import time
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from dayline import art, hover, weather  # noqa: E402
from dayline.weather import Day   # noqa: E402

FONT = os.environ.get("DAYLINE_FONT", "/usr/share/fonts/TTF/MesloLGSNerdFont-Regular.ttf")
PAGE, PANEL, TEXT, DIM = "#1d2021", "#282828", "#d4be98", "#928374"


def font(size):
    return ImageFont.truetype(FONT, size)


def image(rows):
    im = Image.new("RGB", (len(rows[0]), len(rows)))
    im.putdata([px for row in rows for px in row])
    return im


def strip(day, now=None, zoom=1):
    im = image(art.render(day, now))
    return im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)


def temps(lo, hi, at=15):
    return [lo + (hi - lo) * max(0, 1 - abs(h - at) / 11) + (h % 2) * .1 for h in range(24)]


def made_up(*parts, t=(48, 66, 15), start=None, sun=(), **kw):
    """start: the clock hour the window starts at (None: a midnight-to-midnight day). sun: (sunrise,
    sunset) clock times, repeated each day."""
    kinds = [k for k, n in parts for _ in range(n)]
    assert len(kinds) == 24, len(kinds)
    if start is not None:
        kw.update(clock0=start, origin=500000 + start,
                  light=[(a + 24 * d - start, b + 24 * d - start) for a, b in sun for d in (-1, 0, 1)])
    return Day(date="2026-11-28", kinds=kinds, temps=temps(*t), **kw)


# Windows: clock hour they start at, and "now" (3.x hours in)
CLEAR = made_up(("clear", 24), t=(44, 63, 8), start=6, sun=[(6.6, 17.6)])
STORMY = made_up(("cloudy", 1), ("rain", 2), ("storm", 2), ("rain", 2), ("partly", 3), ("clear", 8), ("partly", 4),
                 ("cloudy", 2), t=(58, 74, 0), start=10, sun=[(6.1, 19.4)])
FOGGY = made_up(("clear", 1), ("fog", 7), ("partly", 8), ("clear", 8), t=(46, 61, 10), start=5, sun=[(6.9, 17.8)])
SNOWY = made_up(("cloudy", 2), ("freezing", 4), ("snow", 6), ("blizzard", 6), ("cloudy", 6), t=(19, 33, 22),
                start=14, sun=[(7.4, 16.6)])
SUMMER = made_up(("partly", 2), ("storm", 1), ("partly", 2), ("clear", 19), t=(71, 102, 0), start=16,
                 sun=[(5.6, 20.6)])
POLAR = made_up(("clear", 8), ("snow", 4), ("clear", 12), t=(-12, 4, 16), polar=weather.ALWAYS_NIGHT)


def save(im, name, **kw):
    path = os.path.join(HERE, name)
    im.save(path, **kw)
    print(f"{name}: {im.size}, {os.path.getsize(path) // 1024} KB")


def hero():
    days = [(CLEAR, 3.2), (STORMY, 3.4), (FOGGY, 3.1), (SNOWY, 3.8), (SUMMER, 3.3)]
    gap, pad = 26, 48
    im = Image.new("RGB", (1248 + 2 * pad, 2 * pad + len(days) * 120 + (len(days) - 1) * gap), PAGE)
    for i, (day, now) in enumerate(days):
        im.paste(strip(day, now, 2), (pad, pad + i * (120 + gap)))
    save(im, "hero.png", optimize=True)


# Two made-up days for the animation, from 3 hours before the first midnight
SCENE = [k for k, n in (("clear", 7), ("partly", 4), ("cloudy", 2), ("rain", 3), ("storm", 2), ("rain", 2),
                        ("partly", 3), ("clear", 8), ("partly", 4), ("cloudy", 4), ("drizzle", 2), ("cloudy", 4),
                        ("clear", 6)) for _ in range(n)]
SCENE_T = [60 + 12 * max(0, 1 - abs((h - 3) % 24 - 14) / 10) + (h % 2) * .1 for h in range(len(SCENE))]


def scene_at(t):
    """The window when it's t hours past the first midnight."""
    start = int(t) - 3
    i = start + 3
    light = [(a + 24 * d - start, b + 24 * d - start) for a, b in [(6.1, 19.4)] for d in (-1, 0, 1, 2)]
    return Day(date="2026-11-28", kinds=SCENE[i:i + 24], temps=SCENE_T[i:i + 24], clock0=start % 24,
               origin=500000 + start, light=light), 3 + t % 1


def animation():
    frames = [strip(*scene_at(m / 60), 2) for m in range(0, 24 * 60, 15)]
    palette = frames[0].quantize(128)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(os.path.join(HERE, "day.gif"), save_all=True, append_images=frames[1:], duration=90, loop=0,
                   optimize=True)
    print(f"day.gif: {len(frames)} frames, {os.path.getsize(os.path.join(HERE, 'day.gif')) // 1024} KB")


def anatomy():
    z, pad, top = 2, 60, 120
    im = Image.new("RGB", (1248 + 2 * pad, 120 + top + 110), PAGE)
    d = ImageDraw.Draw(im)
    c = art.Canvas(STORMY)
    im.paste(strip(STORMY, 3.4, z), (pad, top))
    x = lambda hour: pad + hour * 52
    lab = {x.high: x for x in c.labels}
    mid = lambda l: pad + (l.x + l.width / 2) * 8

    def note(px, text, above, reach=0, dx=0):
        y0, y1 = (top - 14, top - 48) if above else (top + 134, top + 168)
        d.line([(px, y0 + (reach if above else -reach)), (px, y1)], fill=TEXT, width=2)
        d.text((px + dx, y1 + (-8 if above else 8)), text, font=font(22), fill=TEXT, anchor="ms" if above else "ma")

    (_, sunset), (sunrise, _) = STORMY.lit()[1], STORMY.lit()[2]
    note(x(0.3), "3 hours ago", False)
    note(mid(lab[False]), "low", True, 40)
    note(mid(lab[True]), "high", True, 40)
    note(x(4), "storm", True)
    note(x(3.4), "now", False)
    note(x(8), "6 PM", True)
    note(x(sunset), "sunset", False)
    note(x(14), "midnight", False)
    note(x(sunrise), "sunrise", False)
    save(im, "anatomy.png", optimize=True)


def types():
    names = [("clear", "Clear"), ("partly", "Partly cloudy"), ("cloudy", "Cloudy"), ("fog", "Fog"),
             ("drizzle", "Drizzle, light rain"), ("rain", "Rain"), ("downpour", "Heavy rain"),
             ("storm", "Thunderstorm"), ("freezing", "Freezing rain"), ("snow", "Snow"), ("blizzard", "Heavy snow")]
    cw, ch, gap, pad = 572, 120, 64, 44
    rows = (len(names) + 2) // 2
    im = Image.new("RGB", (2 * cw + 3 * pad, pad + rows * (ch + gap)), PAGE)
    d = ImageDraw.Draw(im)
    # Each kind sits whole, from 4 AM to noon, in a clear day; the picture shows 2:30 AM to 1:30 PM
    cells = [(label, made_up(("clear", 4), (kind, 8), ("clear", 12)), 2.5) for kind, label in names]
    times, art.times = art.times, lambda *a, **k: None     # a catalogue of weather: no times over it
    for i, (label, day, start) in enumerate(cells + [("Polar night", POLAR, 12.5)]):
        day.temps = [None] * 24
        part = strip(day, None, 2).crop((int(start * 52), 0, int(start * 52) + cw, 120))
        px, py = pad + (i % 2) * (cw + pad), pad + (i // 2) * (ch + gap)
        im.paste(part, (px, py))
        d.text((px, py + ch + 8), label, font=font(21), fill=TEXT)
    art.times = times
    save(im, "weather.png", optimize=True)


def hovering():
    """The frame on the hour you point at, with its details (the numbers are made up). Like the CSS in
    examples/style.css: the frame behind, that hour's picture shrunk by 1 px on each side."""
    hour, pad, z = 4, 48, 2
    x = dict(weather_code=95, temperature_2m=STORMY.temps[hour], relative_humidity_2m=88, wind_speed_10m=14,
             wind_direction_10m=225, wind_gusts_10m=31, precipitation_probability=90)
    clock = (STORMY.clock0 + hour) % 24
    lines = [html.unescape(re.sub("<.*?>", "", line)) for line in hover.text("Home", clock, x).split(hover.BREAK)]
    im = Image.new("RGB", (1248 + 2 * pad, 2 * pad + 120 + 24 + 34 * len(lines) + 28), PAGE)
    d = ImageDraw.Draw(im)
    picture = strip(STORMY, 3.4, z)
    im.paste(picture, (pad, pad))
    box = Image.open(os.path.join(os.path.dirname(HERE), "examples", "hours", "frame.png")).convert("RGB")
    im.paste(box.resize((box.width * z, box.height * z), Image.NEAREST), (pad + hour * 52, pad))
    hovered = picture.crop((hour * 52, 0, hour * 52 + 52, 120)).resize((44, 112), Image.NEAREST)
    im.paste(hovered, (pad + hour * 52 + 4, pad + 4))
    w = int(max(d.textlength(line, font=font(24)) for line in lines)) + 40
    left, top = pad + hour * 52 + 26 - w // 2, pad + 120 + 24
    d.rectangle((left, top, left + w, top + 34 * len(lines) + 24), fill=PANEL, outline="#d8a657", width=2)
    for i, line in enumerate(lines):
        d.text((left + 20, top + 12 + 34 * i), line, font=font(24), fill=TEXT)
    save(im, "hover.png", optimize=True)


THEMES = {
    "dark": dict(bg="#282828", fg="#d4be98", on="#fbf1c7", a="#4f6b52", b="#5a524c", c="#3f626b", d="#5f4459",
                 e="#9c4a30"),
    "light": dict(bg="#fbf1c7", fg="#654735", on="#3c3836", a="#b5cba8", b="#d5c4a1", c="#a9c3c4", d="#d3b5c8",
                  e="#eaa98a")}


def bars():
    """An example bar around the real picture (the text is made up)."""
    f, cell, arrow = font(37), 22.48, 27.3
    for mode, t in THEMES.items():
        im = Image.new("RGB", (2880, 60), t["bg"])
        d = ImageDraw.Draw(im)

        def block(x, w, colour, text):
            d.rectangle((x, 0, x + w, 60), fill=colour)
            d.text((x + w / 2, 30), text, font=f, fill=t["on"], anchor="mm")

        w = 3 * (cell + 32) + 16
        block(0, w, t["a"], "")
        for i in range(3):
            bx = 8 + i * (cell + 32)
            d.text((bx + (cell + 32) / 2, 30), str(i + 1), font=f, fill=t["on"], anchor="mm")
            if i == 0:
                d.rectangle((bx, 54, bx + cell + 32, 60), fill=t["on"])
        title = "~/Repos/dayline"
        tw = len(title) * cell + 40
        block(w + arrow, tw, t["b"], title)
        d.rectangle((w, 0, w + arrow, 60), fill=t["b"])
        d.polygon([(w, 0), (w + arrow, 30), (w, 60)], fill=t["a"])
        e = w + arrow + tw
        d.polygon([(e, 0), (e + arrow, 30), (e, 60)], fill=t["b"])
        x = 2880
        blocks = [("a", 136, "󰂀 82%"), ("e", 136, "󰖀 45%"), ("d", 68, "󰂱 1"), ("c", 24, "󰖩"), ("b", 46, "US")]
        under = [k for k, _, _ in blocks[1:]] + ["bg"]
        for (key, inner, text), left in zip(blocks, under):
            x -= inner + 40
            block(x, inner + 40, t[key], text)
            x -= arrow
            d.rectangle((x, 0, x + arrow, 60), fill=t[left])
            d.polygon([(x + arrow, 0), (x, 30), (x + arrow, 60)], fill=t[key])
        im.paste(strip(STORMY, 3.4), (1440 - 312, 0))
        d.text((1440 - 312 - 60, 30), "Sat 28 Nov", font=f, fill=t["fg"], anchor="rm")
        d.text((1440 + 312 + 60, 30), "13:24", font=f, fill=t["fg"], anchor="lm")
        save(im, f"bar-{mode}.png", optimize=True)


def cities():
    places = (("New York", 40.71, -74.01), ("London", 51.51, -0.13), ("Singapore", 1.35, 103.82),
              ("Reykjavík", 64.15, -21.94), ("Tromsø", 69.65, 18.96), ("Sydney", -33.87, 151.21))
    side, pad, gap = 250, 44, 24
    im = Image.new("RGB", (1248 + side + 2 * pad, 2 * pad + len(places) * 120 + (len(places) - 1) * gap), PAGE)
    d = ImageDraw.Draw(im)
    now = time.time()
    for i, (name, lat, lon) in enumerate(places):
        data, y = weather.fetch_raw(lat, lon), pad + i * (120 + gap)
        here = dt.datetime.fromtimestamp(now, ZoneInfo(data["timezone"]))
        start = here.replace(minute=0, second=0, microsecond=0).timestamp() - 3 * 3600
        day = weather.window(data, start)
        d.text((pad, y + 46), name, font=font(30), fill=TEXT, anchor="lm")
        d.text((pad, y + 82), here.strftime("%a %-I:%M %p"), font=font(20), fill=DIM, anchor="lm")
        im.paste(strip(day, 3 + here.minute / 60, 2), (pad + side, y))
    save(im, "cities.png", optimize=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["cities"]:
        cities()
    else:
        for make in (hero, animation, anatomy, types, hovering, bars):
            make()
