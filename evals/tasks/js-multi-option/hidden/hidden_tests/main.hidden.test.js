const test = require("node:test");
const assert = require("node:assert");
const { run } = require("../main.js");

const TABLE = { columns: ["이름", "수량"], rows: [["펜", 3], ["공책", 12]] };

test("준 글자로 나눈다", () => {
  assert.strictEqual(run(["--separator=;"], TABLE), "이름;수량\n펜;3\n공책;12");
});

test("머리줄 빼기와 함께 쓴다", () => {
  assert.strictEqual(run(["--separator=|", "--no-header"], TABLE), "펜|3\n공책|12");
  assert.strictEqual(run(["--no-header", "--separator=|"], TABLE), "펜|3\n공책|12");
});

test("두 글자 이상도 된다", () => {
  assert.strictEqual(run(["--separator= / "], TABLE), "이름 / 수량\n펜 / 3\n공책 / 12");
});

test("주지 않으면 쉼표", () => {
  assert.strictEqual(run([], TABLE), "이름,수량\n펜,3\n공책,12");
  assert.strictEqual(run(["--no-header"], TABLE), "펜,3\n공책,12");
});

test("모르는 옵션은 여전히 오류", () => {
  assert.throws(() => run(["--color"], TABLE), /모르는 옵션/);
});
