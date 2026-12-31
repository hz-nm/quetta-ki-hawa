// Run: node tests/test_time.js   (tests the time functions taken straight from index.html)
const fs = require("fs"), assert = require("assert");
const html = fs.readFileSync(__dirname + "/../index.html", "utf8");
const a = html.indexOf("let dtf;"), b = html.indexOf("const stepMsAt");
const HR = 3600e3, DAY = 86400e3, pad = n => String(n).padStart(2, "0");
const make = tz => new Function("HR", "DAY", "pad", "tz",
  `${html.slice(a, b)}
   dtf = new Intl.DateTimeFormat("en-US", {timeZone: tz, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric"});
   return {offsetMs, pk, localToUtc, localDayNum};`)(HR, DAY, pad, tz);
const off = (tz, iso) => make(tz).offsetMs(Date.parse(iso)) / 60000;

assert.equal(off("Asia/Karachi", "2026-07-01T00:00Z"), 300);            // UTC+5, no daylight saving
assert.equal(off("Asia/Kolkata", "2026-07-01T00:00Z"), 330);            // half-hour zone
assert.equal(off("Asia/Kathmandu", "2026-07-01T00:00Z"), 345);          // 45-minute zone
assert.equal(off("America/New_York", "2026-03-08T06:59Z"), -300);       // just before spring forward
assert.equal(off("America/New_York", "2026-03-08T07:00Z"), -240);       // just after
assert.equal(off("Europe/London", "2026-07-01T00:00Z"), 60);            // summer time
assert.equal(off("Australia/Lord_Howe", "2026-01-01T00:00Z"), 660);     // 30-minute daylight saving shift
assert.equal(off("Australia/Lord_Howe", "2026-07-01T00:00Z"), 630);

// local time -> UTC -> local time must give the same wall clock, including either side of a clock change
for (const [tz, y, m, d, h] of [["America/New_York", 2026, 2, 8, 12], ["America/New_York", 2026, 10, 1, 9],
                                 ["Asia/Kolkata", 2026, 5, 15, 17], ["Europe/London", 2026, 9, 25, 8]]) {
  const t = make(tz), p = t.pk(t.localToUtc(y, m, d, h));
  assert.deepEqual([p.y, p.m, p.d, p.h], [y, m, d, h], `${tz} ${y}-${m + 1}-${d} ${h}h`);
}
// a local calendar day is 23 hours long on the spring-forward date in New York
const ny = make("America/New_York"), s = ny.localToUtc(2026, 2, 8, 0), e = ny.localToUtc(2026, 2, 9, 0);
assert.equal((e - s) / HR, 23);
console.log("time tests passed");
