"""Decide what goes where: chunks of weather, the high and low, and where their numbers fit."""
from dataclasses import dataclass

W, H = 156, 15                   # chunky pixels: 6.5 per hour
PER_HOUR = W / 24
SKY = ("clear", "partly", "cloudy")
NOTABLE = ("fog", "drizzle", "rain", "downpour", "freezing", "snow", "blizzard", "storm")
DECK = ("cloudy", "drizzle", "rain", "downpour", "freezing", "snow", "blizzard", "storm")
NUMBER_TOP = 6                   # first row of the digits; their outline starts one row higher


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    kind: str

    @property
    def x0(self):                # first whole pixel column inside the chunk
        return -int(-self.start * PER_HOUR // 1)

    @property
    def x1(self):                # one past the last
        return int(self.end * PER_HOUR)


def chunks(kinds):
    """Merge equal hours. A lone clear/partly/cloudy hour between other sky hours is smoothed away;
    an hour of fog, rain, snow, ice or storm never is."""
    ks = list(kinds)
    for i in range(1, len(ks) - 1):
        a, b, c = ks[i - 1], ks[i], ks[i + 1]
        if b in SKY and a in SKY and c in SKY and a != b != c:
            ks[i] = a
    out = []
    for hour, kind in enumerate(ks):
        if out and out[-1].kind == kind:
            out[-1] = Chunk(out[-1].start, hour + 1, kind)
        else:
            out.append(Chunk(hour, hour + 1, kind))
    return out


def extreme_hour(temps, high=True):
    """The middle of the longest stretch at the day's (rounded) high or low; the earliest if tied."""
    vals = [None if t is None else round(t) for t in temps]
    known = [v for v in vals if v is not None]
    if not known:
        return None
    target = max(known) if high else min(known)
    best, start = (0, 0), None
    for i, v in enumerate(vals + [None]):
        if v == target and start is None:
            start = i
        elif v != target and start is not None:
            if i - start > best[0]:
                best = (i - start, start)
            start = None
    return best[1] + (best[0] - 1) // 2


@dataclass(frozen=True)
class Label:
    hour: int                    # its coloured hour mark stays here, even if the number moves
    text: str
    high: bool
    x: int                       # left edge of the digits

    @property
    def width(self):
        return 4 * len(self.text) - 1

    @property
    def box(self):               # x0, y0, x1, y1 with the outline; x1 and y1 are exclusive
        return self.x - 1, NUMBER_TOP - 1, self.x + self.width + 1, NUMBER_TOP + 6


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def free_run(chunk, boxes):
    """The widest gap (in columns) that the number boxes leave inside a chunk."""
    best = run = 0
    for x in range(chunk.x0, chunk.x1):
        run = 0 if any(b[0] <= x < b[2] for b in boxes) else run + 1
        best = max(best, run)
    return best


def place(hour, text, high, chunk_list, taken):
    """Centre a number on its hour, then move it as little as possible: inside the picture, and
    leaving at least 4 columns of every chunk of notable weather in view."""
    width = 4 * len(text) - 1
    home = round(hour * PER_HOUR - width / 2)
    notable = [c for c in chunk_list if c.kind in NOTABLE]
    fallback = None
    for shift in sorted(range(-12, 13), key=lambda s: (abs(s), s)):
        x = home + shift
        if not 1 <= x <= W - width - 1:
            continue
        lab = Label(hour, text, high, x)
        fallback = fallback or lab
        if all(free_run(c, taken + [lab.box]) >= 4 for c in notable):
            return lab
    return fallback


def labels(temps, chunk_list):
    """The high, then the low if it doesn't overlap the high (hovering still shows it)."""
    hi, lo = extreme_hour(temps), extreme_hour(temps, high=False)
    if hi is None:
        return []
    first = place(hi, str(round(temps[hi])), True, chunk_list, [])
    out = [first]
    if round(temps[lo]) != round(temps[hi]):
        second = place(lo, str(round(temps[lo])), False, chunk_list, [first.box])
        if not overlaps(first.box, second.box):
            out.append(second)
    return out
