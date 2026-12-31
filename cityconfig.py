"""Load and validate a city config (shared by fetch.py and prep.py)."""
import datetime, hashlib, json, pathlib, re

MAX_POINTS = 400        # keeps a build inside the free API limits
MAX_ABS_LAT = 66.0      # beyond this a degree of longitude is under 45 km: grid and flat map break down


def fail(msg):
    raise SystemExit(f"Config error: {msg}")


def _num(d, key, lo, hi, what):
    v = d.get(key) if isinstance(d, dict) else None
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        fail(f"{what} must be a number")
    if not lo <= v <= hi:
        fail(f"{what} = {v} is outside {lo} to {hi}")
    return float(v)


def load(path, step=1.0):
    p = pathlib.Path(path)
    if not p.exists():
        fail(f"{p} not found")
    try:
        cfg = json.loads(p.read_text(encoding="utf8"))
    except ValueError as e:
        fail(f"{p} is not valid JSON ({e})")
    for k in ("id", "city", "bounds", "timezone"):
        if k not in cfg:
            fail(f'"{k}" is missing')
    if not re.fullmatch(r"[a-z0-9_-]+", str(cfg["id"])):
        fail('"id" may only use a-z, 0-9, "-" and "_"')
    c = cfg["city"]
    if not c.get("name"):
        fail("city.name is missing")
    c["lat"] = _num(c, "lat", -90, 90, "city.lat"); c["lon"] = _num(c, "lon", -180, 180, "city.lon")
    b = cfg["bounds"]
    s, n = _num(b, "south", -90, 90, "bounds.south"), _num(b, "north", -90, 90, "bounds.north")
    w, e = _num(b, "west", -180, 180, "bounds.west"), _num(b, "east", -180, 180, "bounds.east")
    if w >= e:
        fail("bounds.west must be smaller than bounds.east. Areas that cross the date line "
             "(180° longitude) are not supported")
    if s >= n:
        fail("bounds.south must be smaller than bounds.north")
    if max(abs(s), abs(n)) > MAX_ABS_LAT:
        fail(f"bounds reach {max(abs(s), abs(n))}° latitude. Areas beyond ±{MAX_ABS_LAT:g}° (near the poles) "
             "are not supported")
    if n - s < 2 or e - w < 2:
        fail("bounds must span at least 2° each way")
    for what, span in (("latitude", n - s), ("longitude", e - w)):
        if abs(span / step - round(span / step)) > 1e-6:
            fail(f"the {what} span ({span}°) must be a multiple of the grid step ({step}°)")
    points = (round((n - s) / step) + 1) * (round((e - w) / step) + 1)
    if points > MAX_POINTS:
        fail(f"{points} grid points is more than the limit of {MAX_POINTS}; make the bounds smaller")
    inside = lambda q: s <= q["lat"] <= n and w <= q["lon"] <= e
    if not inside(c):
        fail("the city is outside the map bounds")
    r = cfg.get("reference")
    if r:
        if not r.get("name"):
            fail("reference.name is missing")
        r["lat"] = _num(r, "lat", -90, 90, "reference.lat"); r["lon"] = _num(r, "lon", -180, 180, "reference.lon")
        r.setdefault("radiusKm", 150)
        if not inside(r):
            fail("the reference place is outside the map bounds")
    try:
        import zoneinfo
        zoneinfo.ZoneInfo(cfg["timezone"])
    except ImportError:
        pass                     # no zoneinfo: the browser checks the zone name instead
    except Exception:
        fail(f'timezone "{cfg["timezone"]}" is not a valid IANA name (e.g. "Asia/Karachi")')
    if "defaultDate" in cfg:
        try:
            datetime.date.fromisoformat(cfg["defaultDate"])
        except ValueError:
            fail("defaultDate must look like 2026-12-29")
    cfg["bounds"] = dict(south=s, north=n, west=w, east=e)
    return cfg


def bounds_tag(cfg):
    b = cfg["bounds"]
    return hashlib.md5(json.dumps(b, sort_keys=True).encode()).hexdigest()[:6]
