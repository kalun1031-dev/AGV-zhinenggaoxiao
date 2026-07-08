import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "C:/Users/kalun/Documents/jeston nano/outputs/voice_commands";
const outputPath = `${outputDir}/AGV语音命令词协议列表_扩写版.xlsx`;

const workbook = Workbook.create();
const sheet = workbook.worksheets.add("命令词预处理");

function hex(n) {
  return n.toString(16).toUpperCase().padStart(2, "0");
}

function proto(n, mode = "00") {
  return `AA 55 ${mode} ${hex(n)} FB`;
}

function sysProto(n) {
  return `AA 55 ${hex(n)} 00 FB`;
}

const rows = [
  [1, "欢迎语", "欢迎语", "欢迎使用小亚", "被", sysProto(0x01), sysProto(0x01)],
  [2, "休息语", "休息语", "小亚休息啦", "主", sysProto(0x02), sysProto(0x02)],
  [3, "你好小亚", "唤醒词", "我在", "主", sysProto(0x03), sysProto(0x03)],
  [4, "增大音量", "增大音量", "增大音量", "主", sysProto(0x04), sysProto(0x04)],
  [5, "减小音量", "减小音量", "减小音量", "主", sysProto(0x05), sysProto(0x05)],
  [6, "最大音量", "最大音量", "最大音量", "主", sysProto(0x06), sysProto(0x06)],
  [7, "中等音量", "中等音量", "中等音量", "主", sysProto(0x07), sysProto(0x07)],
  [8, "最小音量", "最小音量", "最小音量", "主", sysProto(0x08), sysProto(0x08)],
  [9, "开启播报", "开播报", "开启播报", "主", sysProto(0x09), sysProto(0x09)],
  [10, "关闭播报", "关播报", "关闭播报", "主", sysProto(0x0A), sysProto(0x0A)],

  [11, "小车停止", "命令词", "好的，已停止", "主", proto(0x01), proto(0x01)],
  [11, "立即停止", "命令词", "好的，已停止", "主", proto(0x01), proto(0x01)],
  [12, "紧急停止", "命令词", "已急停", "主", proto(0x02), proto(0x02)],
  [12, "全部停止", "命令词", "已急停", "主", proto(0x02), proto(0x02)],
  [13, "小车休眠", "命令词", "好的，已休眠", "主", proto(0x03), proto(0x03)],

  [14, "小车前进", "命令词", "好的，正在前进", "主", proto(0x04), proto(0x04)],
  [14, "向前移动", "命令词", "好的，正在前进", "主", proto(0x04), proto(0x04)],
  [15, "小车后退", "命令词", "好的，正在后退", "主", proto(0x05), proto(0x05)],
  [15, "向后移动", "命令词", "好的，正在后退", "主", proto(0x05), proto(0x05)],
  [16, "小车左转", "命令词", "好的，正在向左转", "主", proto(0x06), proto(0x06)],
  [16, "向左转", "命令词", "好的，正在向左转", "主", proto(0x06), proto(0x06)],
  [17, "小车右转", "命令词", "好的，正在向右转", "主", proto(0x07), proto(0x07)],
  [17, "向右转", "命令词", "好的，正在向右转", "主", proto(0x07), proto(0x07)],
  [18, "小车左旋", "命令词", "好的，正在向左旋转", "主", proto(0x08), proto(0x08)],
  [19, "小车右旋", "命令词", "好的，正在向右旋转", "主", proto(0x09), proto(0x09)],

  [20, "向左平移", "命令词", "好的，向左平移", "主", proto(0x3A), proto(0x3A)],
  [21, "向右平移", "命令词", "好的，向右平移", "主", proto(0x3B), proto(0x3B)],
  [22, "低速模式", "命令词", "已切低速", "主", proto(0x30), proto(0x30)],
  [23, "高速模式", "命令词", "已切高速", "主", proto(0x31), proto(0x31)],
  [24, "当前位置", "命令词", "正在读取位置", "主", proto(0x32), proto(0x32)],
  [25, "回到原点", "命令词", "好的，回到原点", "主", proto(0x21), proto(0x21)],
  [25, "返回原点", "命令词", "好的，回到原点", "主", proto(0x21), proto(0x21)],

  [26, "开启巡线", "命令词", "已开启巡线", "主", proto(0x17), proto(0x17)],
  [27, "关闭巡线", "命令词", "已关闭巡线", "主", proto(0x16), proto(0x16)],
  [28, "巡红线", "命令词", "开启红线巡线", "主", proto(0x17), proto(0x17)],
  [29, "巡绿线", "命令词", "开启绿线巡线", "主", proto(0x18), proto(0x18)],
  [30, "巡蓝线", "命令词", "开启蓝线巡线", "主", proto(0x19), proto(0x19)],
  [31, "巡黄线", "命令词", "开启黄线巡线", "主", proto(0x1A), proto(0x1A)],
  [32, "开启跟随", "命令词", "已开启跟随", "主", proto(0x1B), proto(0x1B)],
  [32, "语音识别", "命令词", "已开启跟随", "主", proto(0x1B), proto(0x1B)],
  [33, "关闭跟随", "命令词", "已关闭跟随", "主", proto(0x1C), proto(0x1C)],
  [33, "原地待命", "命令词", "原地待命", "主", proto(0x1C), proto(0x1C)],

  [34, "打开地图", "命令词", "地图已打开", "主", proto(0x33), proto(0x33)],
  [35, "刷新地图", "命令词", "正在刷新地图", "主", proto(0x34), proto(0x34)],
  [36, "自动检测", "命令词", "正在自动检测", "主", proto(0x35), proto(0x35)],
  [37, "连接小车", "命令词", "正在连接小车", "主", proto(0x36), proto(0x36)],
  [38, "断开连接", "命令词", "已断开连接", "主", proto(0x37), proto(0x37)],
  [39, "系统状态", "命令词", "正在读取状态", "主", proto(0x38), proto(0x38)],
  [40, "网络状态", "命令词", "正在检查网络", "主", proto(0x39), proto(0x39)],

  [41, "机械臂回零", "命令词", "机械臂回零", "主", proto(0x20), proto(0x20)],
  [42, "机械臂向上", "命令词", "好的，向上", "主", proto(0x27), proto(0x27)],
  [43, "机械臂向下", "命令词", "好的，向下", "主", proto(0x28), proto(0x28)],
  [44, "机械臂向左", "命令词", "好的，向左", "主", proto(0x29), proto(0x29)],
  [45, "机械臂向右", "命令词", "好的，向右", "主", proto(0x2A), proto(0x2A)],
  [46, "夹爪夹紧", "命令词", "好的，已夹紧", "主", proto(0x2B), proto(0x2B)],
  [47, "夹爪松开", "命令词", "好的，已松开", "主", proto(0x2C), proto(0x2C)],
  [48, "拿给我", "命令词", "好的，拿给你", "主", proto(0x40), proto(0x40)],
  [48, "抓取给我", "命令词", "好的，拿给你", "主", proto(0x40), proto(0x40)],
  [49, "执行抓取", "命令词", "正在抓取", "主", proto(0x41), proto(0x41)],
  [49, "抓取物品", "命令词", "正在抓取", "主", proto(0x41), proto(0x41)],
  [50, "拍照识别", "命令词", "正在识别", "主", proto(0x42), proto(0x42)],

  [51, "开始示教", "命令词", "开始示教", "主", proto(0x43), proto(0x43)],
  [52, "记录步骤", "命令词", "已记录步骤", "主", proto(0x44), proto(0x44)],
  [53, "保存程序", "命令词", "程序已保存", "主", proto(0x45), proto(0x45)],
  [54, "运行程序", "命令词", "开始运行程序", "主", proto(0x46), proto(0x46)],
  [55, "暂停程序", "命令词", "程序已暂停", "主", proto(0x47), proto(0x47)],
  [56, "继续程序", "命令词", "继续运行程序", "主", proto(0x48), proto(0x48)],
  [57, "下一步骤", "命令词", "执行下一步", "主", proto(0x49), proto(0x49)],
  [58, "删除步骤", "命令词", "已删除步骤", "主", proto(0x4A), proto(0x4A)],

  [59, "开启识别", "命令词", "视觉识别已开启", "主", proto(0x4B), proto(0x4B)],
  [60, "关闭识别", "命令词", "视觉识别已关闭", "主", proto(0x4C), proto(0x4C)],
  [61, "识别播报", "命令词", "播报识别结果", "主", proto(0x4D), proto(0x4D)],
  [61, "识别物品", "命令词", "播报识别结果", "主", proto(0x4D), proto(0x4D)],
  [62, "识别颜色", "命令词", "正在识别颜色", "主", proto(0x4E), proto(0x4E)],
  [63, "识别垃圾", "命令词", "正在识别垃圾", "主", proto(0x4F), proto(0x4F)],
  [64, "查看四周", "命令词", "正在查看四周", "主", proto(0x55), proto(0x55)],

  [65, "亮红灯", "命令词", "好的，已亮红灯", "主", proto(0x0B), proto(0x0B)],
  [66, "亮绿灯", "命令词", "好的，已亮绿灯", "主", proto(0x0C), proto(0x0C)],
  [67, "亮蓝灯", "命令词", "好的，已亮蓝灯", "主", proto(0x0D), proto(0x0D)],
  [68, "亮黄灯", "命令词", "好的，已亮黄灯", "主", proto(0x0E), proto(0x0E)],
  [69, "关闭灯光", "命令词", "好的，已关灯", "主", proto(0x0A), proto(0x0A)],

  [70, "前进一下", "负性词", "前进一下", "主", proto(0x50), proto(0x50)],
  [71, "往那边走", "负性词", "往那边走", "主", proto(0x51), proto(0x51)],
  [72, "帮我拿下", "负性词", "帮我拿下", "主", proto(0x52), proto(0x52)],
  [73, "帮我看看", "负性词", "帮我看看", "主", proto(0x53), proto(0x53)],
];

const header = [["语义标签", "命令词", "功能类型", "播报语句", "播报模式", "发送协议", "接收协议"]];
sheet.getRange("A1:G1").values = header;
sheet.getRange("A2:G140").clear({ applyTo: "contents" });
sheet.getRangeByIndexes(1, 0, rows.length, 7).values = rows;

const used = sheet.getRangeByIndexes(0, 0, rows.length + 1, 7);
used.format.borders = { preset: "all", style: "thin", color: "#6B7280" };
used.format.font = { name: "Microsoft YaHei", size: 10, color: "#111827" };
used.format.wrapText = false;

sheet.getRange("A1:G1").format = {
  fill: "#AFC4E4",
  font: { name: "Microsoft YaHei", size: 10, bold: true, color: "#000000" },
  horizontalAlignment: "center",
  verticalAlignment: "middle",
};

sheet.getRangeByIndexes(1, 0, 9, 7).format.fill = "#B8CAE6";
sheet.getRangeByIndexes(10, 0, 58, 7).format.fill = "#C7E1B8";
sheet.getRangeByIndexes(68, 0, 4, 7).format.fill = "#F8C400";

sheet.getRangeByIndexes(0, 0, rows.length + 1, 1).format.horizontalAlignment = "center";
sheet.getRangeByIndexes(0, 4, rows.length + 1, 1).format.horizontalAlignment = "center";
sheet.getRangeByIndexes(0, 5, rows.length + 1, 2).format.horizontalAlignment = "center";

sheet.getRange("A:A").format.columnWidth = 9;
sheet.getRange("B:B").format.columnWidth = 18;
sheet.getRange("C:C").format.columnWidth = 13;
sheet.getRange("D:D").format.columnWidth = 22;
sheet.getRange("E:E").format.columnWidth = 10;
sheet.getRange("F:G").format.columnWidth = 22;
sheet.freezePanes.freezeRows(1);

const noteSheet = workbook.worksheets.add("项目命令说明");
noteSheet.getRange("A1:D1").values = [["分类", "协议范围", "用途", "备注"]];
noteSheet.getRange("A2:D9").values = [
  ["系统/音量", "00-0A", "欢迎、休眠、唤醒、音量、播报", "音量命令使用平台隐藏功能名称"],
  ["底盘基础", "01-09", "停止、前后、转向、旋转", "与当前 voice_agent 映射兼容"],
  ["巡线/跟随", "16-1C", "巡线和跟随模式", "沿用截图模板中的常见协议"],
  ["回原点/机械臂", "20-2C", "机械臂回零、上下左右、夹爪", "27-2C 已接入 voice_agent"],
  ["上位机/网页", "33-39", "地图、检测、连接、系统状态", "后续可在网页端按协议扩展动作"],
  ["示教系统", "43-4A", "记录、保存、运行、步骤控制", "适合分步骤程序运行"],
  ["视觉识别", "4B-4F", "YOLO 和颜色/垃圾识别", "可和 Nano YOLO 服务联动"],
  ["负性词", "50-53", "降低误触发", "不建议播报，保留主模式便于模板校验"],
];
noteSheet.getRange("A1:D9").format.borders = { preset: "all", style: "thin", color: "#9CA3AF" };
noteSheet.getRange("A1:D1").format = { fill: "#AFC4E4", font: { bold: true } };
noteSheet.getRange("A:D").format.columnWidth = 24;

const guide = workbook.worksheets.add("填写说明");
guide.getRange("A1:B1").values = [["项目", "说明"]];
guide.getRange("A2:B51").values = [
  ["中文命令词", "1、一般为4-6个字，4个字最佳，过短容误识高，过长不便用户呼叫和记忆；"],
  ["中文命令词", "2、命令词中相邻汉字的声韵母区分度越大越好；"],
  ["中文命令词", "3、符合用户的语言习惯，是常用的说法，内容具体直接；"],
  ["中文命令词", "4、应避免使用日常用语，如：“吃饭啦”；"],
  ["中文命令词", "5、生僻字和零声母字应尽量避免，如“语音识别”中“语音”两个字均为零声母字；"],
  ["中文命令词", "6、命令词中的字最好不要有语气词，如“啊”、“呢”等；"],
  ["中文命令词", "7、应避免使用叠词，如：“你好你好”；"],
  ["中文命令词", "8、中文命令词中只能由纯汉字组成，不允许有空格、逗号等其他字符；"],
  ["中文命令词", "9、命令词中的数字需要以汉字表示，如“调高一度”、“二十六度”；"],
  ["中文命令词", "10、若还未确定命令词，建议从平台的“命令词推荐”中选择。"],
  ["中文命令词", "11、所有语言输入时，请切换到对应语言的输入法。"],
  ["语义标签", "1、语义标签用于标记同一语义的命令词。"],
  ["语义标签", "2、相同语义的命令词，语义标签一样，如“打开空调”、“开启空调”、“开空调”的语义标签必须相同。"],
  ["语义标签", "3、语义标签为正整数，取值范围为1~65535。"],
  ["语义标签", "4、相同语义命令词的播报语句可以一样，也可以不一样。播报语句一样时平台会自动去重；不一样时会随机播报。"],
  ["语义标签", "5、相同语义命令词的发送协议和接收协议必须一样。"],
  ["命令词类型", "1、命令词有三种类型：唤醒词、命令词、负性词。负性词用于降低非命令词语音的误识别。"],
  ["命令词类型", "2、播报语句有三种类型：播报语、欢迎语、休息语。播报语用于串口协议触发播报；欢迎语用于上电提示；休息语用于从唤醒状态切换到非唤醒状态提示。"],
  ["命令词类型", "3、当播报语类型为“欢迎语”或“休息语”时，其对应命令词可用“欢迎语”或“休息语”占位。"],
  ["中文播报语句", "1、播报语句为播报文本，一般为10字以内，语句过长会导致体验下降。"],
  ["中文播报语句", "2、语句间隔可以用逗号隔开，例如“好的，打开空调”。"],
  ["中文播报语句", "3、标点符号只作为间隔，无法达到语气效果。"],
  ["中文播报语句", "4、[=*]用于指定前一个汉字的拼音，例如“打开空调[=tiao2]”；数字代表音调，支持1~5，5为轻声。"],
  ["中文播报语句", "5、[n*]用于标记前面的数字发音方式，n1为数值发音，n2为号码发音。"],
  ["中文播报语句", "6、“+”用于把一条播报音分成前后多段组合，最多支持15段音频组合。"],
  ["播报模式", "1、播报模式分为主动播报和被动播报。"],
  ["播报模式", "2、主动播报是指语音系统识别到某个命令词时，播报对应播报语句。"],
  ["播报模式", "3、被动播报是指识别到某个命令词时不播报，只有接收到指定协议时才播报。"],
  ["发送协议", "发送协议是指语音系统识别到某个命令词时，通过通信串口将该命令词对应的协议发送给上位机。"],
  ["接收协议", "接收协议是指语音系统通过串口接收某条协议时，播报协议对应的播报语句或处理协议对应的功能。"],
  ["其他隐藏功能", "1、如果命令词中存在音量控制相关命令词，系统会自动实现对应功能，如“增大音量”或“减小音量”。"],
  ["其他隐藏功能", "2、如果某个命令词识别不够灵敏，可在页面上更改该命令词的置信度阈值；也可以增加同一语义的命令词以提高泛化性。"],
  ["本项目约定", "1、系统功能使用 AA 55 XX 00 FB；项目动作使用 AA 55 00 XX FB。"],
  ["本项目约定", "2、当前语音模块已验证为 CH340，Nano 稳定路径为 /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0。"],
  ["本项目约定", "3、01-09 底盘基础动作、27-2C 机械臂基础动作已在 voice_agent 中具备映射。"],
  ["本项目约定", "4、网页、示教、视觉类命令已预留协议，可在 voice_agent 或网页端继续绑定动作。"],
  ["本项目约定", "5、为了降低误触发，已将“停车”“急停”等过短词改为“小车停止”“紧急停止”等四字命令。"],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
  ["本项目约定", ""],
];
guide.getRange("A1:B51").format.borders = { preset: "all", style: "thin", color: "#9CA3AF" };
guide.getRange("A1:B1").format = { fill: "#AFC4E4", font: { bold: true } };
guide.getRange("A:A").format.columnWidth = 16;
guide.getRange("B:B").format.columnWidth = 80;
guide.getRange("B:B").format.wrapText = true;

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "formula error scan",
});
console.log(errors.ndjson);

const preview = await workbook.render({ sheetName: "命令词预处理", range: "A1:G35", scale: 1, format: "png" });
await fs.mkdir(outputDir, { recursive: true });
await fs.writeFile(`${outputDir}/preview.png`, new Uint8Array(await preview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(outputPath);
