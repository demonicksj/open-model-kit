const test = require("node:test");
const assert = require("node:assert");
const { formatDate } = require("../dates.js");

test("연도는 네 자리, 날짜는 두 자리로 나온다", () => {
  assert.match(formatDate(new Date(2026, 5, 9)), /^2026-\d{2}-09$/);
});
