import assert from "node:assert/strict";
import test from "node:test";
import { daysInMonth, moveDate, moveMonth, updateUtc, utcParts } from "../src/datetime.ts";

test("UTC selection is independent of the computer's timezone", () => {
  const previous = process.env.TZ;
  try {
    for (const zone of ["UTC", "Asia/Seoul", "America/Los_Angeles"]) {
      process.env.TZ = zone;
      assert.deepEqual(utcParts("2026-05-14T00:30:05Z"), {
        date: "2026-05-14", hour: "00", minute: "30", second: "05", fraction: "",
      });
      assert.equal(updateUtc("2026-05-14T00:30:05Z", { date: "2028-02-29", hour: "23" }), "2028-02-29T23:30:05Z");
    }
  } finally {
    if (previous === undefined) delete process.env.TZ;
    else process.env.TZ = previous;
  }
});

test("imported offsets display the same instant in UTC, including the previous day", () => {
  assert.deepEqual(utcParts("2026-01-01T03:30:09+09:00"), {
    date: "2025-12-31", hour: "18", minute: "30", second: "09", fraction: "",
  });
  assert.equal(updateUtc("2026-01-01T03:30:09+09:00", { minute: "45" }), "2025-12-31T18:45:09Z");
});

test("leap days, month ends and year rollover", () => {
  assert.equal(daysInMonth(2028, 1), 29);
  assert.equal(daysInMonth(2100, 1), 28);
  assert.equal(moveDate("2028-02-28", 1), "2028-02-29");
  assert.equal(moveDate("2028-02-29", 1), "2028-03-01");
  assert.equal(moveMonth("2028-01-31", 1), "2028-02-29");
  assert.equal(moveMonth("2028-02-29", 12), "2029-02-28");
  assert.equal(moveMonth("2026-01-31", -1), "2025-12-31");
});

test("invalid or timezone-less imported values are not silently normalized", () => {
  for (const value of [undefined, "", "2026-02-30T00:00:00Z", "2026-05-14T24:00:00Z", "2026-05-14T00:00:00", "invalid"]) {
    assert.equal(utcParts(value), null);
  }
});

test("selecting a date on an empty field starts at UTC midnight", () => {
  assert.equal(updateUtc(undefined, { date: "2028-02-29" }), "2028-02-29T00:00:00Z");
});

test("date changes preserve imported fractional precision", () => {
  assert.equal(updateUtc("2026-05-14T12:34:56.123456Z", { date: "2026-05-15" }), "2026-05-15T12:34:56.123456Z");
  assert.equal(updateUtc("2026-05-14T12:34:56.123456Z", { second: "01" }), "2026-05-14T12:34:01Z");
});
