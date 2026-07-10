# 复现指南

本指南把“能克隆仓库”与“能驱动真实机器人”分开验收。先完成离线检查，再逐层接入摄像头、语音、STM32 和机械臂。

## 1. 复现层级

| 层级 | 所需硬件 | 验收目标 |
|---|---|---|
| R0 文档/静态检查 | 普通 PC | 仓库检查脚本、JSON、Python 语法通过 |
| R1 数字孪生 | 普通 PC | `:8181` 启动，仿真控制与示教程序可用 |
| R2 边缘视觉 | Jetson Nano + camera | engine 构建成功，`:9999` 返回检测 JSON |
| R3 硬件 API | R2 + STM32/arm serial | `:9090` 状态可读，受控点动可用 |
| R4 语音任务 | R3 + CI1302 module | 命令帧触发跟随、播报和姿态流程 |

## 2. 已知环境假设

当前启动脚本体现的环境，而不是通用最低配置：

- Jetson Nano 4 GB，JetPack 4.x 系列；
- TensorRT 服务由系统 Python 3.6 启动；
- UI/API 由 `/home/<user>/miniforge3/envs/agv/bin/python` 启动；
- CUDA 路径 `/usr/local/cuda`；
- Nano 工作目录 `/home/<user>/agv_上位机`；
- HTTP API `9090`，TensorRT TCP `9999`，数字孪生 `8181`；
- 语音串口 115200 baud。

由于 JetPack、TensorRT、PyCUDA 和 NumPy ABI 强相关，不建议在未记录版本的环境里直接升级单个包。

## 3. 获取代码与记录版本

```bash
git clone https://github.com/kalun1031-dev/AGV-zhinenggaoxiao.git
cd AGV-zhinenggaoxiao
git rev-parse HEAD
```

把 commit hash 写入实验记录。连接参数使用 `docs/CONNECTIONS_TEMPLATE.md` 的仓库外副本，不提交真实密码或 key。

## 4. R0：静态检查

```bash
python scripts/repo_quality_check.py
python -m py_compile \
  nano_workspace/nano_agent.py \
  nano_workspace/voice_agent.py \
  nano_workspace/trt_yolo_server.py
```

预期：命令退出码为 0，且不生成需要提交的文件。

## 5. R1：数字孪生

Windows：

```powershell
cd digital_twin_website
python digital_twin_teach.py
```

浏览器访问 `http://127.0.0.1:8181/`。在没有 Nano 时使用仿真模式，至少验证：

1. 底盘方向命令能改变虚拟状态；
2. 机械臂关节输入能更新；
3. 一个程序可以保存多个步骤并按顺序回放；
4. 页面刷新后程序文件仍可读取。

## 6. R2：构建与验证 TensorRT

先把 `nano_workspace/models/` 同步到 Nano。仓库不分发 `.engine`，因为 engine 与目标平台绑定。

```bash
cd /home/<user>/agv_上位机/models
python3 -c "import tensorrt, pycuda.driver, numpy; print(tensorrt.__version__, numpy.__version__)"
python3 build_robocom_trt.py
ls -lh robocom_v2_best.engine
sha256sum robocom_v2_best.onnx robocom_v2_best.engine
```

模型图应满足：

```text
input  images  [1, 3, 640, 640]
output output0 [1, 25200, 85]
```

启动服务：

```bash
ENGINE_PATH=/home/<user>/agv_上位机/models/robocom_v2_best.engine \
NAMES_PATH=/home/<user>/agv_上位机/models/coco.names \
python3 /home/<user>/agv_上位机/trt_yolo_server.py --host 127.0.0.1 --port 9999
```

看到 `YOLO TRT server listening on 127.0.0.1:9999` 才算服务就绪。

## 7. R3：部署硬件 API

Windows 主机：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy_to_nano.ps1 `
  -NanoHost <NANO_IP> -NanoUser <NANO_USER> -RemoteDir /home/<user>/agv_上位机
```

脚本同步 Nano 服务、模型源文件、姿态 JSON，以及 `start_agv.remote.sh` 所需的 `上位机/main.py` 运行目录。

Nano 上确认稳定串口名：

```bash
ls -l /dev/serial/by-id/
ls -l /dev/ttyCH343USB*
```

不要只依赖 `/dev/ttyUSB0` 的枚举顺序。优先在环境变量中使用 `/dev/serial/by-id/...`。

启动：

```bash
cd /home/<user>/agv_上位机
./start_agv.remote.sh
```

健康检查：

```bash
curl -fsS http://127.0.0.1:9090/api/status
curl -fsS http://127.0.0.1:9090/api/voice/status
ss -ltnp | grep -E ':9090|:9999'
tail -n 100 /tmp/nano_agent.log
tail -n 100 /tmp/trt_tcp.log
tail -n 100 /tmp/voice_agent.log
```

## 8. 首次运动测试顺序

1. 架空轮组并断开机械臂负载；
2. 调用 `/api/wheel/stop`，确认停止命令可达；
3. 以最低速度单轮点动 M1-M4；
4. 再测试前后、横移和旋转；
5. 机械臂先回零，再以小步数测试 J1-J4；
6. 最后接入语音跟随与抓取流程。

每一步失败都应停止，不要通过连续重发命令掩盖串口或方向配置错误。

## 9. R4：语音与任务验收

```bash
curl http://127.0.0.1:9090/api/voice/status
cat /tmp/agv_yolo_latest.json
```

依次验证：`开启识别`、`识别播报`、`开启跟随`、`原地待命`、`拿给我`、`执行抓取`。检查状态字段：

- `last_raw` / `last_id`：语音帧是否到达；
- `last_action` / `last_result`：任务是否被调度；
- `last_broadcast_frame`：被动播报帧是否发出；
- `follow_enabled` / `last_follow_note`：跟随状态和控制动作。

## 10. 环境快照

论文实验前保存：

```bash
git rev-parse HEAD
uname -a
cat /etc/nv_tegra_release
python3 --version
python3 -c "import tensorrt, numpy; print(tensorrt.__version__, numpy.__version__)"
sha256sum models/robocom_v2_best.onnx models/robocom_v2_best.engine
```

同时记录摄像头型号、分辨率、曝光、供电、串口映射、环境变量和机械结构参数。

## 11. 不包含的内容

- 真实 SSH/WiFi/API 密钥；
- 可跨设备使用的 TensorRT engine；
- 可作为论文结论的原始 benchmark CSV；
- 对第三方数据和厂商资料的统一再授权。
