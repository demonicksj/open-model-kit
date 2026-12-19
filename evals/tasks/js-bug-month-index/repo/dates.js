// 날짜를 "2026-03-05" 같은 글자로 바꾼다.
function formatDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth()).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

module.exports = { formatDate };
