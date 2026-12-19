const { formatRow } = require("./row.js");

// table은 { columns: [...], rows: [[...], ...] } 모양이다.
function renderTable(table, options) {
  const lines = [];
  if (options.header) lines.push(formatRow(table.columns));
  for (const row of table.rows) lines.push(formatRow(row));
  return lines.join("\n");
}

module.exports = { renderTable };
