<h1 align="center">dayline</h1>

<p align="center"><b>Today's weather as a tiny pixel-art landscape for <a href="https://github.com/Alexays/Waybar">Waybar</a>.</b><br>
The last 3 hours and the next 20, with right now always in the same place.</p>

<p align="center"><img src="docs/day.gif" alt="A day scrolling past a fixed marker: rain and lightning, sunset, night, then the next morning" width="100%"></p>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/bar-light.png">
  <img src="docs/bar-dark.png" alt="Drawing of dayline in the middle of a Waybar, between the date and the time" width="100%">
</picture>

Each picture is drawn from the forecast. Night turns into sunrise, clouds roll in, rain turns into a storm and back
again, and **no cloud is ever cut in half**.

![Five windows: clear, stormy, foggy, snowy, and hot with a one-hour storm](docs/hero.png)

## What you can see
![Labels pointing to 3 hours ago, the high, the storm, now, 6 PM, sunset, midnight, the low and sunrise](docs/anatomy.png)

- **The next day at a glance:** every sunrise and sunset in it, the moon, and 11 kinds of weather. Even a one-hour storm gets its
  own lightning bolt.
- **The high and low** of those 24 hours, in gold and pale blue. A mark in the same colour shows when each one happens.
- **Details for every hour:** hover for the temperature, conditions, humidity, wind and any chance of rain or snow.
  A box shows which hour you're pointing at; hours that aren't today name their day ("Thu 3 AM").
- **Other days:** the arrows at both ends step the picture a day ahead or back, through the week ahead but never
  before today, so clicking back always brings you home; right-click either one, or wait two minutes, to come back
  to today too. The arrows show the hour just past each
  edge, so the weather runs on into them, and each day's name ("Fri") sits just after its midnight.
- **A forecast that works offline:** it saves yesterday and a week ahead, so the picture keeps going for days
  without a connection; hours it doesn't cover are blank. If the forecast gets old, the marker turns red.
- **Your place, or anywhere else:** `dayline place "Paris" FR` switches the picture to Paris and its time zone.
- **More detail in one click:** it can open [linecast](https://github.com/ashuttl/linecast), a wonderful weather app
  for the terminal, for the same place.
- **Just Python:** no API key and no other Python packages.

![A gold frame around the 2 PM storm, with that hour's details below](docs/hover.png)

![Every kind of weather](docs/weather.png)

### Real forecasts
The current window in six cities, from Open-Meteo. The sun barely rises in Tromsø at that time of year.

![Forecasts for New York, London, Singapore, Reykjavík, Tromsø and Sydney](docs/cities.png)

## Install
You need Linux, Python 3.10 or newer with time zone data (most distributions include it), `pkill`, and Waybar.
**It's been tested with Waybar 0.16 on a 2× screen**, but not on a 1× screen. The picture is 312×30, so it works
best with a bar 30 px tall.

1. **Get it** (make sure `~/.local/bin` is in your `PATH`):

   ```sh
   git clone https://github.com/aksholokhov/dayline.git ~/.local/share/dayline
   mkdir -p ~/.local/bin
   ln -s ~/.local/share/dayline/bin/dayline ~/.local/bin/dayline
   ```

2. **Set your home,** using a ZIP code, postcode or town and a two-letter country code. In Bash or Zsh, a space
   before the command keeps it out of your history, but only if your shell is set up for that (`HISTCONTROL=ignorespace`
   or `setopt hist_ignore_space`).

   ```sh
    dayline home 10001 US
   ```

3. **Add it to Waybar.** This prints 24 modules, one for each hour, and the two arrows, to paste into your config. Add
   [`examples/style.css`](examples/style.css) to your stylesheet too, copy the hover boxes next to it, then restart
   Waybar.

   ```sh
   ~/.local/share/dayline/examples/config.py
   cp -r ~/.local/share/dayline/examples/hours ~/.config/waybar/
   ```

   If you don't want the boxes, skip the `cp` and leave out the optional part of `style.css`. To change how they
   look, edit and run `make.py` in your copy of `hours`, then restart Waybar.

   To open [linecast](https://github.com/ashuttl/linecast) when you click the picture, install it and add your
   terminal's command, for example `--click "foot dayline open"`.

4. **Start it** once Waybar has restarted with the new config, so that Waybar is ready for dayline's signal:

   ```sh
   mkdir -p ~/.config/systemd/user
   cp ~/.local/share/dayline/examples/dayline.service ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now dayline.service
   ```

   The service starts with `graphical-session.target`. If your desktop doesn't use that, run
   `dayline run --signal 9` when it starts.

**Keep the picture in the middle of the screen:** put things of equal width on each side of it, such as the date and
time. [`examples/clock.sh`](examples/clock.sh) shows them in the chosen place's time zone.

## Use
| Command | What it does |
|---|---|
| `dayline home 10001 US` | set your home and switch to it |
| `dayline place "Paris" FR` | switch to another place |
| `dayline place home` | switch back |
| `dayline place` | show the current place |
| `dayline update` | get the latest forecast now (at most once a minute) |
| `dayline open` | open linecast for the current place |
| `dayline shift -1` / `+1` / `0` | show the picture a day back or ahead, or today (what the arrows run) |

Add `--signal 9` to the commands that set your home, switch places, shift or update the forecast to refresh the bar right
away. Otherwise, it changes within a minute.
Temperatures are in °F and wind is in mph. There's no setting for other units yet.

## Privacy
- **On your computer:** your places and forecasts are in files only your account can open. The names of the saved
  forecast files include rounded coordinates. When you hover at home, it just says **Home**, but your local
  weather could still be a clue to where you live, so think before sharing a screenshot.
- **Online:** Open-Meteo gets your search when you look up a place, then its coordinates, rounded to two decimals
  (under a mile), for each forecast. It also sees your IP address, and says its logs may include coordinates and
  are deleted after 90 days ([terms](https://open-meteo.com/en/terms)). dayline doesn't contact anyone else, but
  linecast uses [several other services](https://github.com/ashuttl/linecast/blob/main/docs/sources.md).
- Open-Meteo's free API is for **non-commercial use**.

## Learn more
[DESIGN.md](DESIGN.md) explains how the picture is made, and shows the styles that didn't make it.

```sh
python3 -m unittest discover -s tests    # 40 tests, including 2,000 random days; no internet needed
docs/make_images.py                      # remake the README's images (needs Pillow and a Nerd Font)
```

If the font isn't found, set `DAYLINE_FONT` to a Nerd Font file.

## Credits
- Weather data by [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
  Place search uses its geocoding service, based on [GeoNames](https://www.geonames.org/). dayline groups and
  smooths the forecast to draw it.
- The colours are inspired by [gruvbox-material](https://github.com/sainnhe/gruvbox-material) and the
  [powerarrow](https://github.com/romockee/powerarrow) theme. The style is a nod to classic roguelikes. All the art
  is original and drawn by code.
- Designed by [@aksholokhov](https://github.com/aksholokhov) and built with [Claude Code](https://claude.com/claude-code).

## License
[MIT](LICENSE)
