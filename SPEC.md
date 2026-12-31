# Quetta ki Hawa? Where does Karachi's wind come from?

Draft spec v0.1. ## Goal
An open-source, animated map that shows how wind reaches Karachi through the year, and checks the popular "Quetta ki hawa" idea against data.

## Questions it answers
1. Which way is the wind blowing over Karachi at a chosen date and hour?
2. Where was that air over the previous 48 hours? Did it pass near Quetta?
3. When in the year does the north-easterly winter flow give way to the south-westerly sea breeze?

## Version 1 features
| Feature | What the user sees |
|---|---|
| Flow map | Animated particles over southern Pakistan and the northern Arabian Sea, coloured by speed, with arrows that make direction clear in a still image |
| Time control | Year slider, hour of day, play button |
| Air path | A trail traced backwards from Karachi for up to 48 hours, labelled as an estimate |
| Karachi panel | Speed, direction and temperature for the chosen time |
| Sharing | A plain link to any month or preset moment |

Later: monthly wind roses, airport comparison charts, Urdu labels.

Not in version 1: forecasts, other cities, air quality, accounts.

## Any city
All location settings live in one config file per city (`config.json` is Karachi; `configs/` holds others). The page has a city menu listing every built city, a large-map toggle, and uses each city's own time zone.

## Data
| Item | Choice |
|---|---|
| Source | Open-Meteo Historical Forecast API: archived weather-model output (not ERA5, not station readings) |
| Period | Rolling 365 days ending yesterday (UTC); `--end YYYY-MM-DD` to choose. Current build: 31 Dec 2025 to 30 Dec 2026 |
| Area | 23°N to 31°N, 63°E to 71°E, every 1° (81 points); `--step 0.5` for 289 points |
| Time step | 3-hourly for the map, hourly for Karachi |
| Variables | 10 m wind speed and direction; 2 m temperature for Karachi |
| Times | Stored in UTC, shown in Pakistan time (UTC+5). App opens on 29 Dec 2026 |
| Check | Karachi airport (OPKC) observations from Iowa Environmental Mesonet |
| Coastline | Natural Earth (public domain). No political borders in version 1 |

## Architecture
- `fetch.py` downloads the data, respects the API's rate limits and packs the wind values into a compact binary file.
- A single web page (plain JavaScript and canvas, no build step) reads that file.
- **GitHub repo and GitHub Pages:** code plus data file.
- **Claude artifact:** the same page with the data file published beside it. It is a snapshot, because artifact pages cannot call outside APIs.

## Honesty rules
- The map is archived weather-model output, not station measurements, and says so on screen.
- A backward trail from 10 m winds is approximate. It ignores vertical movement of air.
- The page reports what the data shows about Quetta, whichever way it comes out.

## Licence and credit
- Code: MIT.
- Data: credit Open-Meteo (CC BY 4.0), Natural Earth and Iowa Environmental Mesonet. The free Open-Meteo API is for non-commercial use.

## Done when
- The map and air path work on a phone and a laptop.
- Karachi values have been compared with airport observations, and the gap is written in the README.
- A new user can rebuild the data with one command.

## Build order (for Claude Code)
1. Run `python3 fetch.py` and check that `data/karachi/` holds `wind.bin`, `meta.json` and `city.json`.
2. Flow map with time control. Check direction: in `meta.json` order, positive u blows east and positive v blows north.
3. 48-hour air path: step backwards from Karachi, interpolating wind in space and time. Stop at the grid edge.
4. Airport comparison and README.
5. Publish to GitHub Pages and as a Claude artifact.