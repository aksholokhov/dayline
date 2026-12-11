# How dayline draws a day

![What's in the picture](docs/anatomy.png)

## The picture
- **Size:** a 156×15 canvas with big pixels, enlarged 4× to 624×60. On a 2× screen that's 312×30 in Waybar, or
  **13 px per hour**.
- **A rolling window:** the 24 hours from 3 hours ago, so "now" is always in the fourth hour and the rest is
  what's coming. The high and low are the window's, and a window can hold a sunset and the next sunrise (or two
  sunsets): everything about the sun goes through `Day.lit()`. Before 2026-12 it was midnight to midnight.
- **One sky:** the sky is painted once for the whole day. Its colour depends only on the time, sunrise, sunset and
  cloud cover. Stretches of weather join by colour alone, with dithering only where the sky changes.
- **Whole shapes:** small clouds come in five fixed widths, and only ones that fit are used. Every cloud,
  raindrop, flake and lightning bolt is drawn whole, inside its own stretch of weather, or not at all.
- **Shared cloud layers:** when cloudy, rainy, snowy or stormy hours are next to each other, they share one layer
  with rounded ends. Its colour fades between them, for example from grey rain clouds to a purple storm.
- **Short storms stay:** one lone clear, partly cloudy or cloudy hour between other such hours is smoothed away.
  Fog, rain, snow, ice and storms never are, and each has art that works in a single hour (about 6 big pixels).
- **Numbers first:** the high (gold) and low (pale blue) get their places before the clouds, rain, sun and moon.
  If a number would hide a short storm, it moves as little as possible, but **its coloured hour mark stays put**.
  If the low would overlap the high, only the high is drawn. The current-time marker passes behind the numbers.
- **Weekdays:** the day's name ("Fri") in cream just after each 12 AM, halfway up: it's dark then, so it reads,
  and it's rarely the high or low. Left out under the marker or where a temperature would overlap it.
- **Other days:** `dayline shift` moves the window by exactly 24 h, from today as far ahead as the forecast reaches
  with an hour to spare on both sides; never before today, so clicking back always ends at today. The offset lives in `$XDG_RUNTIME_DIR/dayline/offset` with the time of the last step,
  and lapses 2 minutes later, so a glance at the bar never shows another day by mistake. A moved picture has no
  current-time marker. Clicking it still opens linecast, which can only show today.
- **Arrows:** two more `image` modules (`prev.png`, `next.png`), each the hour just past an edge: the same art as
  the window one hour earlier or later, without numbers, cut to a triangle (RGBA, see-through outside) that points
  away from the picture. The sky continues exactly; a cloud can differ, because it belongs to a different window.
- **Times:** sand-coloured "12a", "6a", "12p" and "6p" along the top, 3/4 of the temperatures' size and a different
  colour. One is left out under the current-time marker's pointer or where a temperature would overlap it.
- **Hour marks:** bolder every 3 hours. They and the marker use real pixels (26 per hour), because an hour is
  6.5 big pixels.
- **Same forecast, same picture:** random choices use seeds made from the stretch's start hour, counted from 1970,
  so as the window moves the art slides left with its hours instead of being redrawn. Only a stretch cut by the
  left edge changes, because its start hour does.
- **Unusual days:** clock changes, midnight sun, polar night, very short days and sunsets after midnight all work.
  Only forecast weather is drawn. A 30% chance of rain appears only when you hover.

![Every kind of weather](docs/weather.png)

## Hover text for each hour
A Waybar `image` has only one tooltip. Its multi-image mode gives each image its own, but in Waybar 0.16 that mode
ignores the screen's scale, so it can look blurry on high-resolution screens. So dayline draws the whole picture,
cuts it into **24 slices**, and makes each one its own `image` module. Waybar reads a tooltip from one line of
Pango markup, so line breaks are written as `&#10;`.

**The box** shows which hour you're pointing at, because each one is only 13 px wide. Waybar marks the hour as
hovered, but its CSS can only draw behind a picture, so that hour's slice is hidden and the box behind it shows.
It used to print the hour, but in a rolling window a slice is a different hour every hour, and CSS can't change
its image without reloading Waybar. So it's a plain frame (`examples/hours/frame.png`) and the hover text names
the hour, with the day if it isn't today. The slice isn't hidden any more: `-gtk-icon-transform` shrinks it by
1 px on each side so the frame shows around the weather. (An `outline` would be simpler, but GTK 3 draws
outlines only for keyboard focus.)

![The hover box](docs/hover.png)

## Forecasts
- [Open-Meteo](https://open-meteo.com/) needs no key. dayline gets **yesterday and a week ahead** every 15
  minutes (`PAST_DAYS`, `FORECAST_DAYS`), so the arrows have days to step through and there's still a picture for
  days offline. Hours the forecast
  doesn't cover are drawn blank; with no forecast for the current hour, the whole bar is. After a failure, it retries after 1, 2, 4, 8 and then 15
  minutes, and keeps the last forecast.
- After an hour without a new forecast, the marker turns red and the hover text says how old the forecast is. If
  there's nothing for today, you get a plain dark bar that can't be mistaken for weather.

## Choosing the style
The first mockups compared three styles. Chunky pixels won because they're the easiest to read at a glance:

![The first three styles](docs/styles.png)

Fog started as stripes. The soft bank (B) won:

![Three kinds of fog](docs/fog.png)

## Code
| File | What it does |
|---|---|
| `dayline/weather.py` | gets forecasts and turns them into a `Day` |
| `dayline/layout.py` | groups the hours, finds the high and low, and places their numbers |
| `dayline/art.py` | draws the picture |
| `dayline/png.py` | writes PNG files |
| `dayline/hover.py` | writes the text for each hour |
| `dayline/places.py` | finds places and saves them privately |
| `dayline/app.py` | saved forecasts, slices for Waybar, the background loop and opening linecast |
| `dayline/cli.py` | the command |
| `examples/hours/make.py` | draws the hover boxes |
