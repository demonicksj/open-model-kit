// 한 줄의 칸들을 글자로 잇는다.
function formatRow(cells) {
  return cells.map(String).join(",");
}

module.exports = { formatRow };
