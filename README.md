# Quetta ki Hawa? Where does Karachi's wind come from?

An open-source animated map of a year of wind over southern Pakistan and the northern Arabian Sea.
It traces the air reaching Karachi back 48 hours and tests the popular idea that Karachi's cool
breeze comes from Quetta.

**What the data is.** Archived weather-model output from the Open-Meteo Historical Forecast API.
It is not ERA5 and not station readings. The map is a model reconstruction, and the back-paths are
estimates (10 m winds only, no vertical air movement, 1° grid).

## Run it

```
python3 fetch.py      # wind grid + city series -> data/karachi/   (about 5 minutes)
python3 prep.py       # coastline, nearby towns, airport observations, model-vs-airport gap
python3 -m http.server
```

Then open <http://localhost:8000>. Python 3.8+ only, no packages. The page is plain JavaScript and
canvas with no build step. It must be served over http (not opened as a file) so it can read `data/`.

- `fetch.py` downloads 365 days ending yesterday (UTC) on a 1° grid, 3-hourly, and packs it into `data/<id>/wind.bin`.
  Use `--end YYYY-MM-DD` for another window and `--step 0.5` for a finer grid (about 2 hours).
  It respects the API rate limit and caches finished batches, named by city area, start date, end date and step.
  It then checks that the config's default date has no missing values and stops with a message if it does.
  Gaps are never filled in.
- `prep.py` adds Natural Earth land and towns, airport observations and `compare.json`.
- Field names and units are defined once, in [data/DATA.md](data/DATA.md).
- The shipped build covers **31 Dec 2025 to 30 Dec 2026** and opens on 29 Dec 2026, 17:00.
  A link such as `#karachi-2026-07-15-17` (city, local date, hour) opens any moment, and `#lahore` opens another city.

## Add your own city

Every place name, coordinate, time zone and label comes from a config file. Copy `configs/lahore.json`
(an inland city) or `config.json` (a coastal one), edit it, then:

```
python3 fetch.py --config configs/mycity.json
python3 prep.py  --config configs/mycity.json
```

The city then appears in the page's **City** menu (`fetch.py` adds it to `data/cities.json`). Fields are listed in
[data/DATA.md](data/DATA.md). Optional parts (reference place, airport, wind split) are simply left out of the page if
absent. Unsupported areas are rejected with a clear message: ones that cross the date line, reach beyond 66° latitude,
span under 2°, or need more than 400 grid points.

Times use the config's IANA zone, so daylight saving and half-hour zones (for example `Asia/Kolkata`) work.
Wind is moved with longitude scaled by the cosine of latitude, so paths stay right at any latitude.
Only cities that have been built appear in the menu: a year of data takes about 5 minutes to download, so
the page cannot fetch a new city on demand.

Tests: `python3 tests/test_config.py` (bad bounds, zones and values are rejected) and
`node tests/test_time.js` (time zones, daylight saving, half-hour zones).

## What the year shows (this build)

- **Quetta:** 5 of 2,903 back-paths (0.2%) passed within 150 km of Quetta in the 48 hours before reaching
  Karachi. The 48-hour reach of a typical path is about 360 km, and Quetta is 592 km away. 69% of paths leave
  the mapped area first, so their earlier history is unknown. On this evidence, the model gives no support
  to "Quetta ki hawa" as a direct 48-hour route. It cannot rule out a longer or higher-level route.
- **Sea breeze:** wind from the sea side of Karachi's coast is in the majority (15-day smoothing) from
  about 15 Feb to 22 Oct. Winter and late autumn are close to an even split between land and sea sides.

These numbers are computed by the page from the data, so they change if you rebuild with another window.

## Model against Karachi airport (OPKC)

Over 8,639 hours with both a model value and an airport report:

| Quantity | Gap (model minus airport) |
|---|---|
| Wind speed | model is **1.65 m/s lower** on average; typical gap 1.97 m/s |
| Wind direction | off by **17°** on average (hours when both winds are at least 2 m/s); bias 1° |
| Wind vector | RMS error 3.02 m/s |
| Temperature | bias −0.51 °C; typical gap 1.29 °C (8,739 hours) |

The model cell is an average over a grid box that includes sea, so it is smoother than a single airport
anemometer. Direction agrees much better than speed, which the model runs low on.

## Cities included

Karachi (default), Gwadar, Muscat, Dubai and Doha (hot, dry coasts with sea breezes like Karachi's), and Lahore (inland).
Gwadar has no airport observations available, so its page has no airport comparison.

## Wind farm (just for fun)

Press **Place turbines on the map**, click to add or remove turbines, or start with **Example farm** (12 turbines in
the approximate Gharo–Jhimpir wind corridor, dashed on the Karachi map). Choose a turbine model or edit its rated power,
rotor diameter, hub height and cut-in, rated and cut-out speeds. The page reports power now, energy per year,
capacity factor, energy lost to wakes and energy by month.

How the estimate works, and why to treat it as rough:
- The data is wind at 10 m. Hub-height wind = 10 m wind × (hub height / 10 m)^shear exponent. The exponent (default 0.143)
  is an assumption you can change; it matters a lot.
- Power is zero below cut-in, rises with the cube of speed to rated speed, stays flat to cut-out, then shuts off.
- Wakes use the Jensen/Park model (thrust coefficient 0.8, decay 0.075). Other losses are a flat percentage.
- Wind is sampled every 3 hours on a 1° model grid, which smooths out gusts and local speed-ups.
- Model winds run low at some airports (1.65 m/s at Karachi), so real output is probably higher than shown.
  The example farm shows about a 16% capacity factor; do not quote it as a forecast.

## Inland example: Lahore

`configs/lahore.json` has no coast, so the page splits the wind by whether it comes from the direction of Delhi
(the reference place) and labels nearby towns instead. Against the Lahore airport (OPLA) the model is 0.44 m/s
lower on average, direction is off by 33° on average (only 1,855 hours have both winds at 2 m/s or more) and
temperature is 0.35 °C low.

## Limits

- Not a forecast; one location (Karachi); no air quality; no political borders.
- 1° grid: a near miss of Quetta at this resolution proves nothing either way.
- Back-paths follow 10 m wind. Real air also moves up and down.

## Licence and credits

Code: MIT (see [LICENSE](LICENSE)). Data:

- Wind and temperature: [Open-Meteo](https://open-meteo.com/) Historical Forecast API, CC BY 4.0.
  The free API is for non-commercial use.
- Airport observations: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/), station OPKC.
- Coastline and land: [Natural Earth](https://www.naturalearthdata.com/), public domain.
