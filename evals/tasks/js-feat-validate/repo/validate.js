// 규칙은 (칸 이름, 값, 규칙에 준 값)을 받아 오류 문구나 null을 돌려준다.
const rules = {
  required: (field, value) => (value === undefined || value === "" ? `${field}: 값이 필요합니다` : null),
  minLength: (field, value, n) => (String(value).length < n ? `${field}: ${n}자 이상이어야 합니다` : null),
};

// schema 예: { name: { required: true, minLength: 2 } }
// 오류 문구의 목록을 돌려준다. 문제가 없으면 빈 목록이다.
function validate(input, schema) {
  const errors = [];
  for (const [field, spec] of Object.entries(schema)) {
    for (const [name, arg] of Object.entries(spec)) {
      const rule = rules[name];
      if (!rule) throw new Error(`모르는 규칙: ${name}`);
      const message = rule(field, input[field], arg);
      if (message) errors.push(message);
    }
  }
  return errors;
}

module.exports = { validate };
