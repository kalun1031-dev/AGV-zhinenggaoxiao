# AGV 智能高效项目复现仓库

这是一个开发 AGV 实战开源项目，面向仓储与家庭服务。

本仓库用于把当前 AGV 项目交给新的 agent 后，尽量按步骤直接复现现在的系统。

## 目录说明

- `nano_workspace/`：当前 Jetson Nano 上实际运行相关文件，包括 `nano_agent.py`、`voice_agent.py`、YOLO/TensorRT 服务、启动脚本、调试说明。
- `lower_upper_project/2025GongChuang_AGV-main/`：正式上下位机工程，包含 STM32 下位机、上位机、机械臂/底盘历史工程和资料。
- `digital_twin_website/`：数字孪生网页系统，对应原路径 `C:\Users\kalun\Desktop\AGV_Digital_Twin_Website`。
- `teach_preset_tool/`：示教器/机械臂预设工具，对应原路径 `C:\Users\kalun\Desktop\yushe`。
- `pose_presets/`：桌面独立姿态流程文件，包括 `daiji.json`、`gensui.json`、`zhuqu.json`、`geiwo.json`、`zhuaqu.json`。
- `voice_module/`：语音模块资料和当前语音命令词表。
- `docs/`：复现说明、连接信息、敏感信息、故障排查。
- `scripts/`：部署和打包辅助脚本。

## 当前硬件拓扑

- 电脑和 Nano 可通过同一 WiFi `HON` 或 USB 网络连接。
- Nano SSH/API 参数模板见 `docs/CONNECTIONS_TEMPLATE.md`，真实密码和 API key 不提交到本仓库。
- Nano API 默认端口：`9090`。
- 数字孪生网页默认本机端口：`8181`。
- 示教器辅助工具默认本机端口：`8091`。
- 语音模块接在 Nano USB 上，Nano 通过 `voice_agent.py` 监听串口命令。
- STM32/底盘控制板通过 USB 串口接 Nano。

## 快速复现顺序

1. 克隆仓库到 Windows 电脑。
2. 复制 `docs/CONNECTIONS_TEMPLATE.md` 为自己的私密连接文档，填写 Nano IP、SSH 密码、端口路径。
3. 在 Nano 上确认基础目录存在：

   ```bash
   mkdir -p /home/kalun/agv_上位机
   ```

4. 在 Windows 仓库根目录执行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\deploy_to_nano.ps1 -NanoHost 192.168.9.196
   ```

5. SSH 到 Nano，启动 AGV 服务：

   ```bash
   ssh kalun@192.168.9.196
   cd /home/kalun/agv_上位机
   ./start_agv.remote.sh
   ```

6. 验证 Nano API：

   ```bash
   curl http://127.0.0.1:9090/api/status
   curl http://127.0.0.1:9090/api/voice/status
   ```

7. 启动数字孪生网页：

   ```powershell
   cd .\digital_twin_website
   npm install
   npm run dev
   ```

   浏览器打开页面提示的地址，通常为 `http://127.0.0.1:8181/`。

8. 启动示教器：

   ```powershell
   cd .\teach_preset_tool
   .\start.bat
   ```

   浏览器打开 `http://127.0.0.1:8091/`。

## 语音功能对应

当前语音表位于：

```text
voice_module/AGV语音命令词协议列表_官方例程格式版.xlsx
```

重要协议：

- `AA 55 00 1B FB`：开启跟随。
- `AA 55 00 1C FB`：原地待命/关闭跟随。
- `AA 55 00 4B FB`：开启识别，检测到物品后自动被动播报。
- `AA 55 00 4C FB`：关闭识别。
- `AA 55 00 4D FB`：立即识别播报一次。
- `AA 55 FF 01~4F FB`：YOLO COCO 物品被动播报，人除外。
- `AA 55 FF 80 FB`：没有识别到物品。

Nano 端由 `nano_workspace/voice_agent.py` 负责串口解析、跟随、识别播报、示教命令和姿态流程触发。

语音触发的姿态文件保存在：

```text
pose_presets/
```

运行 `scripts/deploy_to_nano.ps1` 时会同步到 Nano：

```text
/home/kalun/agv_上位机/poses/
```

## 下位机/上位机

正式工程使用：

```text
lower_upper_project/2025GongChuang_AGV-main/
```

其中 STM32 下位机工程在该目录内的 `Chassis_v2.0` 相关子目录中。Keil 工程、源文件、历史 zip、上位机 Python 文件均保留。

## 大文件说明

当前仓库内单文件最大约 75MB，未超过 GitHub 100MB 单文件限制。如果后续新增模型或数据集超过 100MB，请用：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\split_large_file.ps1 -InputPath "path\to\large.file"
```

生成分卷后再提交。

## 注意

本仓库是不带密钥版本，不包含真实 SSH/WiFi/API 密钥。部署时请通过本机环境变量或私密文档补齐。
