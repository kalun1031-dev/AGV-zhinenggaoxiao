import fs from "node:fs/promises";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const inputPath = "C:/Users/kalun/Desktop/AGV语音命令词协议列表_YOLO被动播报版.xlsx";
const outputDir = "C:/Users/kalun/Documents/jeston nano/outputs/voice_commands_fix";
const desktopOutput = "C:/Users/kalun/Desktop/AGV语音命令词协议列表_TTS修正版.xlsx";
const outputPath = `${outputDir}/AGV语音命令词协议列表_TTS修正版.xlsx`;

const items = [
  [1,"自行车"],[2,"汽车"],[3,"摩托车"],[4,"飞机"],[5,"公交车"],[6,"火车"],[7,"卡车"],[8,"船"],[9,"红绿灯"],[10,"消防栓"],
  [11,"停止标志"],[12,"停车计时器"],[13,"长椅"],[14,"鸟"],[15,"猫"],[16,"狗"],[17,"马"],[18,"羊"],[19,"牛"],[20,"大象"],
  [21,"熊"],[22,"斑马"],[23,"长颈鹿"],[24,"背包"],[25,"雨伞"],[26,"手提包"],[27,"领带"],[28,"行李箱"],[29,"飞盘"],[30,"滑雪板"],
  [31,"滑雪单板"],[32,"球"],[33,"风筝"],[34,"棒球棒"],[35,"棒球手套"],[36,"滑板"],[37,"冲浪板"],[38,"网球拍"],[39,"瓶子"],[40,"酒杯"],
  [41,"杯子"],[42,"叉子"],[43,"刀具"],[44,"勺子"],[45,"碗"],[46,"香蕉"],[47,"苹果"],[48,"三明治"],[49,"橙子"],[50,"西兰花"],
  [51,"胡萝卜"],[52,"热狗"],[53,"披萨"],[54,"甜甜圈"],[55,"蛋糕"],[56,"椅子"],[57,"沙发"],[58,"盆栽"],[59,"床"],[60,"餐桌"],
  [61,"马桶"],[62,"电视"],[63,"电脑"],[64,"鼠标"],[65,"遥控器"],[66,"键盘"],[67,"手机"],[68,"微波炉"],[69,"烤箱"],[70,"面包机"],
  [71,"水槽"],[72,"冰箱"],[73,"书本"],[74,"时钟"],[75,"花瓶"],[76,"剪刀"],[77,"玩偶"],[78,"吹风机"],[79,"牙刷"],
];
const english = [
  "bicycle","car","motorcycle","airplane","bus","train","truck","boat","traffic light","fire hydrant","stop sign","parking meter","bench","bird","cat","dog","horse","sheep","cow","elephant","bear","zebra","giraffe","backpack","umbrella","handbag","tie","suitcase","frisbee","skis","snowboard","sports ball","kite","baseball bat","baseball glove","skateboard","surfboard","tennis racket","bottle","wine glass","cup","fork","knife","spoon","bowl","banana","apple","sandwich","orange","broccoli","carrot","hot dog","pizza","donut","cake","chair","couch","potted plant","bed","dining table","toilet","tv","laptop","mouse","remote","keyboard","cell phone","microwave","oven","toaster","sink","refrigerator","book","clock","vase","scissors","teddy bear","hair drier","toothbrush"
];
function hex2(n){ return n.toString(16).toUpperCase().padStart(2,"0"); }
function frame(id){ return `AA 55 FE ${hex2(id)} FB`; }

await fs.mkdir(outputDir, {recursive:true});
const input = await FileBlob.load(inputPath);
const wb = await SpreadsheetFile.importXlsx(input);
const main = wb.worksheets.getItem("命令词预处理");
const map = wb.worksheets.getItem("YOLO被动播报映射");
const note = wb.worksheets.getItem("项目说明");

const passiveRows = items.map(([id, cn], idx) => {
  const text = `识别到${cn}`;
  const proto = frame(id);
  return [600 + id, text, "命令词", text, "被", proto, proto];
});
passiveRows.push([680, "没有物品", "命令词", "没有识别到物品", "被", frame(0x80), frame(0x80)]);
main.getRange(`A62:G${61 + passiveRows.length}`).values = passiveRows;

const mapRows = [["YOLO类别ID","英文类别","中文播报","协议","说明"]];
items.forEach(([id, cn], i) => mapRows.push([id, english[i], `识别到${cn}`, frame(id), "开启识别后由Nano发送此接收协议触发被动播报"]));
mapRows.push([128, "no_object", "没有识别到物品", frame(0x80), "开启识别后未检测到非人物体时播报"]);
map.getRange(`A1:E${mapRows.length}`).values = mapRows;

note.getRange("A1:B9").values = [
  ["说明项", "内容"],
  ["修正原因", "平台模板中被动播报仍使用功能类型为命令词，播报模式为被。本版已按模板修正。"],
  ["识别开关", "只有说开启识别后，Nano才会发送物品被动播报协议。"],
  ["关闭识别", "说关闭识别后，识别播报不再发送物品播报协议。"],
  ["排除对象", "人不参与物品播报。"],
  ["协议范围", "物品使用AA 55 FE 01 FB到AA 55 FE 4F FB，无物品使用AA 55 FE 80 FB。"],
  ["TTS兼容", "播报语句均为纯中文短句，避免英文、空格和过长句。"],
  ["导入建议", "请优先导入本修正版表格重新生成语音模块固件。"],
  ["文件版本", "TTS修正版"],
];

const scan = await wb.inspect({kind:"match", searchTerm:"[A-Za-z]", options:{useRegex:true, maxResults:200}, maxChars:4000});
console.log(scan.ndjson);
const check = await wb.inspect({kind:"region", sheetId:"命令词预处理", range:"A62:G141", maxChars:8000});
console.log(check.ndjson);
const preview = await wb.render({sheetName:"命令词预处理", range:"A1:G80", scale:1, format:"png"});
await fs.writeFile(`${outputDir}/preview_tts_fix.png`, new Uint8Array(await preview.arrayBuffer()));
const out = await SpreadsheetFile.exportXlsx(wb);
await out.save(outputPath);
await out.save(desktopOutput);
console.log(JSON.stringify({outputPath, desktopOutput}, null, 2));
