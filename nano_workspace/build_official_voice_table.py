from openpyxl import load_workbook
from copy import copy
from pathlib import Path
import re

desktop = Path(r'C:\Users\kalun\Desktop')
template = next(p for p in desktop.glob('*V3*.xlsx') if not p.name.startswith('~$'))
out = desktop / 'AGV语音命令词协议列表_官方例程格式版.xlsx'
wb = load_workbook(template)
ws = wb.worksheets[0]
headers = ['语义标签','命令词','功能类型','播报语句','播报模式','发送协议','接收协议']
for c, h in enumerate(headers, 1):
    ws.cell(1, c).value = h
header_style = [copy(ws.cell(1, c)._style) for c in range(1, 8)]
blue_style = [copy(ws.cell(2, c)._style) for c in range(1, 8)]
green_style = [copy(ws.cell(3, c)._style) for c in range(1, 8)]
yellow_style = [copy(ws.cell(9, c)._style) for c in range(1, 8)]
rows = []
def add(label, cmd, typ, speech, mode, send, recv): rows.append([label, cmd, typ, speech, mode, send, recv])
def p(mode, cmd): return f'AA 55 {mode:02X} {cmd:02X} FB'
rows.extend([list(x) for x in [
    (1,'欢迎语','欢迎语','欢迎使用小亚','被',p(1,0),p(1,0)),
    (2,'休息语','休息语','我去休息啦','主',p(2,0),p(2,0)),
    (3,'你好小亚','唤醒词','我在','主',p(3,0),p(3,0)),
    (4,'增大音量','增大音量','增大音量','主',p(4,0),p(4,0)),
    (5,'减小音量','减小音量','减小音量','主',p(5,0),p(5,0)),
    (6,'最大音量','最大音量','最大音量','主',p(6,0),p(6,0)),
    (7,'中等音量','中等音量','中等音量','主',p(7,0),p(7,0)),
    (8,'最小音量','最小音量','最小音量','主',p(8,0),p(8,0)),
    (9,'开启播报','开播报','开启播报','主',p(9,0),p(9,0)),
    (10,'关闭播报','关播报','关闭播报','主',p(10,0),p(10,0)),
]])
active = [
    (11,'小车停止','好的，已停止',0x01),(11,'停车','好的，已停止',0x02),
    (12,'小车前进','好的，正在前进',0x04),(12,'向前移动','好的，正在前进',0x04),
    (13,'小车后退','好的，正在后退',0x05),(13,'向后移动','好的，正在后退',0x05),
    (14,'小车左转','好的，正在向左转',0x06),(15,'小车右转','好的，正在向右转',0x07),
    (16,'小车左旋','好的，正在向左旋转',0x08),(17,'小车右旋','好的，正在向右旋转',0x09),
    (18,'向左平移','好的，已控制向左',0x3A),(19,'向右平移','好的，已控制向右',0x3B),
    (20,'回到原点','好的，正在回到原点',0x21),
    (21,'开启跟随','好的，已开启跟随功能',0x1B),(21,'语音识别','好的，已开启跟随功能',0x1B),
    (22,'原地待命','好的，原地待命',0x1C),(22,'关闭跟随','好的，已关闭跟随功能',0x1C),
    (23,'机械臂回零','好的，机械臂回零',0x20),
    (24,'机械臂向上','好的，已控制向上',0x27),(25,'机械臂向下','好的，已控制向下',0x28),
    (26,'机械臂向左','好的，已控制向左',0x29),(27,'机械臂向右','好的，已控制向右',0x2A),
    (28,'夹爪夹紧','好的，已控制夹紧',0x2B),(29,'夹爪松开','好的，已控制松开',0x2C),
    (30,'拿给我','好的，正在拿给你',0x40),(30,'抓取给我','好的，正在拿给你',0x40),
    (31,'执行抓取','好的，正在执行抓取',0x41),(31,'抓取物品','好的，正在执行抓取',0x41),
    (32,'开始示教','好的，开始示教',0x43),(33,'记录步骤','好的，已记录步骤',0x44),
    (34,'保存程序','好的，程序已保存',0x45),(35,'运行程序','好的，开始运行程序',0x46),
    (36,'暂停程序','好的，程序已暂停',0x47),(37,'继续程序','好的，继续运行程序',0x48),
    (38,'下一步骤','好的，执行下一步',0x49),(39,'删除步骤','好的，已删除步骤',0x4A),
    (40,'开启识别','好的，视觉识别已开启',0x4B),(41,'关闭识别','好的，视觉识别已关闭',0x4C),
    (42,'识别播报','好的，开始播报识别结果',0x4D),(42,'识别物品','好的，开始播报识别结果',0x4D),
    (43,'查看四周','好的，正在查看四周',0x55),
    (44,'亮红灯','好的，已亮红灯',0x0B),(45,'亮绿灯','好的，已亮绿灯',0x0C),
    (46,'亮蓝灯','好的，已亮蓝灯',0x0D),(47,'亮黄灯','好的，已亮黄灯',0x0E),(48,'关闭灯光','好的，已关灯',0x0A),
]
for label, cmd, speech, cid in active: add(label, cmd, '命令词', speech, '主', p(0, cid), p(0, cid))
for label, cmd, cid in [(49,'前进一个',0x50),(50,'往那边走',0x51),(51,'帮我拿下',0x52),(52,'帮我看看',0x53)]: add(label, cmd, '负性词', cmd, '主', p(0,cid), p(0,cid))
objects = ['自行车','汽车','摩托车','飞机','公交车','火车','卡车','船','红绿灯','消防栓','停止标志','停车计时器','长椅','鸟','猫','狗','马','羊','牛','大象','熊','斑马','长颈鹿','背包','雨伞','手提包','领带','行李箱','飞盘','滑雪板','滑雪单板','球','风筝','棒球棒','棒球手套','滑板','冲浪板','网球拍','瓶子','酒杯','杯子','叉子','刀具','勺子','碗','香蕉','苹果','三明治','橙子','西兰花','胡萝卜','热狗','披萨','甜甜圈','蛋糕','椅子','沙发','盆栽','床','餐桌','马桶','电视','电脑','鼠标','遥控器','键盘','手机','微波炉','烤箱','面包机','水槽','冰箱','书本','时钟','花瓶','剪刀','玩偶','吹风机','牙刷']
for i, cn in enumerate(objects, 1):
    speech = f'这是{cn}'
    add(83+i, speech, '命令词', speech, '被', p(0xFF, 0x50+i), p(0xFF, i))
add(180, '没有物品', '命令词', '没有识别到物品', '被', p(0xFF, 0xF0), p(0xFF, 0x80))
max_rows = max(ws.max_row, len(rows) + 1)
for r in range(2, max_rows + 1):
    for c in range(1, 8): ws.cell(r, c).value = None
for c, h in enumerate(headers, 1):
    ws.cell(1,c).value = h; ws.cell(1,c)._style = copy(header_style[c-1])
for r_idx, row in enumerate(rows, 2):
    style = blue_style if r_idx <= 11 else (yellow_style if row[4] == '被' else green_style)
    for c, val in enumerate(row, 1):
        cell = ws.cell(r_idx, c); cell.value = val; cell._style = copy(style[c-1]); cell.number_format = '@' if c > 1 else '0'
for c,w in {1:10,2:22,3:12,4:28,5:10,6:24,7:24}.items(): ws.column_dimensions[chr(64+c)].width = w
wb.save(out)
wb2 = load_workbook(out, data_only=False)
ws2 = wb2.worksheets[0]
issues=[]
for r in range(2, len(rows)+2):
    vals=[ws2.cell(r,c).value for c in range(1,8)]
    label, cmd, typ, speech, mode, send, recv = vals
    if not re.fullmatch(r'[\u4e00-\u9fff]+', str(cmd)): issues.append((r,'cmd_chars',cmd))
    if not re.fullmatch(r'AA 55 [0-9A-F]{2} [0-9A-F]{2} FB', str(send)): issues.append((r,'send',send))
    if not re.fullmatch(r'AA 55 [0-9A-F]{2} [0-9A-F]{2} FB', str(recv)): issues.append((r,'recv',recv))
print('saved', str(out), 'rows', len(rows)+1, 'issues', len(issues), issues[:10])
print('sample passive', [[ws2.cell(r,c).value for c in range(1,8)] for r in range(84,89)])
