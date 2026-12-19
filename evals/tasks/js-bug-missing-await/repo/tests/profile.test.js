const test = require("node:test");
const assert = require("node:assert");
const { updateProfile } = require("../profile.js");

function memoryStore(data) {
  return {
    async load(id) {
      return { ...data[id] };
    },
    async save(id, value) {
      data[id] = value;
    },
  };
}

test("바꾼 값과 올라간 버전을 돌려준다", async () => {
  const store = memoryStore({ u1: { name: "김하나", version: 1 } });
  assert.deepStrictEqual(await updateProfile(store, "u1", { name: "김둘" }), { name: "김둘", version: 2 });
});
