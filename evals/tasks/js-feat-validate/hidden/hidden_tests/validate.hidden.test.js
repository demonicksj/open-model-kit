const test = require("node:test");
const assert = require("node:assert");
const { validate } = require("../validate.js");

test("길이가 딱 맞으면 통과", () => {
  assert.deepStrictEqual(validate({ name: "1234567890" }, { name: { maxLength: 10 } }), []);
  assert.deepStrictEqual(validate({ name: "짧다" }, { name: { maxLength: 10 } }), []);
});

test("한 글자라도 넘으면 오류 하나", () => {
  const errors = validate({ name: "12345678901" }, { name: { maxLength: 10 } });
  assert.strictEqual(errors.length, 1);
  assert.ok(errors[0].startsWith("name: "), errors[0]);
  assert.ok(errors[0].includes("10자"), errors[0]);
});

test("칸 이름과 숫자가 문구에 들어간다", () => {
  const errors = validate({ title: "가나다라" }, { title: { maxLength: 3 } });
  assert.strictEqual(errors.length, 1);
  assert.ok(errors[0].startsWith("title: "), errors[0]);
  assert.ok(errors[0].includes("3자"), errors[0]);
});

test("다른 규칙과 함께 쓴다", () => {
  const schema = { name: { required: true, minLength: 2, maxLength: 5 } };
  assert.deepStrictEqual(validate({ name: "김하나" }, schema), []);
  assert.deepStrictEqual(validate({ name: "김" }, schema), ["name: 2자 이상이어야 합니다"]);
  assert.strictEqual(validate({ name: "김하나둘셋넷" }, schema).length, 1);
});

test("기존 규칙은 그대로", () => {
  assert.deepStrictEqual(validate({ name: "" }, { name: { required: true } }), ["name: 값이 필요합니다"]);
  assert.throws(() => validate({ name: "x" }, { name: { pattern: "a" } }), /모르는 규칙/);
});
