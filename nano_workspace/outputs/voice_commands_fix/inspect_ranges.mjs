import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";
const input = await FileBlob.load("C:/Users/kalun/Desktop/AGV语音命令词协议列表_YOLO被动播报版.xlsx");
const wb = await SpreadsheetFile.importXlsx(input);
for (const [sheet, range] of [["命令词预处理","A55:G141"],["YOLO被动播报映射","A1:E81"]]) {
  const out = await wb.inspect({kind:"region", sheetId:sheet, range, maxChars:16000});
  console.log("====", sheet, range);
  console.log(out.ndjson);
}
