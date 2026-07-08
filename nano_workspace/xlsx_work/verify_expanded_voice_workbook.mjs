import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const inputPath = "C:/Users/kalun/Documents/jeston nano/outputs/voice_commands/AGV语音命令词协议列表_扩写版.xlsx";
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(inputPath));

console.log((await workbook.inspect({
  kind: "region",
  sheetId: "命令词预处理",
  range: "A1:G80",
  maxChars: 8000,
  tableMaxRows: 20,
  tableMaxCols: 7,
})).ndjson);

console.log((await workbook.inspect({
  kind: "match",
  searchTerm: "A5 FA",
  options: { maxResults: 20 },
})).ndjson);

console.log((await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
})).ndjson);
