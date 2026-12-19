// 명령줄 인자를 옵션으로 바꾼다.
function parseArgs(argv) {
  const options = { header: true };
  for (const arg of argv) {
    if (arg === "--no-header") options.header = false;
    else throw new Error(`모르는 옵션: ${arg}`);
  }
  return options;
}

module.exports = { parseArgs };
