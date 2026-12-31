# Data description (single source of truth for fields and units)

Every city has its own folder, `data/<id>/`, built from its config (`config.json`, or `configs/<id>.json`). `data/cities.json` lists the built cities for the page's city menu.

Units below come from the provider's own parameter names or documentation, or from a parameter
we set explicitly in the request. None were inferred from value ranges.

## Model data: Open-Meteo Historical Forecast API (archived weather-model output)
Request sets `wind_speed_unit=ms`, `temperature_unit=celsius`, `timezone=GMT`, so all times are UTC.
This is not ERA5 and not station data.

| Field | Meaning | Unit | Where |
|---|---|---|---|
| `wind_speed_10m` | Wind speed at 10 m above ground | m/s (requested explicitly) | city.json |
| `wind_direction_10m` | Meteorological direction the wind blows **from**; 0 = from north, 90 = from east | degrees | city.json |
| `temperature_2m` | Air temperature at 2 m | °C (requested explicitly) | city.json |
| `time` | Start of the hour, UTC, `YYYY-MM-DDTHH:MM` | UTC | city.json |

## wind.bin (written by fetch.py)
- int8 pairs `(u, v)`, layout: time step, then latitude (south to north), then longitude (west to east).
- `u` = eastward wind component, `v` = northward wind component; positive u blows towards east, positive v towards north.
- Real value in m/s = stored integer × `scale` (0.25). `-128` in either component = missing.
- Derived from the 10 m speed and direction above, taking every 3rd hour.

## meta.json
| Field | Meaning | Unit |
|---|---|---|
| `start` | Time of the first step | UTC |
| `end` | Last day requested | UTC date |
| `steps`, `stepHours` | Number of time steps, hours between them | count, hours |
| `lats`, `lons` | Grid coordinates | degrees north, east |
| `scale`, `missing` | int8 scaling, missing marker | m/s per unit, integer |

## Airport check: Iowa Environmental Mesonet, the station named in the config (obs.json)
The station is optional. Request variables `sknt` (knots), `drct` (degrees, direction wind blows from), `tmpc` (°C).
`prep.py` converts to m/s (1 kt = 0.514444 m/s) and keeps the report nearest to each model hour,
within 30 minutes. `null` = no report.

| Field | Meaning | Unit |
|---|---|---|
| `wind_speed` | Observed wind speed | m/s (converted) |
| `wind_direction` | Observed direction wind blows from | degrees |
| `temperature` | Observed air temperature | °C |

## compare.json
Model minus airport, over hours with both values. Direction uses only hours where both speeds are at least 2 m/s.
`speed_*` m/s, `direction_*` degrees, `temp_*` °C, `vector_rmse_ms` m/s.

## places.json and land.json
Natural Earth data (public domain). `land.json`: land polygons clipped to the map box, `[lon, lat]` in degrees.
`places.json`: up to 14 of the most populous nearby towns, `{name, lat, lon}` in degrees, drawn as context on the map.

## Config fields (config.json and configs/*.json)
| Field | Meaning | Unit |
|---|---|---|
| `id` | Folder name under `data/` | a-z, 0-9, `-`, `_` |
| `city` | `name`, `lat`, `lon` of the point the air path ends at | degrees north, east |
| `reference` (optional) | `name`, `lat`, `lon`, `radiusKm` of a place the path is tested against | degrees, km |
| `bounds` | `south`, `north`, `west`, `east` of the map and wind grid | degrees |
| `timezone` | IANA zone used for every displayed time (daylight saving and half-hour zones supported) | zone name |
| `defaultDate`, `defaultHour` | Moment the page opens on, in the city's local time | date, hour 0-23 |
| `station` (optional) | `icao`, `name` of the airport used for the check | ICAO code |
| `windSplit` (optional) | `bearing` the "side A" wind comes from, labels `a` and `b`, `title`, `blurb` | degrees clockwise from north |
| `windFarm` (optional) | `name`, `lat`, `lon`, `radiusKm` of a wind corridor to outline on the map | degrees, km |
| `title`, `subtitle`, `intro` | Text at the top of the page | text |

Supported bounds: west smaller than east (no crossing the date line), within 66° of the equator, at least 2° each way, at most 400 grid points, spans a multiple of the grid step.

## Choices made in the app (not data)
- Display times follow the config's time zone. Steps are every 3 hours in UTC, so local clock times shift by an hour across a daylight-saving change.
- "Side A" wind (the blue side of the year strip and the monthly bars) = wind from within 90° of `windSplit.bearing`. Karachi uses 215° (south-west, the sea side). With no `windSplit` the bearing points at the reference place, or north if there is none. Calm (< 1 m/s) is ignored.
- "Passed near the reference place" = back path comes within `radiusKm` of it, at any time in the last 48 hours.

## Wind farm settings (page only, saved in the browser per city)
| Setting | Meaning | Unit |
|---|---|---|
| Rated power | Maximum output of one turbine | MW |
| Rotor diameter, hub height | Size and height of one turbine | m |
| Cut-in, rated, cut-out speed | Hub-height wind speeds where output starts, reaches rated power, and stops | m/s |
| Wind shear exponent | Exponent in hub wind = 10 m wind × (hub height / 10)^exponent. An assumption, default 0.143 | dimensionless |
| Other losses | Flat share of energy lost to availability, electrical and other causes | % |
Energy is power × hours per 3-hour step, summed: MWh per step, shown as GWh.
