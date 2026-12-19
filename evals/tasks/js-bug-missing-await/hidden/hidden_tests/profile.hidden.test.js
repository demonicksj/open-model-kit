const test = require("node:test");
const assert = require("node:assert");
const { updateProfile } = require("../profile.js");

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function slowStore(data, failure) {
  return {
    async load(id) {
      await wait(1);
      return { ...data[id] };
    },
    async save(id, value) {
      await wait(20);
      if (failure) throw failure;
      data[id] = value;
    },
  };
}

test("저장이 느려도 저장된 뒤의 값을 돌려준다", async () => {
  const data = { u1: { name: "김하나", city: "서울", version: 1 } };
  const result = await updateProfile(slowStore(data), "u1", { name: "김둘" });
  assert.deepStrictEqual(result, { name: "김둘", city: "서울", version: 2 });
  assert.deepStrictEqual(data.u1, { name: "김둘", city: "서울", version: 2 });
});

test("이어서 두 번 고치면 버전이 두 번 올라간다", async () => {
  const data = { u1: { name: "김하나", version: 1 } };
  const store = slowStore(data);
  await updateProfile(store, "u1", { name: "김둘" });
  const result = await updateProfile(store, "u1", { name: "김셋" });
  assert.deepStrictEqual(result, { name: "김셋", version: 3 });
});

test("저장이 실패하면 부른 쪽이 오류를 받는다", async () => {
  const data = { u1: { name: "김하나", version: 1 } };
  const store = slowStore(data, new Error("디스크가 가득 찼습니다"));
  await assert.rejects(() => updateProfile(store, "u1", { name: "김둘" }), /디스크가 가득 찼습니다/);
  assert.deepStrictEqual(data.u1, { name: "김하나", version: 1 });
});
