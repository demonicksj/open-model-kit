const test = require("node:test");
const assert = require("node:assert");
const { formatDate } = require("../dates.js");

test("1월", () => {
  assert.strictEqual(formatDate(new Date(2026, 0, 15)), "2026-01-15");
});

test("12월 마지막 날", () => {
  assert.strictEqual(formatDate(new Date(2026, 11, 31)), "2026-12-31");
});

test("한 자리 달과 날짜", () => {
  assert.strictEqual(formatDate(new Date(2026, 2, 5)), "2026-03-05");
});

test("두 자리 달", () => {
  assert.strictEqual(formatDate(new Date(2025, 9, 10)), "2025-10-10");
});
