# 系统架构

本文描述当前仓库中可追踪的运行链路。历史代码、厂商示例和规划能力不自动视为活跃系统的一部分。

## 1. 部署拓扑

```mermaid
flowchart TB
    subgraph PC[Host PC]
        DT[Digital twin / teach UI<br/>HTTP :8181]
        DEPLOY[deploy_to_nano.ps1<br/>SSH + SCP]
    end

    subgraph NANO[Jetson Nano]
        GUI[Operator console]
        VISION[Vision client]
        TRT[trt_yolo_server.py<br/>TCP 127.0.0.1:9999]
        CACHE[/tmp/agv_yolo_latest.json]
        VOICE[voice_agent.py]
        API[nano_agent.py<br/>HTTP 0.0.0.0:9090]
        POSES[/home/user/agv_上位机/poses]
    end

    subgraph HW[Robot hardware]
        CAM[CSI / USB camera]
        VM[CI1302 voice module]
        STM[STM32 chassis controller]
        ARM[CH343 x4 arm motors]
        BASE[Omnidirectional chassis]
    end

    DEPLOY --> NANO
    DT -->|trusted WiFi| API
    CAM --> VISION
    VISION --> TRT
    TRT --> VISION
    VISION --> CACHE
    CACHE --> VOICE
    VM <-->|115200 baud| VOICE
    VOICE --> API
    POSES --> VOICE
    API --> STM
    API --> ARM
    STM --> BASE
    GUI --> VISION
```

## 2. 视觉数据流

1. 视觉客户端读取摄像头帧并执行 letterbox/归一化。
2. 客户端向 `127.0.0.1:9999` 发送 12 字节大端头部和 FP32 tensor。
3. TensorRT 服务执行推理、按类别 NMS，并返回 UTF-8 JSON。
4. 检测结果写入 `/tmp/agv_yolo_latest.json` 等缓存文件。
5. UI 展示检测框；`voice_agent.py` 读取缓存执行人员跟随和物品播报。

```mermaid
sequenceDiagram
    participant C as Camera
    participant V as Vision client
    participant T as TensorRT server
    participant F as Detection JSON
    participant A as voice_agent
    participant N as nano_agent

    C->>V: BGR frame
    V->>T: >III header + FP32 blob
    T-->>V: >I length + JSON detections
    V->>F: atomic/latest detection state
    A->>F: poll detections
    alt follow enabled and person found
        A->>N: J4 correction / chassis command
    else recognition enabled and object found
        A-->>A: map COCO name to broadcast ID
        A->>A: send AA 55 FF ID FB to voice serial
    end
```

## 3. 跟随控制状态机

跟随逻辑位于 `nano_workspace/voice_agent.py`。它不是 SLAM 或多目标跟踪器，而是基于最新人员检测框的视觉伺服原型。

```mermaid
stateDiagram-v2
    [*] --> Standby
    Standby --> Acquire: command 0x1B / load gensui.json
    Acquire --> Center: fresh person detection
    Center --> Approach: abs(x-center) <= pan limit and bbox too small
    Center --> Retreat: abs(x-center) <= pan limit and bbox too large
    Center --> Center: J4 correction while outside deadband
    Approach --> Center: next detection
    Retreat --> Center: next detection
    Center --> Lost: person detection stale
    Acquire --> Lost: no fresh person
    Lost --> Acquire: sweep J4 and detection returns
    Lost --> Standby: command 0x1C / stop chassis / load daiji.json
    Center --> Standby: command 0x1C
```

关键参数全部支持环境变量覆盖：

| 参数 | 默认值 | 含义 |
|---|---:|---|
| `AGV_FOLLOW_CENTER_X` | `320` | 640 px 图像中心 |
| `AGV_FOLLOW_DEADBAND_X` | `35` | 水平死区 |
| `AGV_FOLLOW_J4_KP` | `2.25` | J4 像素误差比例系数 |
| `AGV_FOLLOW_J4_MIN_STEP` | `180` | 最小修正步数 |
| `AGV_FOLLOW_J4_MAX_STEP` | `820` | 最大修正步数 |
| `AGV_FOLLOW_FAR_BBOX_H` | `155` | 远距离代理阈值 |
| `AGV_FOLLOW_NEAR_BBOX_H` | `225` | 近距离代理阈值 |
| `AGV_FOLLOW_PAN_SIGN` | `-1` | 相机安装方向符号 |

边界：距离由单目检测框高度近似，不是公制深度；不同镜头、身高和相机姿态需要重新标定。

## 4. 控制平面

`nano_agent.py` 是硬件写操作的统一入口：

- 底盘写操作由 `chassis_lock` 串行化；
- 机械臂写操作由 `arm_lock` 串行化；
- 状态快照由 `_status_lock` 保护；
- API 返回的是命令接受/本地状态，不等价于完整闭环动作成功证明；
- `Access-Control-Allow-Origin: *` 且没有身份认证，只适用于可信局域网。

## 5. 故障边界

| 故障 | 可观察位置 | 预期行为 |
|---|---|---|
| TensorRT engine 缺失 | `/tmp/trt_tcp.log` | 推理服务启动失败，API/底盘仍可独立运行 |
| 摄像头断开 | UI、视觉日志 | 检测缓存停止更新，跟随进入失锁等待/扫描 |
| 语音串口断开 | `/api/voice/status` | 语音命令不可用，不应阻塞 HTTP 控制 |
| STM32 串口写失败 | HTTP 500、Nano 日志 | 当前命令失败；操作者应立即停止重试并检查串口 |
| 单个机械臂串口掉线 | 电机端口监视日志 | 重新扫描端口；禁止在未知关节状态下继续抓取 |
| WiFi 断开 | Web UI 超时 | Nano 本地服务继续运行；远程控制失效 |

## 6. 活跃实现与参考资产

- 活跃实现：`nano_workspace/`、`pose_presets/`、`digital_twin_website/`、当前 STM32 工程。
- 参考/历史资产：旧备份、训练中间产物、厂商 ROS1/ROS2 示例、蓝牙调试器和语音芯片工具。
- ROS 文件存在不代表当前运行链路发布 `/cmd_vel` 或 ROS2 action；集成前应建立单独适配层和测试。
