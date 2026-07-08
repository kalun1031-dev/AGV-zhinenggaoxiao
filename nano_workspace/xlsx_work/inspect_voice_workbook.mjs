import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const inputPath = "C:/Users/kalun/Desktop/命令词播报词协议列表V3_中文模板.xlsx";
const input = await FileBlob.load(inputPath);
const workbook = await SpreadsheetFile.importXlsx(input);

console.log((await workbook.inspect({
  kind: "workbook,sheet,table",
  maxChars: 5000,
  tableMaxRows: 8,
  tableMaxCols: 8,
})).ndjson);

for (const name of ["Sheet1", "命令词播报词协议列表V3_中文模板"]) {
  try {
    console.log("SHEET", name);
    console.log((await workbook.inspect({
      kind: "region",
      sheetId: name,
      range: "A1:G130",
      maxChars: 10000,
      tableMaxRows: 130,
      tableMaxCols: 8,
      tableMaxCellChars: 100,
    })).ndjson);
    break;
  } catch (err) {
    // Try the next likely sheet name.
  }
}
