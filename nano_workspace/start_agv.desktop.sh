#!/bin/bash
# AGV 启动脚本 (模块化版) — 2025-06-29

export DISPLAY=:0
export QT_QPA_PLATFORM=xcb
export QT_QPA_PLATFORM_PLUGIN_PATH=/home/kalun/miniforge3/envs/agv/lib/qt6/plugins

export LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu/tegra:/usr/lib/aarch64-linux-gnu:$LD_LIBRARY_PATH
export CUDA_HOME=/usr/local/cuda
export PATH=/usr/local/cuda/bin:$PATH

export OPENCV_VIDEOIO_PRIORITY_V4L2=100
export OMP_NUM_THREADS=2
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1

LOCK=/tmp/agv_start.lock
exec 9>"$LOCK"
if ! flock -n 9; then
    echo "[AGV] start_agv 已在运行，退出重复启动"
    exit 0
fi

xhost + 2>/dev/null || true
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true
xset s noblank 2>/dev/null || true

chmod 666 /dev/ttyUSB0 /dev/ttyUSB1 /dev/ttyCH343USB? 2>/dev/null || true

# 清理旧进程
pkill -f '/home/kalun/agv_上位机/上位机/main.py' 2>/dev/null || true
pkill -f trt_yolo_server.py 2>/dev/null || true
pkill -f nano_agent.py 2>/dev/null || true
pkill -f voice_agent.py 2>/dev/null || true
sleep 2

# 1. 启动 nano_agent (硬件控制 API)
echo "[AGV] 启动 nano_agent..."
cd /home/kalun/agv_上位机
(
  exec 9>&-
  nohup /home/kalun/miniforge3/envs/agv/bin/python /home/kalun/agv_上位机/nano_agent.py 9090 \
    > /tmp/nano_agent.log 2>&1
) &
sleep 3

# 1b. 启动语音模块桥接
echo "[AGV] 启动 voice_agent..."
(
  exec 9>&-
  AGV_STM32_PORT=/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A9X7W33T-if00-port0 \
  AGV_VOICE_PORT=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 \
  AGV_DETECTION_FILE=/tmp/agv_yolo_latest.json \
  nohup /home/kalun/miniforge3/envs/agv/bin/python /home/kalun/agv_上位机/voice_agent.py \
    > /tmp/voice_agent.log 2>&1
) &

# 2. 启动 TensorRT YOLO 推理服务
cd /home/kalun/agv_上位机
echo "[AGV] 启动 TRT YOLO..."
(
  exec 9>&-
  TRT_ENGINE_PATH=/home/kalun/agv_上位机/models/yolov5n_ruikang.engine \
  TRT_PORT=9999 \
  nohup /usr/bin/python3.6 -u /home/kalun/agv_上位机/trt_yolo_server.py \
    > /tmp/trt_tcp.log 2>&1
) &
TRT_PID=$!

# 3. 等待 TRT 就绪
for i in $(seq 1 20); do
    grep -qi "listening on" /tmp/trt_tcp.log 2>/dev/null && break
    sleep 1
done

# 4. 启动模块化上位机
export PYTHONPATH=/home/kalun/agv_上位机/上位机:/home/kalun/agv_上位机
cd /home/kalun/agv_上位机/上位机
echo "[AGV] 启动 AGV 操控台..."
exec /home/kalun/miniforge3/envs/agv/bin/python /home/kalun/agv_上位机/上位机/main.py
