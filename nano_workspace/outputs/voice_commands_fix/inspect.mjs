import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";
const input = await FileBlob.load("C:/Users/kalun/Desktop/AGV语音命令词协议列表_YOLO被动播报版.xlsx");
const wb = await SpreadsheetFile.importXlsx(input);
const overview = await wb.inspect({kind:"workbook,sheet,table", maxChars:6000, tableMaxRows:8, tableMaxCols:8, tableMaxCellChars:80});
console.log(overview.ndjson);
const sheets = await wb.inspect({kind:"sheet", include:"id,name"});
console.log(sheets.ndjson);
