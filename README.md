# AGV Embodied Intelligence / AGV 具身智能移动操作平台

<p align="center">
  <strong>Jetson Nano + YOLOv5n + TensorRT + STM32 + offline voice + digital twin</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Unlicense-2ea44f"></a>
  <a href="CITATION.cff"><img alt="Cite" src="https://img.shields.io/badge/citation-CFF-blue"></a>
  <img alt="Status" src="https://img.shields.io/badge/status-research%20prototype-orange">
  <img alt="Edge" src="https://img.shields.io/badge/edge-Jetson%20Nano-76b900">
</p>

<p align="center">
  <img src="docs/figures/robot-full-system.jpg" alt="Physical AGV with omnidirectional chassis, four-axis arm and onboard display" width="900">
</p>

## 摘要

本项目是一套面向仓储与家庭服务实验的移动操作机器人原型。系统以 Jetson Nano 为边缘计算节点，将视觉检测、人员跟随、离线语音命令、全向底盘、四轴机械臂、Web 示教器和数字孪生界面接入统一控制链路。仓库同时保留 STM32 下位机、语音模块、模型转换、姿态流程与部署脚本，目标是让读者能够从软件仓库追踪到实际硬件行为。

**English abstract.** This repository contains a research prototype for an embodied-intelligence AGV. A Jetson Nano coordinates COCO object detection, TensorRT inference, person following, offline voice commands, an omnidirectional chassis, a four-axis arm, and browser-based teaching/digital-twin tools. The repository emphasizes traceable interfaces and reproducible deployment rather than unsupported performance claims.

## 真实系统图 / Real-system evidence

以下照片和截图均来自本项目实际设备与实际运行界面，不是概念渲染图。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/figures/robot-hardware-closeup.jpg" alt="Jetson Nano, voice module, arm mechanism and live operator display" width="100%"><br>
      <sub>Jetson Nano、语音模块、机械臂机构与实时视觉操控台</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/figures/operator-console.png" alt="Live operator console with TensorRT camera feed" width="100%"><br>
      <sub>真实相机输入、TensorRT 状态和任务操控台</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/figures/arm-preset-tool.png" alt="Arm preset and JSON teaching tool" width="100%"><br>
      <sub>机械臂预设、关节点动、JSON 导入导出与流程执行</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/figures/digital-twin-console.png" alt="Digital twin map and multi-step teaching console" width="100%"><br>
      <sub>数字孪生地图、路径规划与多步骤示教程序</sub>
    </td>
  </tr>
</table>

## 演示视频 / Demonstration videos

视频使用项目原始录制内容生成仓库友好的 H.264 压缩版；点击封面打开 MP4。

<table>
  <tr>
    <td width="33%" align="center">
      <a href="docs/media/agv-overview.mp4"><img src="docs/media/agv-overview.jpg" alt="AGV overall introduction video" width="100%"></a><br>
      <sub>AGV 总体介绍</sub>
    </td>
    <td width="33%" align="center">
      <a href="docs/media/arm-teach-demo.mp4"><img src="docs/media/arm-teach-demo.jpg" alt="Arm teaching pendant demonstration video" width="100%"></a><br>
      <sub>机械臂示教器 Demo</sub>
    </td>
    <td width="33%" align="center">
      <a href="docs/media/person-follow-demo.mp4"><img src="docs/media/person-follow-demo.jpg" alt="Vision person-following demonstration video" width="100%"></a><br>
      <sub>视觉跟随人 Demo（无轮组版本）</sub>
    </td>
  </tr>
</table>

> [!IMPORTANT]
> 当前活跃 ONNX 模型虽然沿用历史文件名 `robocom_v2_best.onnx`，但经模型图检查，其输出为 `1 x 25200 x 85`，对应 **80 类 COCO YOLOv5n**，不是旧 README 曾描述的 9 类模型。详见 [模型与数据卡](docs/MODEL_AND_DATA_CARD.md)。

## 研究贡献与证据边界

| 能力 | 仓库证据 | 当前状态 |
|---|---|---|
| Jetson 边缘视觉 | ONNX/PT 模型、TensorRT 构建脚本、TCP 推理服务 | 已实现；engine 需在目标 Jetson 上生成 |
| 底盘与机械臂控制 | `nano_agent.py` REST API、STM32 工程、四轴串口控制 | 已实现；需要实物硬件验证 |
| 离线语音交互 | CI1302/MSPM0/ESP32 资料、协议表、`voice_agent.py` | 已实现；固件和串口映射需匹配 |
| 人员跟随与物品播报 | 检测 JSON、J4 居中、底盘距离控制、被动播报 | 原型实现；参数依赖镜头与机械结构标定 |
| 数字孪生与示教 | 独立 Web 系统、姿态 JSON、程序记录/回放 | 已实现；仿真状态不等同真实硬件反馈 |
| ROS 生态 | 仓库含第三方 ROS1/ROS2 资料 | 参考资产；当前主运行链路不是 ROS2 节点图 |
| 性能指标 | 提供统一实验协议与记录模板 | 尚无可审计原始结果，不在 README 宣称数值 |

## 系统架构

```mermaid
flowchart LR
    CAM[CSI / USB Camera] --> VC[Vision client]
    VC -->|640x640 FP32 tensor over TCP :9999| TRT[TensorRT YOLOv5n server]
    TRT -->|JSON detections| VC
    VC --> CACHE[/Detection cache JSON/]

    VOICE[CI1302 voice module] -->|AA 55 ... FB / 115200 baud| VA[voice_agent.py]
    CACHE --> VA
    VA -->|HTTP :9090| API[nano_agent.py]

    WEB[Digital twin / teach UI] -->|HTTP :9090 over WiFi| API
    API -->|USB serial| STM[STM32 chassis controller]
    API -->|CH343 serial x4| ARM[4-axis arm]
    STM --> BASE[Omnidirectional chassis]
    VA -->|passive broadcast frames| VOICE
```

更完整的数据流、跟随状态机与故障边界见 [系统架构](docs/SYSTEM_ARCHITECTURE.md)。

## 活跃运行链路

| 层级 | 主文件 | 作用 |
|---|---|---|
| 硬件 API | `nano_workspace/nano_agent.py` | `:9090` REST API，转发底盘、机械臂、舵机与灯光命令 |
| 视觉推理 | `nano_workspace/trt_yolo_server.py` | `:9999` TensorRT TCP 服务，按类别 NMS 后返回检测框 |
| 语音桥接 | `nano_workspace/voice_agent.py` | 解析 CI1302 帧，执行跟随、识别播报、姿态与示教命令 |
| 运行入口 | `nano_workspace/start_agv.remote.sh` | 启动 API、语音、TensorRT 与操控台 |
| 数字孪生 | `digital_twin_website/digital_twin_teach.py` | `:8181` 仿真/真实模式 Web 后端 |
| 姿态流程 | `pose_presets/*.json` | 待机、跟随、抓取、递送等动作序列 |
| 下位机 | `lower_upper_project/.../Chassis_v2.0` | STM32 固件和底盘运动逻辑 |

## 快速复现

### 1. 克隆与连接配置

```bash
git clone https://github.com/kalun1031-dev/AGV-zhinenggaoxiao.git
cd AGV-zhinenggaoxiao
```

复制 [连接参数模板](docs/CONNECTIONS_TEMPLATE.md) 到仓库外部并填写真实 IP、串口和密码。仓库不保存私钥、WiFi 密码或 API key。

### 2. 在目标 Jetson 上构建 TensorRT engine

TensorRT engine 与 JetPack、TensorRT 版本和 GPU 架构绑定，因此仓库只分发 `.pt` 与 `.onnx`：

```bash
cd /home/<user>/agv_上位机/models
python3 build_robocom_trt.py
test -s robocom_v2_best.engine
```

### 3. 从 Windows 部署

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy_to_nano.ps1 `
  -NanoHost <NANO_IP> -NanoUser <NANO_USER>
```

部署脚本同步运行文件、模型源文件、`pose_presets/` 和操控台 `上位机/` 目录。如果 engine 尚未生成，请先完成上一步。

### 4. 启动与健康检查

```bash
ssh <NANO_USER>@<NANO_IP>
cd /home/<user>/agv_上位机
chmod +x *.sh
./start_agv.remote.sh

curl http://127.0.0.1:9090/api/status
curl http://127.0.0.1:9090/api/voice/status
tail -n 100 /tmp/trt_tcp.log
```

### 5. 启动数字孪生

```powershell
cd digital_twin_website
python digital_twin_teach.py
```

打开 `http://127.0.0.1:8181/`。仿真模式不需要真实小车；真实模式需要浏览器能够访问 Nano 的 `:9090`。

完整环境矩阵、部署顺序和验收清单见 [复现指南](docs/REPRODUCIBILITY.md)。

## 核心协议

语音帧格式：

```text
AA 55 <mode> <command_or_object_id> FB
```

| 语义 | 帧 | 行为 |
|---|---|---|
| 开启跟随 | `AA 55 00 1B FB` | 加载 `gensui.json`，启动人员居中和距离控制 |
| 原地待命 | `AA 55 00 1C FB` | 停止跟随并加载 `daiji.json` |
| 拿给我 | `AA 55 00 40 FB` | 执行 `zhuqu.json` |
| 执行抓取 | `AA 55 00 41 FB` | 执行 `zhuaqu.json` |
| 开启识别 | `AA 55 00 4B FB` | 周期性播报检测到的非人物品 |
| 识别播报 | `AA 55 00 4D FB` | 立即执行一次物品播报 |
| 查看四周 | `AA 55 00 55 FB` | 跟随姿态 + 左右旋转观察 |

REST 请求体、TensorRT TCP 帧和完整语音映射见 [API 与协议](docs/API_PROTOCOL.md)。

## 模型与数据

活跃 ONNX 模型信息：

| 项目 | 值 |
|---|---|
| 输入 | `images: [1, 3, 640, 640]` |
| 输出 | `output0: [1, 25200, 85]` |
| 类别 | 80-class COCO |
| ONNX SHA-256 | `04f0e55c26f58d17145b36045780fe1250d5bd2187543e11568e5141d05b3262` |
| PT SHA-256 | `4f180cf23ba0717ada0badd6c685026d73d48f184d00fc159c2641284b2ac0a3` |

仓库还包含历史训练数据、旧模型命名和第三方语音/ROS 资料。使用前请阅读 [模型与数据卡](docs/MODEL_AND_DATA_CARD.md)，不要把历史目录名当成当前运行模型的类别定义。

## 实验与评估

本仓库不再把无法追溯原始日志的 FPS、mAP、语音延迟写成论文结论。建议按 [实验协议](docs/EXPERIMENT_PROTOCOL.md) 在目标硬件上记录：

- TensorRT 预热后延迟分布：P50、P90、P99；
- 端到端检测更新率与丢帧率；
- REST API 往返延迟；
- 语音命令成功率和动作触发延迟；
- 人员跟随中心误差、距离代理误差和失锁恢复时间；
- 抓取流程成功率及失败类型。

实验数据应连同环境快照、模型哈希和原始 CSV 一起提交，才能用于论文或答辩。

## 仓库导航

| 路径 | 内容 |
|---|---|
| `nano_workspace/` | 当前 Nano 运行代码、模型源文件、启动脚本和真实 UI 截图 |
| `lower_upper_project/` | 上下位机、STM32、历史训练数据、PCB/机械资料 |
| `digital_twin_website/` | 数字孪生与 Web 示教系统 |
| `teach_preset_tool/` | 独立机械臂姿态工具 |
| `voice_module/` | 语音芯片、协议表、固件与厂商参考资料 |
| `pose_presets/` | 实际语音任务使用的姿态 JSON |
| `docs/` | 架构、复现、协议、模型卡与实验协议 |

## 文档

- [系统架构](docs/SYSTEM_ARCHITECTURE.md)
- [复现指南](docs/REPRODUCIBILITY.md)
- [API 与协议](docs/API_PROTOCOL.md)
- [模型与数据卡](docs/MODEL_AND_DATA_CARD.md)
- [实验协议](docs/EXPERIMENT_PROTOCOL.md)
- [安全边界](SECURITY.md)
- [贡献指南](CONTRIBUTING.md)
- [变更记录](CHANGELOG.md)

## 安全说明

这是会驱动电机和机械臂的研究原型。首次部署必须架空轮组、限制速度、准备物理急停，并在无人员进入机械臂工作空间的条件下测试。HTTP API 默认没有鉴权，只能运行在可信局域网，不能直接暴露到公网。

## 引用

推荐使用仓库中的 [CITATION.cff](CITATION.cff)。BibTeX：

```bibtex
@software{agv_embodied_intelligence_2026,
  author  = {kalun1031-dev},
  title   = {AGV Embodied Intelligence: Edge Perception, Voice Interaction and Mobile Manipulation},
  year    = {2026},
  url     = {https://github.com/kalun1031-dev/AGV-zhinenggaoxiao}
}
```

## 许可证与第三方资产

仓库原创代码以 [Unlicense](LICENSE) 发布。数据集图片、预训练模型、芯片资料、ROS 包、字体、工具和厂商示例可能适用各自许可证；顶层许可证不会自动覆盖这些第三方资产。公开再分发或论文附带材料前，请逐项核对来源与授权。

---

维护者：[`kalun1031-dev`](https://github.com/kalun1031-dev) · 研究原型，欢迎以可复现实验和硬件日志形式贡献。
