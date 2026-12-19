const { parseArgs } = require("./args.js");
const { renderTable } = require("./table.js");

// 명령줄 인자와 표를 받아 출력할 글자를 돌려준다.
function run(argv, table) {
  return renderTable(table, parseArgs(argv));
}

module.exports = { run };
