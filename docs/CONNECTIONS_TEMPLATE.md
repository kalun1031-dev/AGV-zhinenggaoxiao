# 连接参数模板

> 这是不带密钥的公开模板。真实密码、API key、WiFi 密码、代理 key 请通过环境变量、私密文档或部署机器本地配置提供，不要提交到本仓库。

## Nano 登录

- 用户名：`<NANO_USER>`
- SSH 密码：`<NANO_PASSWORD>`
- WiFi SSID：`<WIFI_SSID>`
- Nano WiFi IP：`<NANO_WIFI_IP>`
- Nano USB IP：`<NANO_USB_IP>`
- SSH：

```bash
ssh <NANO_USER>@<NANO_IP>
```

## Nano API

```text
http://<NANO_IP>:9090
http://127.0.0.1:9090  # Nano 本机
```

关键接口：

- `GET /api/status`
- `GET /api/voice/status`
- `POST /api/wheel/stop`
- `POST /api/wheel/jog`
- `POST /api/arm/home`
- `POST /api/arm/jog_rel`
- `POST /api/arm/movej`
- `POST /api/servo`
- `POST /api/light`

## Nano 稳定串口路径

语音模块：

```text
/dev/serial/by-id/<VOICE_SERIAL_ID>
```

STM32/FTDI：

```text
/dev/serial/by-id/<STM32_SERIAL_ID>
```

CH343 机械臂电机常见路径：

```text
/dev/ttyCH343USB0
/dev/ttyCH343USB1
/dev/ttyCH343USB2
/dev/ttyCH343USB3
```

## 本机服务端口

- 数字孪生网页：`http://127.0.0.1:8181/`
- 示教器：`http://127.0.0.1:8091/`

## OpenAI/image2 中转信息

```text
Base URL: <OPENAI_COMPATIBLE_BASE_URL>
Key: <OPENAI_API_KEY>
```

## GitHub 目标仓库

```text
https://github.com/kalun1031-dev/AGV-zhinenggaoxiao
```
