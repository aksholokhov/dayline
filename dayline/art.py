"""Draw a Day. Original pixel art on a 156x15 canvas, enlarged to 624x60 without smoothing.

- The sky is one picture for the whole day: its colour depends only on time, sun and cloud cover,
  so chunks join by (dithered) colour alone.
- Neighbouring cloudy or wet chunks share one cloud layer, whose colour fades between them.
- Clouds, drops, flakes, bolts and so on are whole shapes. Each goes inside its chunk and clear of
  the numbers, or isn't drawn. Canvas.placed records them for the tests.
- Random choices use seeds made from the chunk's start hour, so the same forecast always gives the
  same picture, and a change in one chunk leaves most of the others alone. In a rolling window the
  hour is counted from 1970, so the art slides left with the hours instead of being redrawn.
- Times are hours since the picture's first hour. A window can hold two sunsets and a sunrise:
  everything about the sun goes through Day.lit().
"""
import datetime as dt
import math
import random

from . import layout
from .layout import H, PER_HOUR, W, overlaps

SCALE = 4
OUT_W, OUT_H = W * SCALE, H * SCALE


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


# gruvbox-material plus the bar's muted powerline colours
CREAM, SAND, TAUPE, GREY, DARK = map(rgb, ("#fbf1c7", "#d4be98", "#a89984", "#7c6f64", "#1d2021"))
NIGHT, PLUM, CORAL, GOLD, DAY = map(rgb, ("#1c2830", "#5f4459", "#b85c3c", "#d8a657", "#4f7f86"))
STONE, SLATE, INK = map(rgb, ("#5a524c", "#4a4a4c", "#39383c"))
RAIN, DRIZZLE, ICE, FLAKE, BOLT, MIST = map(
    rgb, ("#9cc5bd", "#86aaa6", "#c9f0f5", "#fffbe8", "#fabd2f", "#c4b9a3"))
LOW = RAIN                       # the low's number; the high's is GOLD

# All or nothing, so a steady sky is smooth: a dot pattern there would look like drizzle. The dots
# appear only where the sky changes.
COVER = {"clear": 0.0, "partly": 0.0, "fog": 1.0, "cloudy": 1.0, "drizzle": 1.0, "snow": 1.0,
         "freezing": 1.0, "rain": 1.0, "downpour": 1.0, "blizzard": 1.0, "storm": 1.0}
# Cloud layer by day: (lit, shade)
DECKS = {"cloudy": (rgb("#b3a58e"), rgb("#8a7e70")), "drizzle": (rgb("#a3978a"), rgb("#7c7268")),
         "rain": (rgb("#8f8577"), rgb("#665c54")), "freezing": (rgb("#8d9291"), rgb("#646b6d")),
         "snow": (rgb("#c2b8a5"), rgb("#958b7d")), "blizzard": (rgb("#a8a196"), rgb("#7b756d")),
         "downpour": (rgb("#6f6761"), rgb("#4b4541")), "storm": (rgb("#5d5563"), rgb("#3b3542"))}

BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
DIGITS = {
    "0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"), "3": ("###", "..#", "###", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"), "9": ("###", "#.#", "###", "..#", "###"),
    "-": ("...", "...", "###", "...", "..."),
}
# The 6-hourly times along the top ("6a", "12p"): letters for them, beside DIGITS
SMALL = {"a": ("...", ".##", "#.#", "#.#", ".##"), "p": ("##.", "#.#", "##.", "#..", "#..")}
TIME_DOT = 3                     # real pixels per dot: 3/4 of the temperatures', told apart by colour too
# The weekday after each 12 AM ("Fri"), in the same dots: the letters the seven names need
WEEK = {"M": ("#.#", "###", "###", "#.#", "#.#"), "T": ("###", ".#.", ".#.", ".#.", ".#."),
        "W": ("#.#", "#.#", "###", "###", "#.#"), "F": ("###", "#..", "##.", "#..", "#.."),
        "S": (".##", "#..", ".#.", "..#", "##."), "o": ("...", ".#.", "#.#", "#.#", ".#."),
        "n": ("...", "##.", "#.#", "#.#", "#.#"), "u": ("...", "#.#", "#.#", "#.#", ".##"),
        "e": ("...", ".#.", "###", "#..", ".##"), "d": ("..#", ".##", "#.#", "#.#", ".##"),
        "h": ("#..", "##.", "#.#", "#.#", "#.#"), "r": ("...", "#.#", "##.", "#..", "#.."),
        "i": (".#.", "...", ".#.", ".#.", ".#."), "a": SMALL["a"], "t": (".#.", "###", ".#.", ".#.", "..#")}
MOON = (".###..", "##....", "##....", "##....", "###..#", ".####.")
SUN = ("....g....", ".g.....g.", "...ggg...", "..gcccg..", "g.gcccg.g", "..gcccg..", "...ggg...",
       ".g.....g.", "....g....")
SMALL_SUN = (".ggg.", "gcccg", "gcccg", "gcccg", ".ggg.")
# '#' lit, 'o' shade. One for each width; the chunk picks from the ones that fit.
CLOUDS = (
    (".##..", "####.", "ooooo"),
    ("..##...", ".#####.", "#######", ".ooooo."),
    ("...##.....", "..####.#..", ".########.", "##########", ".oooooooo."),
    ("....###.......", "..######.##...", ".###########..", "##############", ".oooooooooooo."),
    (".....###...........", "...######..###.....", "..############.##..", "##################.",
     ".oooooooooooooooo.."),
)
BOLTS = (("..##", ".##.", "####", "..#.", ".#..", "#..."),
         ("..##", ".##.", "####", ".##.", ".#..", "#..."))
# Falling shapes: (art, colours). '#' is the main colour, 'i' is ice.
DROP2 = ("#", "#")
DROP3 = (".#", ".#", "#.")
DROP4 = (".#", ".#", "#.", "#.")
FALL = {
    # kind: list of (art, colour), then columns and rows per shape (smaller means denser)
    "drizzle": ([(DROP2, DRIZZLE)], 3.0, 5),
    "rain": ([(DROP3, RAIN)], 3.2, 4),
    "downpour": ([(DROP4, RAIN)], 2.2, 5),
    "storm": ([(DROP4, RAIN)], 3.2, 5),
    "freezing": ([(DROP3, RAIN), (("#",), ICE)], 2.6, 4),
    "snow": ([(("#",), FLAKE)], 3.0, 3),
    "blizzard": ([(("#",), FLAKE), (("#", "#"), FLAKE)], 2.4, 2),
}
DECK_ROWS = 5                    # the cloud layer stays above the numbers


def bayer(x, y):
    return (BAYER[y % 4][x % 4] + 0.5) / 16


class Canvas:
    def __init__(self, day, with_numbers=True):
        self.day = day
        self.px = [[NIGHT] * W for _ in range(H)]
        self.chunks = layout.chunks(day.kinds)
        self.labels = layout.labels(day.temps, self.chunks) if with_numbers else []
        self.taken = [lab.box for lab in self.labels]     # nothing else may cover these
        self.placed = []                                  # (name, box, (first column, end column))

    def rnd(self, name, hour=None):
        if self.day.origin is not None:                   # a window: real hours, not the date
            return random.Random(f"{name}|{self.day.origin + (hour or 0)}")
        return random.Random("|".join(map(str, (self.day.date, name) + (() if hour is None else (hour,)))))

    def put(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = c

    def fits(self, box, x0, x1, others=()):
        return (x0 <= box[0] and box[2] <= x1 and 0 <= box[1] and box[3] <= H
                and not any(overlaps(box, b) for b in self.taken)
                and not any(overlaps(box, b) for b in others))

    def stamp(self, name, art, x, y, colours, span, others=()):
        """Draw a whole shape inside span (columns), or nothing. Returns its box, or None."""
        box = (x, y, x + len(art[0]), y + len(art))
        if not self.fits(box, *span, others):
            return None
        for dy, row in enumerate(art):
            for dx, ch in enumerate(row):
                if ch in colours:
                    self.put(x + dx, y + dy, colours[ch])
        self.placed.append((name, box, span))
        return box


# --- sky ---------------------------------------------------------------------------------------

def darkness(day, t):
    """0 in full daylight, 1 at night."""
    return min((min(1.0, max(0.0, (sr + .2 - t) / 1.4, (t - ss + .2) / 1.4)) for sr, ss in day.lit()),
               default=1.0)


def cover_at(kinds_by_chunk, t, blend=0.9):
    """Cloud cover at time t, eased across the edges between chunks."""
    for a, b in zip(kinds_by_chunk, kinds_by_chunk[1:]):
        reach = min(blend, (a.end - a.start) / 2, (b.end - b.start) / 2)
        if abs(t - a.end) < reach:
            f = ((t - a.end) / reach + 1) / 2
            return COVER[a.kind] + (COVER[b.kind] - COVER[a.kind]) * f
    for c in kinds_by_chunk:
        if c.start <= t < c.end:
            return COVER[c.kind]
    return COVER[kinds_by_chunk[-1].kind]


def sky_keys(day, lean):
    keys = [(-1e4, NIGHT)]
    for sr, ss in day.lit():
        k = min(1.0, (ss - sr) / 3.4)      # squeeze the colours into very short days
        keys += ([(-1e3, DAY)] if sr < -900 else
                 [(sr - 1.5 - lean, NIGHT), (sr - .7 - lean, PLUM), (sr - lean * .6, CORAL),
                  (sr + .6 * k, GOLD), (sr + 1.5 * k, DAY)])
        keys += ([(1e3, DAY)] if ss > 900 else
                 [(ss - 1.5 * k, DAY), (ss - .6 * k, GOLD), (ss + lean * .6, CORAL), (ss + .7 + lean, PLUM),
                  (ss + 1.5 + lean, NIGHT)])
    return keys + [(1e4, NIGHT)]


def paint_sky(c):
    for y in range(H):
        keys = sky_keys(c.day, (y / (H - 1) - .5) * .9)     # the horizon warms first
        for x in range(W):
            t, d = (x + .5) / PER_HOUR, bayer(x, y)
            colour = keys[-1][1]
            for (t0, c0), (t1, c1) in zip(keys, keys[1:]):
                if t0 <= t < t1:
                    colour = c1 if (t - t0) / (t1 - t0) > d else c0
                    break
            if cover_at(c.chunks, t) > d:
                dark = darkness(c.day, t)
                colour = mix(colour, GREY if dark < .5 else STONE, .72 if dark < .5 else .5)
            c.put(x, y, colour)


def stars(c):
    if c.day.origin is None:
        r = c.rnd("stars")
        spots = [(r.randrange(W), r.randrange(H - 2), r.choice((CREAM, SAND, GREY, GREY))) for _ in range(70)]
    else:                                    # a window: 3 per hour, so they slide with it
        spots = []
        for hour in range(24):
            r, a = c.rnd("stars", hour), hour * PER_HOUR
            spots += [(int(a + r.random() * PER_HOUR), r.randrange(H - 2), r.choice((CREAM, SAND, GREY, GREY)))
                      for _ in range(3)]
    for x, y, tone in spots:
        t = (x + .5) / PER_HOUR
        if darkness(c.day, t) > .85 and cover_at(c.chunks, t) < .12:
            c.put(x, y, tone)


def horizon_sun(c):
    for t in (t for pair in c.day.lit() for t in pair):
        if 0 < t < 24 and cover_at(c.chunks, t) < .5:
            mid = round(t * PER_HOUR)
            for dx in range(-3, 4):
                for up in range(3):
                    if dx * dx + up * up * 1.6 <= 9.5 and 0 <= mid + dx < W:
                        c.put(mid + dx, H - 1 - up, CREAM if dx * dx + up * up * 2 <= 4 else GOLD)


def spans(c, kinds, lo, hi):
    """Stretches of these kinds of weather between two times, joined across chunks."""
    out = []
    for ch in c.chunks:
        a, b = max(ch.start, lo), min(ch.end, hi)
        if ch.kind in kinds and b > a:
            if out and out[-1][1] == a:
                out[-1] = (out[-1][0], b)
            else:
                out.append((a, b))
    return out


def sun_and_moon(c):
    """One sun in the longest bright stretch and one moon in the longest clear night, if they fit."""
    lit, dark, start = [], [], 0
    for sr, ss in c.day.lit():
        lit.append((max(0, sr + 1.2), min(24, ss - 1.2)))
        dark.append((start, sr - 1.4))
        start = ss + 1.4
    dark.append((start, 24))
    dark = [(max(0, a), min(24, b)) for a, b in dark if b > 0 and a < 24]
    out = []
    for name, arts, windows, kinds in (
            ("sun", (SUN, SMALL_SUN), lit, ("clear", "partly")), ("moon", (MOON,), dark, ("clear",))):
        found = [s for lo, hi in windows for s in spans(c, kinds, lo, hi)]
        box = None
        for a, b in sorted(found, key=lambda s: (s[0] - s[1], s[0])):
            x0, x1 = -int(-a * PER_HOUR // 1), int(b * PER_HOUR)
            for art in arts:
                home = (x0 + x1 - len(art[0])) // 2
                for x in sorted(range(x0, x1), key=lambda v: (abs(v - home), v)):
                    for y in ((1, 0, 2) if name == "moon" else (0, 1)):
                        box = box or c.stamp(name, art, x, y, {"#": CREAM, "c": CREAM, "g": GOLD},
                                             (x0, x1), out)
                    if box:
                        break
                if box:
                    break
            if box:
                break
        if box:
            out.append(box)
    return out


# --- weather -----------------------------------------------------------------------------------

def small_clouds(c, ch, avoid):
    r, span = c.rnd("clouds", ch.start), (ch.x0, ch.x1)
    n = max(1, (ch.x1 - ch.x0) // 14)
    slot = (ch.x1 - ch.x0) / n
    dark = darkness(c.day, (ch.start + ch.end) / 2)
    colours = {"#": mix(SAND, NIGHT, .5 * dark), "o": mix(TAUPE, NIGHT, .5 * dark)}
    boxes = list(avoid)
    for i in range(n):
        a, b = int(ch.x0 + slot * i), int(ch.x0 + slot * (i + 1))
        arts = [art for art in CLOUDS if len(art[0]) <= b - a]
        r.shuffle(arts)
        arts.sort(key=lambda art: len(art[0]) < 10)          # try the bigger ones first
        spots = [(x, y) for x in range(a, b) for y in range(4)]
        r.shuffle(spots)
        box = None
        for art in arts:
            for x, y in spots:
                box = c.stamp("cloud", art, x, y, colours, span, boxes)
                if box:
                    break
            if box:
                boxes.append(box)
                break


def cloud_layers(c):
    """One layer for each run of neighbouring cloudy or wet chunks, with rounded ends."""
    runs = []
    for ch in c.chunks:
        if ch.kind in layout.DECK:
            if runs and runs[-1][-1].end == ch.start:
                runs[-1].append(ch)
            else:
                runs.append([ch])
    for run in runs:
        x0, x1 = run[0].x0, run[-1].x1
        r = c.rnd("deck", run[0].start)
        depth, x = {}, x0
        while x < x1:                                        # whole bumps, as long as the run
            w = min(r.randint(5, 10), x1 - x)
            if 0 < x1 - x - w < 4:
                w = x1 - x
            tall = r.uniform(.75, 1)
            for i in range(w):
                f = (i + .5) / w * 2 - 1
                depth[x + i] = DECK_ROWS * (.5 + .5 * tall * (1 - f * f) ** .5)
            x += w
        for x in range(x0, x1):
            end = min(x - x0, x1 - 1 - x)
            at_edge = (x0 > 0 and x - x0 == end) or (x1 < W and x1 - 1 - x == end)
            low = max(1, round(depth[x] * (min(1, (end + 1) / 4) ** .6 if at_edge else 1)))
            t = (x + .5) / PER_HOUR
            dark = .5 * darkness(c.day, t)
            for y in range(low):
                lit, shade = deck_colour(run, t, bayer(x, y))
                c.put(x, y, mix(shade if y >= low - 1 else lit, NIGHT, dark))
        c.placed.append(("deck", (x0, 0, x1, DECK_ROWS), (x0, x1)))


def deck_colour(run, t, d):
    for a, b in zip(run, run[1:]):
        reach = min(.8, (a.end - a.start) / 2, (b.end - b.start) / 2)
        if abs(t - a.end) < reach:
            return DECKS[b.kind if ((t - a.end) / reach + 1) / 2 > d else a.kind]
    return DECKS[next((ch.kind for ch in run if ch.start <= t < ch.end), run[-1].kind)]


def falling(c, ch):
    """Rain, snow and ice on a loose grid below the clouds, plus a bolt or more for storms."""
    arts, across, down = FALL[ch.kind]
    r, span = c.rnd("fall", ch.start), (ch.x0, ch.x1)
    boxes = []
    if ch.kind == "storm":
        want = max(1, (ch.x1 - ch.x0) // 22)
        slot = (ch.x1 - ch.x0) / want
        for i in range(want):
            a = ch.x0 + slot * i
            mid = a + (slot - 4) / 2
            for x in sorted(range(int(a), int(a + slot)), key=lambda v: (abs(v - mid), v)):
                # Below the clouds, where no number is in the way
                box = c.stamp("bolt", r.choice(BOLTS), x, DECK_ROWS, {"#": BOLT}, span, boxes)
                if box:
                    boxes.append((box[0] - 1, box[1], box[2] + 1, box[3]))
                    break
    row, y, count = 0, DECK_ROWS, 0
    while y < H - 1:
        x = ch.x0 + (row % 2) * across / 2
        while x < ch.x1:
            art, colour = arts[count % len(arts)]
            sx, sy = int(x + r.random() * across * .5), y + r.randrange(2)
            if c.stamp(ch.kind, art, sx, sy, {"#": colour}, span, boxes):
                boxes.append((sx, sy, sx + len(art[0]), sy + len(art)))
            count += 1
            x += across * (1 if ch.kind in ("blizzard", "downpour") else r.uniform(.9, 1.4))
        y += down
        row += 1
    # Very short chunks, or ones mostly behind a number: make sure every shape appears at least twice
    for art, colour in arts:
        have = sum(1 for b in boxes if (b[2] - b[0], b[3] - b[1]) == (len(art[0]), len(art)))
        spots = [(x, y) for x in range(ch.x0, ch.x1) for y in range(DECK_ROWS, H - len(art) + 1)]
        r.shuffle(spots)
        for x, y in spots:
            if have >= 2:
                break
            near = [(b[0] - 1, b[1], b[2] + 1, b[3] + 1) for b in boxes]
            box = c.stamp(ch.kind, art, x, y, {"#": colour}, span, near)
            if box:
                boxes.append(box)
                have += 1


def fog(c, ch):
    """One soft bank as long as its chunk: a rolling top, rounded ends, thicker near the ground.
    Like the cloud layer, it's a backdrop: the numbers are drawn over it."""
    r, n = c.rnd("fog", ch.start), ch.x1 - ch.x0
    phase = r.uniform(0, 6.3)
    # Short stretches at night stay brighter, so they're easy to see
    dim = .45 if ch.end - ch.start > 2 else .12
    dark = dim * darkness(c.day, (ch.start + ch.end) / 2)
    light, body = mix(MIST, NIGHT, dark), mix(TAUPE, NIGHT, dark)
    for x in range(ch.x0, ch.x1):
        end = min(x - ch.x0, ch.x1 - 1 - x)
        roll = 1.1 * math.sin(x * .42 + phase) + .7 * math.sin(x * .19 + phase * 2)
        tall = (9.5 + roll) * min(1, (end + 1.5) / min(5, n / 2 + .5)) ** .5
        top = H - tall
        for y in range(max(0, int(top)), H):
            f = (y - top) / tall                     # 0 at the top of the bank, 1 at the ground
            if .25 + f * 1.15 > bayer(x, y):
                c.put(x, y, light if f > .3 and bayer(x + 2, y + 1) < f - .1 else body)
    c.placed.append(("fog", (ch.x0, 0, ch.x1, H), (ch.x0, ch.x1)))


# --- numbers, hour marks and ruler ---------------------------------------------------------------

def numbers(c):
    for lab in c.labels:
        dots = [(lab.x + 4 * i + dx, layout.NUMBER_TOP + dy) for i, ch in enumerate(lab.text)
                for dy, row in enumerate(DIGITS[ch]) for dx, on in enumerate(row) if on == "#"]
        for x, y in dots:
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1):
                    c.put(x + ox, y + oy, DARK)
        for x, y in dots:
            c.put(x, y, GOLD if lab.high else LOW)


def rect(rows, x0, y0, x1, y1, colour):
    """Fill real pixels; x1 and y1 are exclusive."""
    for y in range(max(0, y0), min(OUT_H, y1)):
        for x in range(max(0, x0), min(OUT_W, x1)):
            rows[y][x] = colour


def hour_marks(rows, labels, clock0=0):
    """Drawn in real pixels, because an hour is 26 of them but 6.5 chunky ones. Bolder at clock
    hours divisible by 3; clock0 is the clock hour of the first hour."""
    own = {lab.hour: GOLD if lab.high else LOW for lab in labels}
    for hour in range(1, 24):
        x, big = hour * OUT_W // 24, (hour + clock0) % 3 == 0
        half, tall = (2, 10) if big else (1, 5)
        rect(rows, x - half - 1, OUT_H - tall - 1, x + half + 1, OUT_H, DARK)
        rect(rows, x - half, OUT_H - tall, x + half, OUT_H, own.get(hour, CREAM if big else SAND))


def time_text(hour):
    return f"{hour % 12 or 12}{'a' if hour < 12 else 'p'}"


def times(rows, clock0=0, now=None, labels=()):
    """Times at 12 AM, 6 AM, 12 PM and 6 PM along the top, centred on their hour marks, in sand so
    they don't read as temperatures. Left out where the ruler's pointer or a temperature is."""
    ruler_x = None if now is None else round(now / 24 * OUT_W)
    numbers = [tuple(v * SCALE for v in lab.box) for lab in labels]
    for hour in range(1, 24):
        clock = (hour + clock0) % 24
        if clock % 6:
            continue
        text = time_text(clock)
        width = (4 * len(text) - 1) * TIME_DOT
        x0, y0 = hour * OUT_W // 24 - width // 2, 1
        if ruler_x is not None and x0 - 10 < ruler_x < x0 + width + 10:
            continue
        box = (x0 - TIME_DOT, 0, x0 + width + TIME_DOT, y0 + 6 * TIME_DOT)
        if any(overlaps(box, b) for b in numbers):
            continue
        dots = [(x0 + (4 * i + dx) * TIME_DOT, y0 + dy * TIME_DOT)
                for i, ch in enumerate(text) for dy, row in enumerate(DIGITS.get(ch) or SMALL[ch])
                for dx, on in enumerate(row) if on == "#"]
        for x, y in dots:
            rect(rows, x - TIME_DOT, y - TIME_DOT, x + 2 * TIME_DOT, y + 2 * TIME_DOT, DARK)
        for x, y in dots:
            rect(rows, x, y, x + TIME_DOT, y + TIME_DOT, SAND)


def weekdays(rows, day, now=None, labels=()):
    """The day's name ("Fri") just after each 12 AM, white and halfway up: it's dark then, and
    rarely the coldest or warmest hour. Left out where the ruler or a temperature is."""
    if not day.dates:
        return
    ruler_x = None if now is None else round(now / 24 * OUT_W)
    numbers = [tuple(v * SCALE for v in lab.box) for lab in labels]
    for hour in range(1, 24):
        if (hour + day.clock0) % 24:
            continue
        text = dt.date.fromisoformat(day.dates[hour]).strftime("%a")
        width, tall = (4 * len(text) - 1) * TIME_DOT, 5 * TIME_DOT
        x0, y0 = hour * OUT_W // 24 + 2 * TIME_DOT, (OUT_H - tall) // 2
        box = (x0 - TIME_DOT, y0 - TIME_DOT, x0 + width + TIME_DOT, y0 + tall + TIME_DOT)
        if box[2] > OUT_W or (ruler_x is not None and box[0] - 6 < ruler_x < box[2] + 6):
            continue
        if any(overlaps(box, b) for b in numbers):
            continue
        dots = [(x0 + (4 * i + dx) * TIME_DOT, y0 + dy * TIME_DOT)
                for i, ch in enumerate(text) for dy, row in enumerate(WEEK[ch])
                for dx, on in enumerate(row) if on == "#"]
        for x, y in dots:
            rect(rows, x - TIME_DOT, y - TIME_DOT, x + 2 * TIME_DOT, y + 2 * TIME_DOT, DARK)
        for x, y in dots:
            rect(rows, x, y, x + TIME_DOT, y + TIME_DOT, CREAM)


def ruler(rows, now, colour=CREAM):
    """The current time: a line with a pointer on top. Kept whole at both ends of the day."""
    x = max(1, min(OUT_W - 1, round(now / 24 * OUT_W)))
    rect(rows, x - 3, 0, x + 3, OUT_H, DARK)
    rect(rows, x - 1, 0, x + 1, OUT_H, colour)
    for y in range(8):
        half = 7 - y
        rect(rows, x - half, y, x + half, y + 1, colour)


def blank(now, clock0=0):
    """No forecast: plain, with the hour marks and the ruler, so it can't be mistaken for weather."""
    rows = [[INK] * OUT_W for _ in range(OUT_H)]
    hour_marks(rows, [], clock0)
    times(rows, clock0, now)
    ruler(rows, now, GREY)
    return rows


def paint(day, with_numbers=True):
    c = Canvas(day, with_numbers)
    paint_sky(c)
    stars(c)
    horizon_sun(c)
    avoid = sun_and_moon(c)
    cloud_layers(c)
    for ch in c.chunks:
        if ch.kind == "partly":
            small_clouds(c, ch, avoid)
        elif ch.kind == "fog":
            fog(c, ch)
        elif ch.kind in FALL:
            falling(c, ch)
    for x in range(W):                       # hours the forecast doesn't cover: blank, like no forecast
        if int((x + .5) / PER_HOUR) in c.day.missing:
            for y in range(H):
                c.put(x, y, INK)
    numbers(c)
    return c


def render(day, now=None, ruler_colour=CREAM):
    """624x60 rows of (r, g, b). `now` is hours since the picture's start for the ruler, or None."""
    c = paint(day)
    rows = [[px for px in row for _ in range(SCALE)] for row in c.px for _ in range(SCALE)]
    hour_marks(rows, c.labels, day.clock0)
    times(rows, day.clock0, now, c.labels)
    weekdays(rows, day, now, c.labels)
    if now is not None:
        ruler(rows, now, ruler_colour)
        for lab in c.labels:                  # the ruler passes behind the numbers
            x0, y0, x1, y1 = lab.box
            for y in range(y0, y1):
                for x in range(x0, x1):
                    if c.px[y][x] in (DARK, GOLD if lab.high else LOW):
                        rect(rows, x * SCALE, y * SCALE, (x + 1) * SCALE, (y + 1) * SCALE, c.px[y][x])
    return rows



def inside_arrow(side, x, y):
    """Is real pixel (x, y) of an hour-wide arrow inside the triangle? It points left for "prev"."""
    w = OUT_W // 24
    reach = w * abs(y + .5 - OUT_H / 2) / (OUT_H / 2)    # 0 on the tip's row, the full width at the ends
    return x >= reach if side == "prev" else x < w - reach


def arrow(day, side):
    """The hour just past one edge of the picture, cut to a triangle pointing away from it, so the
    weather runs on into it. `day` is the window one hour earlier (side "prev": its first hour is
    the arrow) or one hour later ("next": its last). Rows of (r, g, b, a); just the sky, without
    numbers, marks or times."""
    c, w = paint(day, with_numbers=False), OUT_W // 24
    x0 = 0 if side == "prev" else OUT_W - w
    return [[c.px[y // SCALE][(x0 + x) // SCALE] + (255,) if inside_arrow(side, x, y) else (0, 0, 0, 0)
             for x in range(w)] for y in range(OUT_H)]


def blank_arrow(side):
    """An arrow with no forecast behind it: plain ink, like the blank picture."""
    return [[INK + (255,) if inside_arrow(side, x, y) else (0, 0, 0, 0) for x in range(OUT_W // 24)]
            for y in range(OUT_H)]
