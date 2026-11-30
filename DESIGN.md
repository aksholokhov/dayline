# How dayline draws a day

![What's in the picture](docs/anatomy.png)

## The picture
- **Size:** a 156×15 canvas with big pixels, enlarged 4× to 624×60. On a 2× screen that's 312×30 in Waybar, or
  **13 px per hour**, with noon exactly in the middle.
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
- **Hour marks:** bolder every 3 hours. They and the marker use real pixels (26 per hour), because an hour is
  6.5 big pixels.
- **Same forecast, same picture:** random choices use seeds made from the date and the stretch's start hour.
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
A see-through slice kept some of the weather, but made the time hard to read. The boxes never change, so
they're ordinary images (`examples/hours`) and dayline doesn't have to draw them.

![The hover box](docs/hover.png)

## Forecasts
- [Open-Meteo](https://open-meteo.com/) needs no key. dayline gets **today and tomorrow** every 15 minutes, so
  there's still a picture after midnight when offline. After a failure, it retries after 1, 2, 4, 8 and then 15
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
