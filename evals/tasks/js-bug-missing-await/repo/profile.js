// 프로필을 고치고, 저장된 값을 돌려준다.
// store에는 load(id)와 save(id, value)가 있고 둘 다 Promise를 돌려준다.
async function updateProfile(store, id, changes) {
  const current = await store.load(id);
  const next = { ...current, ...changes, version: current.version + 1 };
  store.save(id, next);
  return store.load(id);
}

module.exports = { updateProfile };
