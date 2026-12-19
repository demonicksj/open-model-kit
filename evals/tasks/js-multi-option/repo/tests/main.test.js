const test = require("node:test");
const assert = require("node:assert");
const { run } = require("../main.js");

const TABLE = { columns: ["이름", "수량"], rows: [["펜", 3], ["공책", 12]] };

test("쉼표로 나눈 표", () => {
  assert.strictEqual(run([], TABLE), "이름,수량\n펜,3\n공책,12");
});

test("머리줄 빼기", () => {
  assert.strictEqual(run(["--no-header"], TABLE), "펜,3\n공책,12");
});
