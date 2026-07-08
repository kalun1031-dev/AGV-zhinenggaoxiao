# 只用 HON WiFi 连接

USB 一拔就断，通常有三种原因：

1. Nano 没有接入 `HON` WiFi，而是通过 USB 网卡在通信。
2. Nano 上没有运行 `9090` 端口的 `nano_agent.py`。
3. USB 线同时在给 Nano 或底盘供电，拔掉后 Nano/车端掉电。

## Nano 上执行

把本目录复制到 Jetson Nano 后，在 Nano 终端运行：

```bash
cd ~/jeston\ nano
chmod +x start_nano_agent.sh install_nano_agent_service.sh
./start_nano_agent.sh
```

看到类似：

```text
WiFi IP: http://192.168.x.x:9090
```

然后在 Windows 网页左上角 `Nano API` 填这个地址，点 `应用`。

## 设置开机自启

```bash
cd ~/jeston\ nano
./install_nano_agent_service.sh
```

查看状态：

```bash
systemctl status agv-nano-agent --no-pager
```

## Nano 连接 HON WiFi

桌面系统可以直接点右上角 WiFi 连接 `HON`。

命令行可用：

```bash
nmcli dev wifi list
nmcli dev wifi connect "HON" password "你的WiFi密码"
ip addr show wlan0
```

## Windows 网页端

打开：

```text
http://127.0.0.1:8181/
```

点左上角 `自动检测`。如果扫不到，就手动填：

```text
http://Nano的WiFi_IP:9090
```

再点 `应用`。

## 拔 USB 前确认

在 Windows PowerShell 测试：

```powershell
Invoke-WebRequest http://Nano的WiFi_IP:9090/api/status -UseBasicParsing
```

能返回 JSON 后，再拔 USB。  
如果拔 USB 后 Nano 断电，说明 USB 是供电线，需要给 Nano/底盘单独供电。
