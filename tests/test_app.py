import contextlib
import datetime as dt
import io
import json
import os
import shutil
import stat
import struct
import sys
import tempfile
import unittest
import zlib
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dayline import app, art, cli, hover, places, weather  # noqa: E402

NY = {"name": "New York, US", "lat": 40.71, "lon": -74.01, "timezone": "America/New_York"}
PARIS = {"name": "Paris, Île-de-France Region, FR", "lat": 48.85, "lon": 2.35, "timezone": "Europe/Paris"}


def at(place, *when):
    return dt.datetime(*when, tzinfo=ZoneInfo(place["timezone"])).timestamp()


def response(first="2026-11-28", tz="America/New_York"):
    days = [dt.date.fromisoformat(first) + dt.timedelta(days=i) for i in range(2)]
    h = {"time": [f"{d}T{n:02d}:00" for d in days for n in range(24)]}
    for k in weather.HOURLY:
        h[k] = [1] * 48
    h["temperature_2m"] = [40 + n for n in range(48)]
    h["is_day"] = [int(7 <= n % 24 <= 16) for n in range(48)]
    return {"hourly": h, "timezone": tz, "daily": {"time": [str(d) for d in days],
            "sunrise": [f"{d}T07:05" for d in days], "sunset": [f"{d}T16:40" for d in days]}}


def result(name, admin, cc, lat, lon, tz, codes=()):
    return {"name": name, "admin1": admin, "country_code": cc, "latitude": lat, "longitude": lon, "timezone": tz,
            "postcodes": list(codes)}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        env = {k: os.path.join(self.dir, k) for k in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR")}
        os.mkdir(env["XDG_RUNTIME_DIR"], 0o700)
        for patch in (mock.patch.dict(os.environ, env),
                      mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used in a test")),
                      mock.patch("subprocess.run", side_effect=AssertionError("command run in a test"))):
            patch.start()
            self.addCleanup(patch.stop)

    def get(self, **kw):
        p = mock.patch("dayline.weather.get_json", **kw)
        self.addCleanup(p.stop)
        return p.start()

    def slice_text(self, hour):
        with open(os.path.join(app.runtime(), f"{hour:02d}.txt")) as f:
            return f.read().split("\n")

    def call(self, *args, typed=None):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        stdin = mock.Mock(isatty=lambda: typed is not None)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch("sys.stdin", stdin), \
                mock.patch("builtins.input", side_effect=typed or []):
            try:
                cli.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()


class Places(Base):
    def test_files_are_private(self):
        places.save({"home": NY, "away": None})
        path = places.config_path()
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)
        self.assertEqual(os.listdir(os.path.dirname(path)), ["places.json"])

    def test_zip_must_match_and_coordinates_are_rounded(self):
        got = self.get(return_value={"results": [
            result("New York", "New York", "US", 40.71427, -74.00597, "America/New_York", ["10001"]),
            result("Elsewhere", "Ohio", "US", 40.1, -80.1, "America/New_York", ["99999"]),
            result("Cáceres", "Extremadura", "ES", 39.4, -6.3, "Europe/Madrid", ["10001"])]})
        self.assertEqual(places.search("10001", "us"),
                         [{"name": "New York, US", "lat": 40.71, "lon": -74.01, "timezone": "America/New_York"}])
        self.assertIn("countryCode=US", got.call_args[0][0])
        with self.assertRaises(ValueError):
            places.search("10001", "USA")

    def test_exact_names_come_first(self):
        self.get(return_value={"results": [result("Paris", "A", "FR", 1, 2, "Europe/Paris"),
                                           result("Parisot", "B", "FR", 3, 4, "Europe/Paris")]})
        self.assertEqual([p["name"] for p in places.search("paris", "FR")], ["Paris, A, FR"])


class Forecast(Base):
    def test_timing(self):
        c = {"tried": 1000, "fails": 0}
        self.assertEqual([app.due(c, 1000 + s, False) for s in (60, 899, 900)], [False, False, True])
        self.assertEqual([app.due(c, 1000 + s, True) for s in (59, 60)], [False, True])
        for fails, wait in ((1, 60), (2, 120), (3, 240), (4, 480), (5, 900), (50, 900)):
            c = {"tried": 1000, "fails": fails}
            self.assertEqual([app.due(c, 1000 + wait - 1, False), app.due(c, 1000 + wait, False)], [False, True])
        self.assertTrue(app.due({"tried": 5000, "fails": 0}, 1000, False))

    def test_failures_keep_the_last_forecast_and_hide_the_place(self):
        t = at(NY, 2026, 11, 28, 9, 0)
        self.get(return_value=response())
        self.assertIsNone(app.update(NY, t))
        for bad in (dict(side_effect=OSError("https://x?latitude=40.71")), dict(return_value={"error": True}),
                    dict(return_value={"hourly": {"time": []}, "daily": {"time": []}})):
            t += 1000
            with mock.patch("dayline.weather.get_json", **bad):
                msg = app.update(NY, t)
            self.assertNotIn("40.71", msg)
            self.assertIsNotNone(app.today(NY, t)[0])
        self.assertEqual(app.read_cache(NY)["fails"], 3)
        self.assertEqual(stat.S_IMODE(os.stat(app.cache_path(NY)).st_mode), 0o600)

    def test_offline_after_midnight_then_out_of_date(self):
        self.get(return_value=response())
        app.update(NY, at(NY, 2026, 11, 28, 23, 50))
        day, stale = app.today(NY, at(NY, 2026, 11, 29, 0, 20))
        self.assertEqual((day.date, day.temps[0], stale), ("2026-11-29", 64, None))
        day, stale = app.today(NY, at(NY, 2026, 11, 29, 3, 0))
        self.assertEqual(stale, 190)
        self.assertEqual(app.today(NY, at(NY, 2026, 11, 30, 0, 1)), (None, None))

    def test_damaged_cache(self):
        places.write(app.cache_path(NY), "{half")
        self.assertEqual(app.today(NY, 0), (None, None))
        self.get(return_value=response())
        self.assertIsNone(app.update(NY, 1000))
        self.assertIsNotNone(app.read_cache(NY)["data"])


class Draw(Base):
    def pixels(self, hour):
        with open(os.path.join(app.runtime(), f"{hour:02d}.png"), "rb") as f:
            data = f.read()
        w, h = struct.unpack(">II", data[16:24])
        i = data.index(b"IDAT")
        raw = zlib.decompress(data[i + 4:i + 4 + struct.unpack(">I", data[i - 4:i])[0]])
        rows = [raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)] for y in range(h)]
        return [[tuple(r[x * 3:x * 3 + 3]) for x in range(w)] for r in rows]

    def test_slices_join_into_the_exact_picture(self):
        places.save({"home": NY, "away": None})
        self.get(return_value=response())
        t = at(NY, 2026, 11, 28, 14, 30)
        app.update(NY, t)
        app.draw(now=t)
        slices = [self.pixels(i) for i in range(24)]
        self.assertEqual({(len(s), len(s[0])) for s in slices}, {(60, 26)})
        joined = [[px for s in slices for px in s[y]] for y in range(60)]
        self.assertEqual(joined, art.render(app.today(NY, t)[0], 14.5))
        path, tip, end = self.slice_text(14)
        self.assertEqual((path, end), (os.path.join(app.runtime(), "14.png"), ""))
        self.assertTrue(tip.startswith("<b>Home · 2 PM</b>&#10;54°F · Mostly clear&#10;Humidity 1%"), tip)
        self.assertFalse([f for f in os.listdir(app.runtime()) if f.startswith(".tmp")])

    def test_uses_the_places_time_zone(self):
        places.save({"home": NY, "away": PARIS})
        self.get(return_value=response("2026-11-29", "Europe/Paris"))
        t = at(NY, 2026, 11, 28, 20, 0)                     # already 2 AM on the 29th in Paris
        app.update(PARIS, t)
        app.draw(now=t)
        self.assertEqual(app.today(PARIS, t)[0].date, "2026-11-29")
        with open(os.path.join(app.runtime(), "timezone")) as f:
            self.assertEqual(f.read(), "Europe/Paris\n")
        self.assertEqual(self.pixels(2)[30][0], art.CREAM)
        self.assertIn("Paris, Île-de-France Region, FR · 2 AM", self.slice_text(2)[1])

    def test_old_forecast_warns_and_turns_the_ruler_red(self):
        places.save({"home": NY, "away": None})
        self.get(return_value=response())
        app.update(NY, at(NY, 2026, 11, 28, 8, 0))
        app.draw(now=at(NY, 2026, 11, 28, 12, 0))
        self.assertIn("⚠ Forecast is 4 h old", self.slice_text(12)[1])
        self.assertEqual(self.pixels(12)[20][0], art.rgb("#ea6962"))

    def test_no_place_or_no_forecast(self):
        app.draw(now=at(NY, 2026, 11, 28, 8, 0))
        self.assertIn("dayline home ZIP COUNTRY", self.slice_text(0)[1])
        self.assertFalse(os.path.exists(os.path.join(app.runtime(), "timezone")))
        places.save({"home": NY, "away": None})
        app.draw(now=at(NY, 2026, 11, 28, 8, 0))
        self.assertEqual(self.slice_text(5)[1], "<b>Home</b>&#10;No forecast for today yet")
        self.assertEqual(self.pixels(5)[5][5], art.INK)


class Hover(unittest.TestCase):
    def test_every_code_has_a_name(self):
        self.assertEqual(set(hover.CONDITIONS), set(weather.KINDS))

    def test_text(self):
        x = {"temperature_2m": 30.6, "weather_code": 3, "relative_humidity_2m": 54, "wind_speed_10m": 8.2,
             "wind_direction_10m": 350, "wind_gusts_10m": 22.1, "precipitation_probability": 30}
        self.assertEqual(hover.text("A & <B>", 0, x, 130).split(hover.BREAK),
                         ["<b>A &amp; &lt;B&gt; · 12 AM</b>", "31°F · Cloudy", "Humidity 54%", "Wind 8 mph N, gusts 22",
                          "Chance of rain or snow 30%", "⚠ Forecast is 2 h old"])
        self.assertEqual(hover.text("Home", 12, {}).split(hover.BREAK), ["<b>Home · 12 PM</b>", "No data for this hour"])
        self.assertNotIn("Chance", hover.text("Home", 1, dict(x, precipitation_probability=0)))
        self.assertIn("Wind calm", hover.text("Home", 1, dict(x, wind_speed_10m=.2, wind_gusts_10m=1)))
        self.assertIn("Chance of snow", hover.text("Home", 1, dict(x, weather_code=73)))
        self.assertNotIn("\n", hover.text("Home", 1, x, 90))

    def test_pango_accepts_it(self):
        try:
            import gi
            gi.require_version("Pango", "1.0")
            from gi.repository import Pango
        except (ImportError, ValueError):
            self.skipTest("Pango isn't available to Python")
        ok, _, plain, _ = Pango.parse_markup(hover.text("A & <B>", 14, {"temperature_2m": 61, "weather_code": 2}), -1, "\0")
        self.assertEqual((ok, plain), (True, "A & <B> · 2 PM\n61°F · Partly cloudy"))


class Cli(Base):
    def test_home_place_and_back(self):
        ny = result("New York", "New York", "US", 40.714, -74.006, "America/New_York", ["10001"])
        paris = result("Paris", "Île-de-France Region", "FR", 48.853, 2.349, "Europe/Paris")

        def fake(url, timeout=15):
            if "geocoding" in url:
                return {"results": [ny if "10001" in url else paris]}
            return response(str(dt.date.today() - dt.timedelta(days=1)))
        self.get(side_effect=fake)
        self.assertIn("No place yet", self.call("place")[1])
        self.assertEqual(self.call("place", "home")[0], "Home isn't set. Run: dayline home ZIP COUNTRY")
        self.assertEqual(self.call("home", "10001", "US"), (0, "Home is now New York, US.\n"))
        self.assertEqual(self.call("place")[1], "New York, US (home)\n")
        self.assertEqual(self.call("place", "Paris", "fr")[0], 0)
        self.assertEqual(self.call("place")[1], "Paris, Île-de-France Region, FR\n")
        self.assertEqual(places.load()["home"]["name"], "New York, US")
        self.call("place", "home")
        self.assertEqual(places.current()["lat"], 40.71)

    def test_choosing(self):
        found = {"results": [result("Springfield", s, "US", i, i, "America/Chicago") for i, s in enumerate("AB")]}

        def fake(url, timeout=15):
            if "geocoding" in url:
                return found
            raise OSError
        self.get(side_effect=fake)
        self.assertIn("run this in a terminal", self.call("place", "Springfield", "US")[0])
        self.assertEqual(self.call("place", "Springfield", "US", typed=[""])[0], "Nothing changed.")
        self.assertIsNone(places.current())
        code, out = self.call("place", "Springfield", "US", typed=["9", "x", "2"])
        self.assertEqual(code, 0)
        self.assertIn("Saved, but couldn't get the forecast (OSError)", out)
        self.assertEqual(places.current()["name"], "Springfield, B, US")

    def test_bad_input_changes_nothing(self):
        self.get(side_effect=OSError)
        self.assertIn("two-letter", self.call("home", "10001", "USA")[0])
        self.assertIn("Are you online?", self.call("home", "10001", "US")[0])
        self.assertIn("--signal", self.call("update", "--signal", "99")[0])
        self.assertEqual(self.call("bogus")[0], 2)
        self.assertIsNone(places.current())

    def test_signal_only_when_asked(self):
        with mock.patch("subprocess.run") as run:
            self.call("update")
            run.assert_not_called()
            self.call("update", "--signal", "9")
            run.assert_called_once_with(["pkill", "-RTMIN+9", "-x", "waybar"], check=False)

    def test_open(self):
        with mock.patch("os.execvpe") as run:
            self.assertIn("Set your home first", self.call("open")[0])
            run.assert_not_called()
            places.save({"home": NY, "away": PARIS})
            with mock.patch.dict(os.environ, {"WEATHER_UNITS": "metric"}):
                self.call("open")
            name, args, env = run.call_args[0]
        self.assertEqual((name, args), ("linecast", ["linecast", "weather"]))
        self.assertEqual((env["WEATHER_LOCATION"], env["LINECAST_UNITS"], env["LINECAST_WIND_UNITS"]),
                         ("48.85,2.35", "imperial", "mph"))
        self.assertNotIn("WEATHER_UNITS", env)

    def test_the_loop_survives_errors(self):
        class Stop(Exception):
            pass
        err = io.StringIO()
        with mock.patch("dayline.app.refresh", side_effect=[ValueError, ValueError, None]), \
                mock.patch("time.sleep", side_effect=[None, None, Stop]), contextlib.redirect_stderr(err):
            with self.assertRaises(Stop):
                app.run()
        self.assertEqual(err.getvalue(), "unexpected error (ValueError)\nworking again\n")


if __name__ == "__main__":
    unittest.main()
