#!/usr/bin/env python3
"""Make the README's images (needs Pillow; the widget doesn't).

  docs/make_images.py           everything with made-up weather
  docs/make_images.py cities    today's forecasts for six big cities, from Open-Meteo
"""
import html
import os
import re
import sys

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


def made_up(*parts, t=(48, 66, 15), **kw):
    kinds = [k for k, n in parts for _ in range(n)]
    assert len(kinds) == 24, len(kinds)
    return Day(date="2026-11-28", kinds=kinds, temps=temps(*t), **kw)


CLEAR = made_up(("clear", 24), t=(44, 63, 14), sunrise=6.6, sunset=17.6)
STORMY = made_up(("clear", 4), ("partly", 4), ("cloudy", 2), ("rain", 3), ("storm", 2), ("rain", 2), ("partly", 3),
                 ("clear", 4), t=(58, 74, 10), sunrise=6.1, sunset=19.4)
FOGGY = made_up(("clear", 3), ("fog", 7), ("partly", 8), ("clear", 6), t=(46, 61, 15), sunrise=6.9, sunset=17.8)
SNOWY = made_up(("cloudy", 4), ("freezing", 5), ("snow", 6), ("blizzard", 5), ("cloudy", 4), t=(19, 33, 8),
                sunrise=7.4, sunset=16.6)
SUMMER = made_up(("clear", 10), ("partly", 5), ("storm", 1), ("partly", 3), ("clear", 5), t=(71, 102, 15),
                 sunrise=5.6, sunset=20.6)
POLAR = made_up(("clear", 8), ("snow", 4), ("clear", 12), t=(-12, 4, 16), polar=weather.ALWAYS_NIGHT)


def save(im, name, **kw):
    path = os.path.join(HERE, name)
    im.save(path, **kw)
    print(f"{name}: {im.size}, {os.path.getsize(path) // 1024} KB")


def hero():
    days = [(CLEAR, 9.2), (STORMY, 13.4), (FOGGY, 8.1), (SNOWY, 17.8), (SUMMER, 19.3)]
    gap, pad = 26, 48
    im = Image.new("RGB", (1248 + 2 * pad, 2 * pad + len(days) * 120 + (len(days) - 1) * gap), PAGE)
    for i, (day, now) in enumerate(days):
        im.paste(strip(day, now, 2), (pad, pad + i * (120 + gap)))
    save(im, "hero.png", optimize=True)


def animation():
    frames = [strip(STORMY, m / 60, 2) for m in range(0, 24 * 60, 15)]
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
    im.paste(strip(STORMY, 18.2, z), (pad, top))
    x = lambda hour: pad + hour * 52
    lab = {x.high: x for x in c.labels}
    mid = lambda l: pad + (l.x + l.width / 2) * 8

    def note(px, text, above, reach=0, dx=0):
        y0, y1 = (top - 14, top - 48) if above else (top + 134, top + 168)
        d.line([(px, y0 + (reach if above else -reach)), (px, y1)], fill=TEXT, width=2)
        d.text((px + dx, y1 + (-8 if above else 8)), text, font=font(22), fill=TEXT, anchor="ms" if above else "ma")

    note(x(STORMY.sunrise), "sunrise", False)
    note(mid(lab[False]), "low", True, 40)
    note(mid(lab[True]), "high", True, 40)
    note(x(14), "storm", True)
    note(x(18.2), "now", True)
    note(x(12), "noon", False)
    note(x(STORMY.sunset), "sunset", False)
    note(x(3), "3 AM", False)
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
    for i, (label, day, start) in enumerate(cells + [("Polar night", POLAR, 12.5)]):
        day.temps = [None] * 24
        part = strip(day, None, 2).crop((int(start * 52), 0, int(start * 52) + cw, 120))
        px, py = pad + (i % 2) * (cw + pad), pad + (i // 2) * (ch + gap)
        im.paste(part, (px, py))
        d.text((px, py + ch + 8), label, font=font(21), fill=TEXT)
    save(im, "weather.png", optimize=True)


def hovering():
    """The box on the hour you point at, with its details (the numbers are made up)."""
    hour, pad, z = 14, 48, 2
    x = dict(weather_code=95, temperature_2m=STORMY.temps[hour], relative_humidity_2m=88, wind_speed_10m=14,
             wind_direction_10m=225, wind_gusts_10m=31, precipitation_probability=90)
    lines = [html.unescape(re.sub("<.*?>", "", line)) for line in hover.text("Home", hour, x).split(hover.BREAK)]
    im = Image.new("RGB", (1248 + 2 * pad, 2 * pad + 120 + 24 + 34 * len(lines) + 28), PAGE)
    d = ImageDraw.Draw(im)
    im.paste(strip(STORMY, 13.4, z), (pad, pad))
    box = Image.open(os.path.join(os.path.dirname(HERE), "examples", "hours", f"{hour:02d}.png"))
    im.paste(box.resize((box.width * z, box.height * z), Image.NEAREST), (pad + hour * 52, pad))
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
        im.paste(strip(STORMY, 13.4), (1440 - 312, 0))
        d.text((1440 - 312 - 60, 30), "Sat 28 Nov", font=f, fill=t["fg"], anchor="rm")
        d.text((1440 + 312 + 60, 30), "13:24", font=f, fill=t["fg"], anchor="lm")
        save(im, f"bar-{mode}.png", optimize=True)


def cities():
    places = (("New York", 40.71, -74.01), ("London", 51.51, -0.13), ("Singapore", 1.35, 103.82),
              ("Reykjavík", 64.15, -21.94), ("Tromsø", 69.65, 18.96), ("Sydney", -33.87, 151.21))
    side, pad, gap = 250, 44, 24
    im = Image.new("RGB", (1248 + side + 2 * pad, 2 * pad + len(places) * 120 + (len(places) - 1) * gap), PAGE)
    d = ImageDraw.Draw(im)
    for i, (name, lat, lon) in enumerate(places):
        day, y = weather.fetch(lat, lon), pad + i * (120 + gap)
        d.text((pad, y + 46), name, font=font(30), fill=TEXT, anchor="lm")
        d.text((pad, y + 82), day.date, font=font(20), fill=DIM, anchor="lm")
        im.paste(strip(day, None, 2), (pad + side, y))
    save(im, "cities.png", optimize=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["cities"]:
        cities()
    else:
        for make in (hero, animation, anatomy, types, hovering, bars):
            make()
