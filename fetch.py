#!/usr/bin/env python3
"""Download a rolling 365 days of wind data for one city from Open-Meteo.

Usage:  python3 fetch.py                         # config.json, 365 days ending yesterday (UTC)
        python3 fetch.py --config configs/lahore.json
        python3 fetch.py --end 2026-12-29        # choose the last day
        python3 fetch.py --step 0.5              # finer grid (more requests, about 2 hours)
Needs only Python 3.8+. Safe to stop and re-run: finished batches are cached.
Writes data/<id>/wind.bin, meta.json and city.json (<id> comes from the config).
Data: archived weather-model output from the Open-Meteo Historical Forecast API
(CC BY 4.0), not station readings. Free API: non-commercial use.
"""
import argparse, array, datetime, json, math, pathlib, time, urllib.error, urllib.parse, urllib.request
import cityconfig

API = "https://historical-forecast-api.open-meteo.com/v1/forecast"
SCALE = 0.25      # m/s per stored unit (int8)
BATCH = 20        # locations per request
PER_HOUR = 4500   # stay under the free limit of 5000 weighted calls per hour


def get(params, tries=6):
    url = API + "?" + urllib.parse.urlencode(params, safe=",")
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise SystemExit(f"API error {e.code}: {e.read().decode()[:300]}")
            wait = 65 * (i + 1)
        except (urllib.error.URLError, TimeoutError):
            wait = 10 * (i + 1)
        print(f"  retrying in {wait}s")
        time.sleep(wait)
    raise SystemExit("Gave up. Run again later; finished batches are kept.")


def uv(speed, direction):
    """Meteorological direction is where the wind comes FROM. Return int8 u (east), v (north)."""
    if speed is None or direction is None:
        return -128, -128  # missing
    r = math.radians(direction)
    q = lambda x: max(-127, min(127, round(x / SCALE)))
    return q(-speed * math.sin(r)), q(-speed * math.cos(r))


def main():
    ap = argparse.ArgumentParser()
    yesterday = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).date()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--end", type=datetime.date.fromisoformat, default=yesterday,
                    help="last day, YYYY-MM-DD (default: yesterday, UTC)")
    ap.add_argument("--step", type=float, default=1.0, choices=[0.5, 1.0])
    a = ap.parse_args()
    cfg = cityconfig.load(a.config, a.step)
    b, city = cfg["bounds"], cfg["city"]
    start = a.end - datetime.timedelta(days=364)

    n = int(round((b["north"] - b["south"]) / a.step)) + 1
    m = int(round((b["east"] - b["west"]) / a.step)) + 1
    lats = [round(b["south"] + i * a.step, 4) for i in range(n)]
    lons = [round(b["west"] + j * a.step, 4) for j in range(m)]
    points = [(y, x) for y in lats for x in lons]
    base = dict(start_date=start.isoformat(), end_date=a.end.isoformat(),
                wind_speed_unit="ms", temperature_unit="celsius", timezone="GMT")

    out = pathlib.Path("data") / cfg["id"]
    cache = out / f"cache-{start}-{a.end}-{a.step}-{cityconfig.bounds_tag(cfg)}"
    cache.mkdir(parents=True, exist_ok=True)

    series, times = [], None
    batches = [points[i:i + BATCH] for i in range(0, len(points), BATCH)]
    for k, batch in enumerate(batches):
        f = cache / f"{k:03}.json"
        if not f.exists():
            res = get(dict(base, latitude=",".join(str(p[0]) for p in batch),
                           longitude=",".join(str(p[1]) for p in batch),
                           hourly="wind_speed_10m,wind_direction_10m",
                           cell_selection="nearest"))
            res = res if isinstance(res, list) else [res]
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps([r["hourly"] for r in res]))
            tmp.replace(f)
            print(f"batch {k + 1}/{len(batches)} done")
            time.sleep(len(batch) * (365 / 14) / PER_HOUR * 3600 if a.step == 0.5 else 60)
        for h in json.loads(f.read_text()):
            times = h["time"][::3]
            series.append([uv(s, d) for s, d in
                           zip(h["wind_speed_10m"][::3], h["wind_direction_10m"][::3])])

    # Layout: time, then latitude (south to north), then longitude (west to east), then u, v
    buf = array.array("b", (c for t in range(len(times)) for p in series for c in p[t]))
    (out / "wind.bin").write_bytes(buf.tobytes())
    (out / "meta.json").write_text(json.dumps(dict(
        id=cfg["id"], end=a.end.isoformat(), lats=lats, lons=lons, stepHours=3, start=times[0] + "Z",
        steps=len(times), scale=SCALE, missing=-128)))

    k = get(dict(base, latitude=city["lat"], longitude=city["lon"],
                 hourly="wind_speed_10m,wind_direction_10m,temperature_2m"))
    (out / "city.json").write_text(json.dumps(k["hourly"]))
    print(f"Done: {len(points)} points, {len(times)} time steps, "
          f"{len(buf) / 1e6:.1f} MB in {out / 'wind.bin'}")

    # Register the city so the page's city menu lists it (data/cities.json)
    idx = pathlib.Path("data") / "cities.json"
    cities = json.loads(idx.read_text()) if idx.exists() else []
    cities = [c for c in cities if c["id"] != cfg["id"]] + [dict(id=cfg["id"], name=city["name"],
              config=pathlib.Path(a.config).as_posix())]
    idx.write_text(json.dumps(sorted(cities, key=lambda c: c["name"]), indent=1))

    # The default date must have real values everywhere. Gaps are never filled in.
    day = cfg.get("defaultDate")
    if day:
        steps = [i for i, t in enumerate(times) if t.startswith(day)]
        hours = [i for i, t in enumerate(k["hourly"]["time"]) if t.startswith(day)]
        if not steps:
            print(f"Note: {day} is outside {start} to {a.end}; the page will open on the last day instead.")
            return
        miss = sum(1 for t in steps for p in series if p[t] == (-128, -128))
        nulls = sum(k["hourly"][v][i] is None for v in ("wind_speed_10m", "wind_direction_10m", "temperature_2m") for i in hours)
        if miss or nulls:
            raise SystemExit(f"STOP: {day} has {miss} missing grid values and {nulls} missing {city['name']} values. "
                             "Nothing was filled in.")
        print(f"Check passed: {day} has {len(steps) * len(series)} grid values and {len(hours)} "
              f"{city['name']} hours, none missing.")


if __name__ == "__main__":
    main()
