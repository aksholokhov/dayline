import os
import random
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dayline import art, layout, png, weather  # noqa: E402
from dayline.weather import Day               # noqa: E402

KINDS = sorted(art.COVER)
# A colour that shows the weather is visible, and the fewest chunky pixels of it to expect
SIGNS = {"drizzle": (art.DRIZZLE, 3), "rain": (art.RAIN, 4), "downpour": (art.RAIN, 6), "snow": (art.FLAKE, 2),
         "blizzard": (art.FLAKE, 5), "storm": (art.BOLT, 8), "freezing": (art.ICE, 2)}


def day(kinds, temps=None, **kw):
    return Day(date="2026-11-28", kinds=list(kinds), temps=temps or [50 + h % 12 for h in range(24)], **kw)


def random_day(r):
    kinds = []
    while len(kinds) < 24:
        kinds += [r.choice(KINDS)] * r.choice((1, 1, 2, 3, 6, 12))
    base = r.choice((-25, 3, 48, 95))
    temps = [None if r.random() < .03 else base + r.uniform(0, 14) for _ in range(24)]
    sr = r.uniform(3, 11)
    return Day(date=f"2026-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}", kinds=kinds[:24], temps=temps,
               sunrise=sr, sunset=min(24.5, sr + r.uniform(.1, 18)),
               polar=r.choice(("", "", "", "", weather.ALWAYS_DAY, weather.ALWAYS_NIGHT)))


class Layout(unittest.TestCase):
    def test_chunks_cover_the_day(self):
        r = random.Random(1)
        for _ in range(500):
            cs = layout.chunks(random_day(r).kinds)
            self.assertEqual((cs[0].start, cs[-1].end), (0, 24))
            for a, b in zip(cs, cs[1:]):
                self.assertEqual(a.end, b.start)
                self.assertNotEqual(a.kind, b.kind)
                self.assertLessEqual(a.x1, b.x0)

    def test_notable_hours_are_never_smoothed_away(self):
        r = random.Random(2)
        for _ in range(500):
            kinds = random_day(r).kinds
            shown = [c.kind for c in layout.chunks(kinds) for _ in range(c.start, c.end)]
            for before, after in zip(kinds, shown):
                if before in layout.NOTABLE or after in layout.NOTABLE:
                    self.assertEqual(before, after)

    def test_a_lone_sky_hour_is_smoothed(self):
        self.assertEqual(len(layout.chunks(["clear"] * 9 + ["partly"] + ["clear"] * 14)), 1)

    def test_extremes(self):
        t = [50] * 24
        t[3] = 70
        t[10:13] = [70.2, 69.8, 70.4]                # all round to 70: the longer stretch wins
        self.assertEqual(layout.extreme_hour(t), 11)
        t[18:21] = [70] * 3                          # the same length: the earlier one wins
        self.assertEqual(layout.extreme_hour(t), 11)
        self.assertIsNone(layout.extreme_hour([None] * 24))

    def test_numbers_fit_and_do_not_overlap(self):
        r = random.Random(3)
        for _ in range(1000):
            d = random_day(r)
            labs = layout.labels(d.temps, layout.chunks(d.kinds))
            for lab in labs:
                self.assertTrue(0 <= lab.box[0] and lab.box[2] <= layout.W, lab)
            if len(labs) == 2:
                self.assertFalse(layout.overlaps(labs[0].box, labs[1].box))

    def test_edges(self):
        for hour in (0, 23):
            t = [60.0] * 24
            t[hour] = -101
            lab = layout.labels(t, layout.chunks(["clear"] * 24))[1]
            self.assertEqual((lab.hour, lab.text), (hour, "-101"))
            self.assertTrue(0 <= lab.box[0] and lab.box[2] <= layout.W)


class Art(unittest.TestCase):
    def check_whole(self, c):
        for name, box, (x0, x1) in c.placed:
            self.assertTrue(x0 <= box[0] < box[2] <= x1, (name, box, (x0, x1)))
            self.assertTrue(0 <= box[0] and box[2] <= layout.W and 0 <= box[1] and box[3] <= layout.H, (name, box))
            if name != "fog":                        # a backdrop, like the sky: numbers go over it
                for lab in c.labels:
                    self.assertFalse(layout.overlaps(box, lab.box), (name, box, lab))

    def test_random_days_are_whole_and_repeatable(self):
        r = random.Random(4)
        for i in range(2000):
            d = random_day(r)
            c = art.paint(d)
            self.check_whole(c)
            if i % 20 == 0:
                self.assertEqual(c.px, art.paint(d).px)

    def test_every_kind_shows_at_every_length(self):
        """Including when the high or low is in the middle of it, by day and by night."""
        for kind in layout.NOTABLE:
            for n in (1, 2, 3, 6, 12, 24):
                for start in sorted({0, 1, 2, 7, 12, 13, 19, 23, 24 - n}):
                    if start + n > 24:
                        continue
                    for lo, hi in ((48, 66), (-12, 104)):
                        for high in (True, False):
                            t = [(lo + hi) / 2] * 24
                            t[start + n // 2] = hi if high else lo
                            t[(start + n // 2 + 9) % 24] = lo if high else hi
                            kinds = ["clear"] * 24
                            kinds[start:start + n] = [kind] * n
                            c = art.paint(day(kinds, t))
                            self.check_whole(c)
                            ch = next(x for x in c.chunks if x.kind == kind)
                            where = (kind, n, start, high, lo)
                            shapes = [p for p in c.placed if p[0] == ("bolt" if kind == "storm" else kind)]
                            self.assertGreaterEqual(len(shapes), 1 if kind in ("storm", "fog") else 2, where)
                            if kind == "fog":
                                self.assertGreaterEqual(self.fog_seen(day(kinds, t), ch), 8, where)
                            if kind in SIGNS:
                                colour, least = SIGNS[kind]
                                seen = sum(c.px[y][x] == colour for y in range(layout.H)
                                           for x in range(ch.x0, ch.x1)
                                           if not any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in c.taken))
                                self.assertGreaterEqual(seen, least, where)

    def fog_seen(self, d, ch):
        """How many fog pixels stand out from the sky behind them, not counting any under a number."""
        def light(p):
            p = [v / 255 for v in p]
            p = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in p]
            return .2126 * p[0] + .7152 * p[1] + .0722 * p[2]
        c, real = art.paint(d), art.fog
        try:
            art.fog = lambda *a: None
            plain = art.paint(d)
        finally:
            art.fog = real
        seen = 0
        for y in range(layout.H):
            for x in range(ch.x0, ch.x1):
                if not any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in c.taken):
                    a, b = sorted((light(c.px[y][x]), light(plain.px[y][x])))
                    seen += (b + .05) / (a + .05) > 1.3
        return seen

    def test_neighbouring_wet_hours_share_one_cloud_layer(self):
        kinds = ["clear"] * 4 + ["cloudy"] * 2 + ["rain"] * 3 + ["storm"] + ["downpour"] * 2 + ["clear"] * 12
        decks = [p for p in art.paint(day(kinds)).placed if p[0] == "deck"]
        self.assertEqual(len(decks), 1)
        self.assertEqual(decks[0][1][0], 26)

    def test_a_steady_cloudy_sky_is_smooth(self):
        c = art.paint(day(["cloudy"] * 24, [50] * 24, polar=weather.ALWAYS_NIGHT))
        box = c.taken[0]
        open_sky = {c.px[y][x] for y in range(layout.H) for x in range(layout.W)
                    if y >= art.DECK_ROWS and not (box[0] <= x < box[2] and box[1] <= y < box[3])}
        self.assertEqual(len(open_sky), 1)

    def test_output_size_and_ruler(self):
        d = day(["clear"] * 24)
        for now in (None, 0, 12, 23.99):
            rows = art.render(d, now)
            self.assertEqual((len(rows), {len(x) for x in rows}), (60, {624}))
        self.assertEqual(art.render(d, 12)[30][311:313], [art.CREAM, art.CREAM])

    def test_ruler_goes_behind_numbers(self):
        d = day(["clear"] * 24)
        c = art.paint(d)
        for lab in c.labels:
            with_ruler = art.render(d, (lab.x + lab.width / 2) / layout.PER_HOUR)
            for y in range(lab.box[1], lab.box[3]):
                for x in range(lab.box[0], lab.box[2]):
                    if c.px[y][x] in (art.DARK, art.GOLD if lab.high else art.LOW):
                        self.assertEqual(with_ruler[y * 4 + 1][x * 4 + 1], c.px[y][x])

    def test_hour_marks_are_evenly_spaced(self):
        rows = art.render(day(["clear"] * 24, [50] * 24))
        for hour in range(1, 24):
            self.assertIn(rows[58][hour * 26], (art.CREAM, art.SAND, art.GOLD, art.LOW), hour)
            self.assertEqual(rows[58][hour * 26 + (2 if hour % 3 == 0 else 1)], art.DARK, hour)

    def test_odd_days(self):
        for kw in (dict(polar=weather.ALWAYS_DAY), dict(polar=weather.ALWAYS_NIGHT), dict(sunrise=11.9, sunset=12.1),
                   dict(sunrise=1, sunset=24.6)):
            self.check_whole(art.paint(day(["clear"] * 12 + ["partly"] * 12, **kw)))
        self.assertEqual(art.paint(day(["clear"] * 24, [None] * 24)).labels, [])


class Weather(unittest.TestCase):
    def response(self, stamps, is_day=None, sun=("2026-11-28T07:05", "2026-11-28T16:40")):
        n = len(stamps)
        hourly = {k: [1] * n for k in weather.HOURLY}
        hourly["temperature_2m"] = list(range(n))
        hourly["is_day"] = is_day or [int(7 <= i <= 16) for i in range(n)]
        hourly["time"] = stamps
        return {"hourly": hourly, "timezone": "America/New_York",
                "daily": {"time": ["2026-11-28"], "sunrise": [sun[0]], "sunset": [sun[1]]}}

    def stamps(self, hours):
        return [f"2026-11-28T{h:02d}:00" for h in hours]

    def test_normal_day(self):
        d = weather.parse(self.response(self.stamps(range(24))))
        self.assertEqual((d.temps, d.polar), (list(range(24)), ""))
        self.assertAlmostEqual(d.sunrise, 7 + 5 / 60)

    def test_clock_changes(self):
        short = weather.parse(self.response(self.stamps([0, 1, *range(3, 24)])))
        self.assertEqual((len(short.temps), short.temps[:4]), (24, [0, 1, 1, 2]))
        long = weather.parse(self.response(self.stamps([0, 1, 1, *range(2, 24)])))
        self.assertEqual((len(long.temps), long.temps[:4]), (24, [0, 1, 3, 4]))

    def test_polar_and_late_sunset(self):
        same = ("2026-11-28T00:00", "2026-11-28T00:00")
        self.assertEqual(weather.parse(self.response(self.stamps(range(24)), [1] * 24, same)).polar, weather.ALWAYS_DAY)
        self.assertEqual(weather.parse(self.response(self.stamps(range(24)), [0] * 24, same)).polar, weather.ALWAYS_NIGHT)
        late = weather.parse(self.response(self.stamps(range(24)), None, ("2026-11-28T03:00", "2026-11-29T00:20")))
        self.assertAlmostEqual(late.sunset, 24 + 20 / 60)

    def test_codes(self):
        self.assertEqual(set(weather.KINDS.values()), set(KINDS))
        self.assertEqual([weather.kind_of(None, c) for c in (0, 50, 100, None)], ["clear", "partly", "cloudy", "partly"])

    def test_coordinates_are_rounded(self):
        url = weather.url_for(40.712776, -74.005974)
        self.assertIn("latitude=40.71&longitude=-74.01&", url)


class Png(unittest.TestCase):
    def test_round_trip(self):
        rows = [[(1, 2, 3), (4, 5, 6)], [(7, 8, 9), (250, 251, 252)]]
        data = png.encode(rows)
        self.assertEqual(struct.unpack(">II", data[16:24]), (2, 2))
        i = data.index(b"IDAT")
        n = struct.unpack(">I", data[i - 4:i])[0]
        self.assertEqual(zlib.decompress(data[i + 4:i + 4 + n]),
                         b"\0\1\2\3\4\5\6" + b"\0\7\x08\x09\xfa\xfb\xfc")


if __name__ == "__main__":
    unittest.main()
