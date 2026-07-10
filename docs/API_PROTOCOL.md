# API 与通信协议

本文以 `nano_workspace/nano_agent.py`、`trt_yolo_server.py` 和 `voice_agent.py` 为准。接口是研究原型协议，不承诺向后兼容。

## 1. Nano HTTP API

- 默认监听：`0.0.0.0:9090`
- 内容类型：`application/json`
- CORS：`Access-Control-Allow-Origin: *`
- 鉴权：无

因此该 API 只能放在可信局域网。公网部署必须增加认证、TLS、限速和急停策略。

### GET

| 路径 | 返回 |
|---|---|
| `/api/status` | 底盘坐标、机械臂关节、舵机、轮组、语音状态 |
| `/api/voice/status` | 语音串口、最近命令、跟随和播报状态 |
| `/api/navpoints` | 内置导航点 |
| `/api/poses` | 内置姿态名称 |

### POST

| 路径 | 典型请求体 | 说明 |
|---|---|---|
| `/api/chassis/rel` | `{"x":100,"y":0,"time":500}` | 机器人坐标系相对移动 |
| `/api/chassis/abs` | `{"x":500,"y":3800,"time":1000}` | 绝对目标位置 |
| `/api/chassis/rotate` | `{"angle":90,"speed":55}` | 原地旋转，角度限制 `[-180,180]` |
| `/api/chassis/stop` | `{}` | 立即停止底盘 |
| `/api/wheel/jog` | `{"motor":1,"direction":1,"speed":200}` | 单轮点动，motor 为 1-4 |
| `/api/wheel/stop` | `{}` | 停止全部轮组 |
| `/api/arm/movej` | `{"joints":[0,331,4,0],"vel":1200,"acc":100}` | 四关节脉冲位置 |
| `/api/arm/movetoxyz` | `{"x":0,"y":175,"z":199}` | 末端坐标运动 |
| `/api/arm/jog_rel` | `{"joint":4,"direction":-1,"steps":300}` | J1-J4 相对点动 |
| `/api/arm/pose` | `{"name":"HOME"}` | 内置姿态 |
| `/api/arm/home` | `{}` | 回到 `HOME_JOINTS` |
| `/api/arm/set_zero` | `{"set_home":true}` | 将当前电机位置设零，危险操作 |
| `/api/servo` | `{"addr":1,"angle":90}` | 舵机 1-4 |
| `/api/light` | `{"state":1}` | 灯光状态 0-4 |

成功响应通常为 `{"ok":true}`；参数错误返回 HTTP 400，串口/执行异常返回 HTTP 500。

### 示例

```bash
curl -X POST http://<NANO_IP>:9090/api/wheel/jog \
  -H 'Content-Type: application/json' \
  -d '{"motor":1,"direction":1,"speed":80}'

curl -X POST http://<NANO_IP>:9090/api/wheel/stop \
  -H 'Content-Type: application/json' -d '{}'
```

## 2. TensorRT TCP 协议

默认仅监听 `127.0.0.1:9999`。所有整数使用大端无符号 32 位。

### 请求

```text
offset  size  type      field
0       4     >I        blob_len
4       4     >I        original_width
8       4     >I        original_height
12      N     bytes     contiguous FP32 NCHW blob
```

预处理：

1. 按长边缩放到 640；
2. 以像素值 114 填充到 `640x640`；
3. BGR 转 RGB；
4. 除以 255；
5. HWC 转 NCHW，形成 `[1,3,640,640]` FP32。

### 响应

```text
offset  size  type      field
0       4     >I        json_len
4       N     UTF-8     JSON detection list
```

单个检测对象：

```json
{
  "i": 41,
  "n": "cup",
  "cn": "杯子",
  "g": "日用品",
  "c": 0.82,
  "b": [120, 80, 260, 310],
  "x": 190,
  "y": 195
}
```

字段 `i` 是从 0 开始的 COCO 类别索引；`c` 是 `objectness * class_probability`；`b` 为原图坐标 `x1,y1,x2,y2`。

## 3. CI1302 语音帧

主格式：

```text
AA 55 <mode> <id> FB
```

命令模式通常为 `00`，被动物品播报模式为 `FF`。

### 任务命令

| ID | 帧 | `voice_agent.py` 动作 |
|---:|---|---|
| `01` | `AA 55 00 01 FB` | 小车停止 |
| `04` | `AA 55 00 04 FB` | 前进 |
| `05` | `AA 55 00 05 FB` | 后退 |
| `06/07` | `AA 55 00 06/07 FB` | 左/右旋转 |
| `1B` | `AA 55 00 1B FB` | 开启人员跟随 |
| `1C` | `AA 55 00 1C FB` | 原地待命 |
| `20/21` | `AA 55 00 20/21 FB` | 机械臂回零/回原点 |
| `27-2C` | `AA 55 00 <id> FB` | 机械臂方向与夹爪控制 |
| `3A/3B` | `AA 55 00 3A/3B FB` | 全向横移 |
| `40` | `AA 55 00 40 FB` | 执行 `zhuqu.json` |
| `41` | `AA 55 00 41 FB` | 执行 `zhuaqu.json` |
| `43-4A` | `AA 55 00 <id> FB` | 示教开始、记录、保存、运行、暂停等 |
| `4B` | `AA 55 00 4B FB` | 开启自动识别播报 |
| `4C` | `AA 55 00 4C FB` | 关闭自动识别播报 |
| `4D` | `AA 55 00 4D FB` | 单次识别播报 |
| `55` | `AA 55 00 55 FB` | 查看四周 |

### 被动物品播报

人员类别不会播报。物品名通过 `OBJECT_NAME_TO_ID` 映射为 1-79，再发送：

```text
AA 55 FF <broadcast_id> FB
```

例如 COCO `cup` 映射为十进制 41，即十六进制 `29`：

```text
AA 55 FF 29 FB
```

每轮最多播报 `AGV_MAX_OBJECT_BROADCASTS` 个物品，默认 5；重复播报受冷却时间限制。

## 4. 姿态 JSON

`pose_presets/` 是语音任务使用的动作序列。部署后由 `AGV_POSE_DIR` 或自动发现目录加载。

- `gensui.json`：跟随/观察姿态；
- `daiji.json`：待机姿态；
- `zhuqu.json`：取物流程；
- `zhuaqu.json`：抓取流程；
- `geiwo.json`：递送流程资产，是否触发取决于当前命令映射。

姿态回放前必须确认关节零点、方向和机械限位一致。
