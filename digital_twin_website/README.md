# AGV 数字孪生示教系统

这是一个独立运行的数字孪生 + Web 示教器系统，默认不依赖硬件，启动后即可在浏览器里仿真 AGV 运动、机械臂、舵机和示教流程。

## 启动

双击：

```bat
start.bat
```

或在当前目录运行：

```bat
python digital_twin_teach.py
```

浏览器打开：

```text
http://127.0.0.1:8181
```

## 只用 HON WiFi 连接

可以。电脑和 Jetson Nano 都连接到同一个 `HON` WiFi 后：

1. 把 `C:\Users\kalun\Documents\jeston nano` 里的 `nano_agent.py` 复制到 Jetson Nano。
2. 在 Jetson 上运行 `nano_agent.py`，默认端口 `9090`：

```bash
cd ~/jeston\ nano
python3 nano_agent.py --host 0.0.0.0 --port 9090
```

或者设置开机自启：

```bash
chmod +x install_nano_agent_service.sh
./install_nano_agent_service.sh
```

2. 在电脑浏览器打开本系统。
3. 页面会自动扫描同一 WiFi 下的 `9090` 端口，找到车端后自动切到 `真实` 模式。
4. 如果没有自动找到，点击左上角 `自动检测` 重扫。
5. 也可以手动把 `Nano API` 填成 Jetson 的地址，例如：

```text
http://192.168.x.x:9090
```

6. 点 `应用`。

这样电脑到 Jetson 之间只走 WiFi，不需要 USB 线。

如果当前地址是下面这种：

```text
http://192.168.137.2:9090
```

这通常是 USB/Windows 共享网络段，不是独立 WiFi。拔 USB 后要改成 Nano 在 `HON` WiFi 下的 IP，例如：

```text
http://192.168.1.23:9090
```

注意：如果要控制真实底盘和机械臂，Jetson 到 STM32/电机驱动之间仍需要车上已有串口/USB-UART/板间连接。纯数字孪生仿真模式不需要任何硬件。

如果拔掉 USB 后 Nano 直接断电，说明 USB 正在供电，需要给 Nano/底盘单独供电；WiFi 只能解决网络通信，不能替代供电。

## 文件

- `digital_twin_teach.py`：后端服务、数字孪生状态机、示教程序管理、真实 Nano 代理。
- `digital_twin_teach.html`：Web 控制台。
- `start.bat`：Windows 启动脚本。
- `teach_programs/`：保存的示教程序目录，首次保存时自动生成。
