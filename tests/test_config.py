"""Run: python3 tests/test_config.py   (checks that bad configs are rejected with a clear message)"""
import copy, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import cityconfig

BASE = json.loads((pathlib.Path(__file__).resolve().parent.parent / "config.json").read_text())


def load(**changes):
    cfg = copy.deepcopy(BASE)
    for k, v in changes.items():
        if isinstance(v, dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cfg, f)
    return cityconfig.load(f.name)


def rejects(test, text, **changes):
    with test.assertRaises(SystemExit) as cm:
        load(**changes)
    test.assertIn(text, str(cm.exception))


class Config(unittest.TestCase):
    def test_both_shipped_configs_are_valid(self):
        for p in ("config.json", "configs/lahore.json"):
            cityconfig.load(str(pathlib.Path(__file__).resolve().parent.parent / p))

    def test_date_line(self):
        rejects(self, "date line", bounds=dict(west=170, east=-170))
        rejects(self, "date line", bounds=dict(west=71, east=63))

    def test_poles(self):
        rejects(self, "near the poles", bounds=dict(south=60, north=70), city=dict(lat=65, lon=67))
        rejects(self, "near the poles", bounds=dict(south=-80, north=-70), city=dict(lat=-75, lon=67))

    def test_city_outside(self):
        rejects(self, "city is outside", city=dict(lat=40))

    def test_reference_outside(self):
        rejects(self, "reference place is outside", reference=dict(lat=40))

    def test_too_big_or_too_small(self):
        rejects(self, "more than the limit", bounds=dict(south=0, north=30, west=60, east=90))
        rejects(self, "at least 2", bounds=dict(south=24, north=25))

    def test_bad_timezone(self):
        try:
            import zoneinfo; zoneinfo.ZoneInfo("Asia/Karachi")
        except Exception:
            self.skipTest("no tz database in this Python")
        rejects(self, "not a valid IANA", timezone="Mars/Olympus")

    def test_bad_values(self):
        rejects(self, "must be a number", city=dict(lat="north"))
        rejects(self, "outside -90 to 90", city=dict(lat=95))
        rejects(self, "defaultDate", defaultDate="29/12/2026")

    def test_grid_alignment(self):
        rejects(self, "multiple of the grid step", bounds=dict(south=23, north=30.5))


if __name__ == "__main__":
    unittest.main()
