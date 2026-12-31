#!/usr/bin/env python3
"""Prepare the extra inputs for one city (run after fetch.py).

Usage:  python3 prep.py [--config configs/lahore.json]
Writes  data/<id>/land.json     Natural Earth land (coastlines), clipped to the map box
        data/<id>/places.json   nearby towns, so inland maps are not blank
        data/<id>/obs.json      airport observations from Iowa Environmental Mesonet (if the config has a station)
        data/<id>/compare.json  model-vs-airport gap for the same hours
Data: Natural Earth (public domain); Iowa Environmental Mesonet.
"""
import argparse, datetime, json, math, pathlib, subprocess, urllib.request
import cityconfig

NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
IEM = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={icao}"
       "&data=sknt&data=drct&data=tmpc&tz=UTC&format=onlycomma&latlon=no&missing=M&trace=T"
       "&direct=no&report_type=3&report_type=4&{when}")
KT = 0.514444          # metres per second in one knot (IEM reports wind speed in knots, tmpc in deg C)
shared = pathlib.Path("data") / "_naturalearth"


def download(url):
    try:
        with urllib.request.urlopen(url, timeout=300) as r:
            return r.read()
    except Exception:  # e.g. missing certificate store on some Windows installs
        return subprocess.run(["curl", "-sSL", url], check=True, capture_output=True).stdout


def natural_earth(name):                           # downloaded once, shared by every city
    f = shared / name
    if not f.exists():
        shared.mkdir(parents=True, exist_ok=True)
        f.write_bytes(download(NE + name))
    return json.loads(f.read_bytes())


def clip(ring, box):
    """Sutherland-Hodgman clip of a closed ring to a rectangle."""
    x0, y0, x1, y1 = box
    edges = [(lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
             (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
             (lambda p: p[1] >= y0, lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0)),
             (lambda p: p[1] <= y1, lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1))]
    for inside, cut in edges:
        out, prev = [], ring[-1] if ring else None
        for cur in ring:
            if inside(cur):
                if not inside(prev):
                    out.append(cut(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cut(prev, cur))
            prev = cur
        ring = out
        if not ring:
            break
    return ring


def land(cfg, out):
    b = cfg["bounds"]
    box = (b["west"] - 0.5, b["south"] - 0.5, b["east"] + 0.5, b["north"] + 0.5)
    rings = []
    for f in natural_earth("ne_10m_land.geojson")["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring = poly[0]                                 # outer ring only
            lons = [p[0] for p in ring]; lats = [p[1] for p in ring]
            if max(lons) < box[0] or min(lons) > box[2] or max(lats) < box[1] or min(lats) > box[3]:
                continue
            c = [[round(x, 3), round(y, 3)] for x, y in clip([tuple(p) for p in ring], box)]
            if len(c) > 2:
                rings.append(c)
    (out / "land.json").write_text(json.dumps(rings, separators=(",", ":")))
    print(f"land.json: {len(rings)} rings, {sum(map(len, rings))} points")


def places(cfg, out):
    b, keep = cfg["bounds"], []
    marked = [cfg["city"]] + ([cfg["reference"]] if cfg.get("reference") else [])
    for f in natural_earth("ne_10m_populated_places_simple.geojson")["features"]:
        lon, lat = f["geometry"]["coordinates"]
        if not (b["west"] <= lon <= b["east"] and b["south"] <= lat <= b["north"]):
            continue
        if any(abs(lat - m["lat"]) < 0.25 and abs(lon - m["lon"]) < 0.25 for m in marked):
            continue                                       # already drawn as the city or reference place
        keep.append((f["properties"].get("pop_max") or 0, f["properties"]["name"], round(lat, 3), round(lon, 3)))
    keep = sorted(keep, reverse=True)[:14]
    (out / "places.json").write_text(json.dumps([dict(name=n, lat=la, lon=lo) for _, n, la, lo in keep]))
    print(f"places.json: {len(keep)} places")


def obs(cfg, meta, k, out):
    st = cfg["station"]["icao"]
    start = datetime.datetime.fromisoformat(meta["start"][:-1])
    end = start + datetime.timedelta(hours=len(k["time"]))
    a, b = start - datetime.timedelta(hours=1), end + datetime.timedelta(hours=1)
    when = f"year1={a.year}&month1={a.month}&day1={a.day}&year2={b.year}&month2={b.month}&day2={b.day}"
    rows = download(IEM.format(icao=st, when=when)).decode().strip().splitlines()[1:]
    recs = []
    for r in rows:
        _, t, sk, dr, tc = r.split(",")
        recs.append((datetime.datetime.strptime(t, "%Y-%m-%d %H:%M"),
                     None if sk == "M" else float(sk) * KT,
                     None if dr == "M" else float(dr),
                     None if tc == "M" else float(tc)))
    recs.sort()
    if not recs:
        print(f"No observations returned for {st}; skipping the airport comparison.")
        return None
    spd, dirn, tmp, j = [], [], [], 0
    for h in range(len(k["time"])):                    # nearest report within 30 min of each model hour
        t = start + datetime.timedelta(hours=h)
        while j + 1 < len(recs) and abs((recs[j + 1][0] - t).total_seconds()) <= abs((recs[j][0] - t).total_seconds()):
            j += 1
        r = recs[j] if abs((recs[j][0] - t).total_seconds()) <= 1800 else (None,) * 4
        spd.append(None if r[1] is None else round(r[1], 2))
        dirn.append(r[2]); tmp.append(r[3])
    (out / "obs.json").write_text(json.dumps(dict(time=k["time"], wind_speed=spd, wind_direction=dirn,
                                                  temperature=tmp), separators=(",", ":")))
    print(f"obs.json ({st}): {len(recs)} reports, {sum(s is not None for s in spd)} of {len(spd)} hours matched")
    return spd, dirn, tmp


def compare(k, spd, dirn, tmp, out):
    def uv(s, d):
        r = math.radians(d); return -s * math.sin(r), -s * math.cos(r)
    ds, ae, du2, dd, dt, n_w = [], [], [], [], [], 0
    for i in range(len(k["time"])):
        ms, md, mt = k["wind_speed_10m"][i], k["wind_direction_10m"][i], k["temperature_2m"][i]
        os_, od, ot = spd[i], dirn[i], tmp[i]
        if None not in (ms, md, os_, od):
            n_w += 1
            ds.append(ms - os_); ae.append(abs(ms - os_))
            a, b = uv(ms, md), uv(os_, od)
            du2.append((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)
            if ms >= 2 and os_ >= 2:                   # direction is meaningless in near-calm air
                dd.append((md - od + 180) % 360 - 180)
        if None not in (mt, ot):
            dt.append(mt - ot)
    if not ds or not dt or not dd:
        print("Too few matching hours for a comparison; skipping.")
        return
    mean = lambda x: sum(x) / len(x)
    res = dict(hours_wind=n_w, hours_temp=len(dt),
               speed_bias_ms=round(mean(ds), 2), speed_mae_ms=round(mean(ae), 2),
               vector_rmse_ms=round(math.sqrt(mean(du2)), 2),
               direction_hours=len(dd), direction_mean_abs_deg=round(mean([abs(x) for x in dd])),
               direction_bias_deg=round(mean(dd)),
               temp_bias_c=round(mean(dt), 2), temp_mae_c=round(mean([abs(x) for x in dt]), 2))
    (out / "compare.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    a = ap.parse_args()
    cfg = cityconfig.load(a.config)
    out = pathlib.Path("data") / cfg["id"]
    meta = json.loads((out / "meta.json").read_text())
    k = json.loads((out / "city.json").read_text())
    for stale in ("obs.json", "compare.json"):         # never leave another run's numbers behind
        (out / stale).unlink(missing_ok=True)
    land(cfg, out)
    places(cfg, out)
    if cfg.get("station"):
        got = obs(cfg, meta, k, out)
        if got:
            compare(k, *got, out)
