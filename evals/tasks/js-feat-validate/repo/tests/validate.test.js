const test = require("node:test");
const assert = require("node:assert");
const { validate } = require("../validate.js");

test("문제가 없으면 빈 목록", () => {
  assert.deepStrictEqual(validate({ name: "김하나" }, { name: { required: true, minLength: 2 } }), []);
});

test("빈 값과 짧은 값", () => {
  assert.deepStrictEqual(validate({ name: "" }, { name: { required: true } }), ["name: 값이 필요합니다"]);
  assert.deepStrictEqual(validate({ name: "김" }, { name: { minLength: 2 } }), ["name: 2자 이상이어야 합니다"]);
});
