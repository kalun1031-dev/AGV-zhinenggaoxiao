# 新 agent 复现流程

## 1. Windows 侧准备

1. 克隆仓库。
2. 打开 `docs/CONNECTIONS_TEMPLATE.md`，在本机私密副本里填入真实连接参数。
3. 确认电脑能 SSH 到 Nano：

```powershell
ssh kalun@192.168.9.196
```

4. 部署 Nano 运行文件：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy_to_nano.ps1 -NanoHost 192.168.9.196
```

该脚本会同步：

- `nano_workspace/` 中的运行脚本和模型目录。
- `pose_presets/` 中的 `daiji.json`、`gensui.json`、`zhuqu.json`、`geiwo.json`、`zhuaqu.json` 到 Nano 的 `/home/kalun/agv_上位机/poses/`。

## 2. Nano 侧启动

```bash
ssh kalun@192.168.9.196
cd /home/kalun/agv_上位机
chmod +x *.sh
./start_agv.remote.sh
```

若需要手动启动：

```bash
cd /home/kalun/agv_上位机
nohup env AGV_STM32_PORT=/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A9X7W33T-if00-port0 \
  /home/kalun/miniforge3/envs/agv/bin/python ./nano_agent.py > /tmp/nano_agent.log 2>&1 &

nohup env AGV_STM32_PORT=/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A9X7W33T-if00-port0 \
  AGV_VOICE_PORT=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 \
  AGV_DETECTION_FILE=/tmp/agv_yolo_latest.json \
  /home/kalun/miniforge3/envs/agv/bin/python ./voice_agent.py > /tmp/voice_agent.log 2>&1 &
```

## 3. 验证

```bash
curl http://127.0.0.1:9090/api/status
curl http://127.0.0.1:9090/api/voice/status
tail -n 100 /tmp/nano_agent.log
tail -n 100 /tmp/voice_agent.log
```

## 4. 语音模块验证

说唤醒词后测试：

- `开启跟随`
- `原地待命`
- `开启识别`
- `识别播报`

如果没有反应，检查：

```bash
curl http://127.0.0.1:9090/api/voice/status
```

重点字段：

- `online`
- `heard`
- `raw_frames`
- `last_raw`
- `last_id`
- `last_action`
- `last_result`
- `last_broadcast_frame`

## 5. YOLO 验证

```bash
cat /tmp/agv_yolo_latest.json
```

有非人物品时，开启识别后语音代理会发送：

```text
AA 55 FF <class_id> FB
```

例如杯子：

```text
AA 55 FF 29 FB
```

## 6. 常见问题

- 跟随可用但识别播报没声音：先确认语音固件使用 `voice_module/AGV语音命令词协议列表_官方例程格式版.xlsx` 生成。
- `last_broadcast_frame` 有值但模块不播：说明 Nano 已发帧，问题在语音模块固件或串口接收协议。
- `last_broadcast_frame` 为空：说明没有触发识别播报，检查 `last_action` 和 YOLO JSON。
- YOLO JSON 空：检查摄像头和 TensorRT 服务。
- `开启跟随`、`原地待命` 或抓取流程没动作：检查 Nano 上 `/home/kalun/agv_上位机/poses/` 是否有对应 JSON。
