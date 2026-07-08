import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "C:/Users/kalun/Documents/jeston nano/outputs/voice_commands";
const desktopPath = "C:/Users/kalun/Desktop/AGV语音命令词协议列表_扩写版.xlsx";
const outputPath = `${outputDir}/AGV语音命令词协议列表_扩写版.xlsx`;

function hex(n) { return n.toString(16).toUpperCase().padStart(2, "0"); }
function proto(n, mode = "00") { return `AA 55 ${mode} ${hex(n)} FB`; }
function sysProto(n) { return `AA 55 ${hex(n)} 00 FB`; }
function passiveProto(n) { return proto(n, "FE"); }

const baseRows = [
  [1, "欢迎语", "欢迎语", "欢迎使用小亚", "被", sysProto(0x01), sysProto(0x01)],
  [2, "休息语", "休息语", "我去休息啦", "主", sysProto(0x02), sysProto(0x02)],
  [3, "你好小亚", "唤醒词", "我在", "主", sysProto(0x03), sysProto(0x03)],
  [4, "增大音量", "增大音量", "增大音量", "主", sysProto(0x04), sysProto(0x04)],
  [5, "减小音量", "减小音量", "减小音量", "主", sysProto(0x05), sysProto(0x05)],
  [6, "最大音量", "最大音量", "最大音量", "主", sysProto(0x06), sysProto(0x06)],
  [7, "中等音量", "中等音量", "中等音量", "主", sysProto(0x07), sysProto(0x07)],
  [8, "最小音量", "最小音量", "最小音量", "主", sysProto(0x08), sysProto(0x08)],
  [9, "开启播报", "开播报", "开启播报", "主", sysProto(0x09), sysProto(0x09)],
  [10, "关闭播报", "关播报", "关闭播报", "主", sysProto(0x0A), sysProto(0x0A)],

  [11, "小车停止", "命令词", "好的，已停止", "主", proto(0x01), proto(0x01)],
  [11, "立即停止", "命令词", "已急停", "主", proto(0x02), proto(0x02)],
  [12, "小车前进", "命令词", "好的，正在前进", "主", proto(0x04), proto(0x04)],
  [12, "向前移动", "命令词", "好的，正在前进", "主", proto(0x04), proto(0x04)],
  [13, "小车后退", "命令词", "好的，正在后退", "主", proto(0x05), proto(0x05)],
  [13, "向后移动", "命令词", "好的，正在后退", "主", proto(0x05), proto(0x05)],
  [14, "小车左转", "命令词", "好的，正在左转", "主", proto(0x06), proto(0x06)],
  [15, "小车右转", "命令词", "好的，正在右转", "主", proto(0x07), proto(0x07)],
  [16, "小车左旋", "命令词", "好的，正在左旋", "主", proto(0x08), proto(0x08)],
  [17, "小车右旋", "命令词", "好的，正在右旋", "主", proto(0x09), proto(0x09)],
  [18, "向左平移", "命令词", "好的，向左平移", "主", proto(0x3A), proto(0x3A)],
  [19, "向右平移", "命令词", "好的，向右平移", "主", proto(0x3B), proto(0x3B)],
  [20, "回到原点", "命令词", "好的，回到原点", "主", proto(0x21), proto(0x21)],

  [21, "开启跟随", "命令词", "已开启跟随", "主", proto(0x1B), proto(0x1B)],
  [21, "语音识别", "命令词", "已开启跟随", "主", proto(0x1B), proto(0x1B)],
  [22, "原地待命", "命令词", "原地待命", "主", proto(0x1C), proto(0x1C)],
  [22, "关闭跟随", "命令词", "已关闭跟随", "主", proto(0x1C), proto(0x1C)],

  [23, "机械臂回零", "命令词", "机械臂回零", "主", proto(0x20), proto(0x20)],
  [24, "机械臂向上", "命令词", "好的，向上", "主", proto(0x27), proto(0x27)],
  [25, "机械臂向下", "命令词", "好的，向下", "主", proto(0x28), proto(0x28)],
  [26, "机械臂向左", "命令词", "好的，向左", "主", proto(0x29), proto(0x29)],
  [27, "机械臂向右", "命令词", "好的，向右", "主", proto(0x2A), proto(0x2A)],
  [28, "夹爪夹紧", "命令词", "好的，已夹紧", "主", proto(0x2B), proto(0x2B)],
  [29, "夹爪松开", "命令词", "好的，已松开", "主", proto(0x2C), proto(0x2C)],
  [30, "拿给我", "命令词", "好的，拿给你", "主", proto(0x40), proto(0x40)],
  [30, "抓取给我", "命令词", "好的，拿给你", "主", proto(0x40), proto(0x40)],
  [31, "执行抓取", "命令词", "正在抓取", "主", proto(0x41), proto(0x41)],
  [31, "抓取物品", "命令词", "正在抓取", "主", proto(0x41), proto(0x41)],

  [32, "开始示教", "命令词", "开始示教", "主", proto(0x43), proto(0x43)],
  [33, "记录步骤", "命令词", "已记录步骤", "主", proto(0x44), proto(0x44)],
  [34, "保存程序", "命令词", "程序已保存", "主", proto(0x45), proto(0x45)],
  [35, "运行程序", "命令词", "开始运行程序", "主", proto(0x46), proto(0x46)],
  [36, "暂停程序", "命令词", "程序已暂停", "主", proto(0x47), proto(0x47)],
  [37, "继续程序", "命令词", "继续运行程序", "主", proto(0x48), proto(0x48)],
  [38, "下一步骤", "命令词", "执行下一步", "主", proto(0x49), proto(0x49)],
  [39, "删除步骤", "命令词", "已删除步骤", "主", proto(0x4A), proto(0x4A)],

  [40, "开启识别", "命令词", "视觉识别已开启", "主", proto(0x4B), proto(0x4B)],
  [41, "关闭识别", "命令词", "视觉识别已关闭", "主", proto(0x4C), proto(0x4C)],
  [42, "识别播报", "命令词", "开始播报识别结果", "主", proto(0x4D), proto(0x4D)],
  [42, "识别物品", "命令词", "开始播报识别结果", "主", proto(0x4D), proto(0x4D)],
  [43, "查看四周", "命令词", "正在查看四周", "主", proto(0x55), proto(0x55)],

  [44, "亮红灯", "命令词", "好的，已亮红灯", "主", proto(0x0B), proto(0x0B)],
  [45, "亮绿灯", "命令词", "好的，已亮绿灯", "主", proto(0x0C), proto(0x0C)],
  [46, "亮蓝灯", "命令词", "好的，已亮蓝灯", "主", proto(0x0D), proto(0x0D)],
  [47, "亮黄灯", "命令词", "好的，已亮黄灯", "主", proto(0x0E), proto(0x0E)],
  [48, "关闭灯光", "命令词", "好的，已关灯", "主", proto(0x0A), proto(0x0A)],

  [49, "前进一个", "负性词", "前进一个", "主", proto(0x50), proto(0x50)],
  [50, "往那边走", "负性词", "往那边走", "主", proto(0x51), proto(0x51)],
  [51, "帮我拿下", "负性词", "帮我拿下", "主", proto(0x52), proto(0x52)],
  [52, "帮我看看", "负性词", "帮我看看", "主", proto(0x53), proto(0x53)],
];

const coco = [
  [1,"bicycle","自行车"],[2,"car","汽车"],[3,"motorcycle","摩托车"],[4,"airplane","飞机"],[5,"bus","公交车"],[6,"train","火车"],[7,"truck","卡车"],[8,"boat","船"],[9,"traffic light","红绿灯"],[10,"fire hydrant","消防栓"],[11,"stop sign","停止标志"],[12,"parking meter","停车计时器"],[13,"bench","长椅"],[14,"bird","鸟"],[15,"cat","猫"],[16,"dog","狗"],[17,"horse","马"],[18,"sheep","羊"],[19,"cow","牛"],[20,"elephant","大象"],[21,"bear","熊"],[22,"zebra","斑马"],[23,"giraffe","长颈鹿"],[24,"backpack","背包"],[25,"umbrella","雨伞"],[26,"handbag","手提包"],[27,"tie","领带"],[28,"suitcase","行李箱"],[29,"frisbee","飞盘"],[30,"skis","滑雪板"],[31,"snowboard","单板滑雪板"],[32,"sports ball","球"],[33,"kite","风筝"],[34,"baseball bat","棒球棒"],[35,"baseball glove","棒球手套"],[36,"skateboard","滑板"],[37,"surfboard","冲浪板"],[38,"tennis racket","网球拍"],[39,"bottle","瓶子"],[40,"wine glass","酒杯"],[41,"cup","杯子"],[42,"fork","叉子"],[43,"knife","刀"],[44,"spoon","勺子"],[45,"bowl","碗"],[46,"banana","香蕉"],[47,"apple","苹果"],[48,"sandwich","三明治"],[49,"orange","橙子"],[50,"broccoli","西兰花"],[51,"carrot","胡萝卜"],[52,"hot dog","热狗"],[53,"pizza","披萨"],[54,"donut","甜甜圈"],[55,"cake","蛋糕"],[56,"chair","椅子"],[57,"couch","沙发"],[58,"potted plant","盆栽"],[59,"bed","床"],[60,"dining table","餐桌"],[61,"toilet","马桶"],[62,"tv","电视"],[63,"laptop","笔记本电脑"],[64,"mouse","鼠标"],[65,"remote","遥控器"],[66,"keyboard","键盘"],[67,"cell phone","手机"],[68,"microwave","微波炉"],[69,"oven","烤箱"],[70,"toaster","烤面包机"],[71,"sink","水槽"],[72,"refrigerator","冰箱"],[73,"book","书"],[74,"clock","时钟"],[75,"vase","花瓶"],[76,"scissors","剪刀"],[77,"teddy bear","玩偶"],[78,"hair drier","吹风机"],[79,"toothbrush","牙刷"],
];

const yoloRows = coco.map(([id, en, cn], idx) => [
  600 + id,
  `播报${cn}`,
  "播报语",
  `识别到${cn}`,
  "被",
  passiveProto(idx + 1),
  passiveProto(idx + 1),
]);
yoloRows.push([680, "播报无物品", "播报语", "暂未检测到物品", "被", passiveProto(0x80), passiveProto(0x80)]);

const rows = [...baseRows, ...yoloRows];
const workbook = Workbook.create();
const sheet = workbook.worksheets.add("命令词预处理");
sheet.showGridLines = false;

sheet.getRange("A1:G1").values = [["语义标签", "命令词", "功能类型", "播报语句", "播报模式", "发送协议", "接收协议"]];
sheet.getRangeByIndexes(1, 0, rows.length, 7).values = rows;

const used = sheet.getRangeByIndexes(0, 0, rows.length + 1, 7);
used.format.font = { name: "Microsoft YaHei", size: 10, color: "#111827" };
used.format.borders = { preset: "all", style: "thin", color: "#6B7280" };
used.format.verticalAlignment = "middle";
sheet.getRange("A1:G1").format = { fill: "#AFC4E4", font: { name: "Microsoft YaHei", size: 10, bold: true, color: "#000000" }, horizontalAlignment: "center" };
sheet.getRangeByIndexes(1, 0, 10, 7).format.fill = "#B8CAE6";
sheet.getRangeByIndexes(11, 0, baseRows.length - 11, 7).format.fill = "#C7E1B8";
sheet.getRangeByIndexes(1 + baseRows.length, 0, yoloRows.length, 7).format.fill = "#F8C400";
sheet.getRangeByIndexes(0, 0, rows.length + 1, 1).format.horizontalAlignment = "center";
sheet.getRangeByIndexes(0, 4, rows.length + 1, 3).format.horizontalAlignment = "center";
sheet.getRange("A:A").format.columnWidth = 10;
sheet.getRange("B:B").format.columnWidth = 18;
sheet.getRange("C:C").format.columnWidth = 12;
sheet.getRange("D:D").format.columnWidth = 22;
sheet.getRange("E:E").format.columnWidth = 10;
sheet.getRange("F:G").format.columnWidth = 22;
sheet.freezePanes.freezeRows(1);

const mapSheet = workbook.worksheets.add("YOLO被动播报映射");
mapSheet.showGridLines = false;
mapSheet.getRange("A1:E1").values = [["YOLO类别ID", "英文类别", "中文播报", "协议", "说明"]];
const mapRows = [
  ...coco.map(([id, en, cn], idx) => [id, en, cn, passiveProto(idx + 1), "Nano识别到该类别后发送此接收协议触发被动播报"]),
  [128, "no_object", "未检测到物品", passiveProto(0x80), "Nano未检测到非人物品时发送"],
];
mapSheet.getRangeByIndexes(1, 0, mapRows.length, 5).values = mapRows;
const mapUsed = mapSheet.getRangeByIndexes(0, 0, mapRows.length + 1, 5);
mapUsed.format.font = { name: "Microsoft YaHei", size: 10, color: "#111827" };
mapUsed.format.borders = { preset: "all", style: "thin", color: "#9CA3AF" };
mapSheet.getRange("A1:E1").format = { fill: "#AFC4E4", font: { bold: true } };
mapSheet.getRange("A:A").format.columnWidth = 12;
mapSheet.getRange("B:B").format.columnWidth = 20;
mapSheet.getRange("C:C").format.columnWidth = 18;
mapSheet.getRange("D:D").format.columnWidth = 22;
mapSheet.getRange("E:E").format.columnWidth = 50;
mapSheet.freezePanes.freezeRows(1);

const note = workbook.worksheets.add("项目说明");
note.showGridLines = false;
note.getRange("A1:B1").values = [["项目", "说明"]];
note.getRange("A2:B9").values = [
  ["主动命令", "识别播报命令仍使用 AA 55 00 4D FB，由语音模块发送给 Nano。"],
  ["被动播报", "YOLO品类使用 AA 55 FE xx FB。Nano检测到物品后，向语音模块发送对应接收协议，模块播报该行播报语句。"],
  ["人员过滤", "人 person 不加入播报表，也不会被识别播报读出。"],
  ["重复播报", "Nano端会对同一轮识别结果去重，最多播报前五个非人物品。"],
  ["协议范围", "FE 01 至 FE 4F 对应 COCO 除 person 外的79类，避开已有 00、FF、常规动作协议。"],
  ["导入方式", "将本表导入语音模块平台后，重新生成并下载语音模块固件。"],
  ["注意", "如果平台不接受 FE 协议段，可把映射表整体改成 FF 90 起始，Nano端同步改 BROADCAST_MODE 即可。"],
  ["更新时间", "2026-07-06"],
];
const noteUsed = note.getRange("A1:B9");
noteUsed.format.font = { name: "Microsoft YaHei", size: 10, color: "#111827" };
noteUsed.format.borders = { preset: "all", style: "thin", color: "#9CA3AF" };
note.getRange("A1:B1").format = { fill: "#AFC4E4", font: { bold: true } };
note.getRange("A:A").format.columnWidth = 16;
note.getRange("B:B").format.columnWidth = 92;
note.getRange("B:B").format.wrapText = true;

await fs.mkdir(outputDir, { recursive: true });
const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, summary: "formula error scan" });
console.log(errors.ndjson);
const preview = await workbook.render({ sheetName: "命令词预处理", range: "A1:G40", scale: 1, format: "png" });
await fs.writeFile(`${outputDir}/voice_yolo_passive_preview.png`, new Uint8Array(await preview.arrayBuffer()));
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
try { await output.save(desktopPath); } catch (err) { console.log(`desktop save failed: ${err.message}`); }
console.log(outputPath);
