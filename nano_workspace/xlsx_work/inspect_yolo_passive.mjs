import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";
const file = await FileBlob.load("C:/Users/kalun/Desktop/AGV语音命令词协议列表_YOLO被动播报版.xlsx");
const wb = await SpreadsheetFile.importXlsx(file);
const table = await wb.inspect({ kind: "table", sheetId: "YOLO被动播报映射", range: "A78:E81", include: "values", tableMaxRows: 5, tableMaxCols: 5, maxChars: 1200 });
console.log(table.ndjson);
