#!/bin/bash
# AGV 上位机 Jetson Nano 启动脚本
# 用法: ./run.sh

# 切换到脚本所在目录
cd "$(dirname "$0")" || exit 1

# conda 环境
CONDA_ENV="$HOME/miniforge3/envs/agv"
PYTHON="${CONDA_ENV}/bin/python"

# 设置 DISPLAY
if [ -z "$DISPLAY" ]; then
    export DISPLAY=:0
fi

# 修复 libgomp TLS 问题
export LD_PRELOAD="${CONDA_ENV}/lib/libgomp.so.1:${LD_PRELOAD}"

# === 视觉配置 ===
# YOLO 模型路径 (比赛模式; 不设则降级到 HSV)
export AGV_YOLO_MODEL="${AGV_YOLO_MODEL:-$HOME/agv_上位机/models/best.pt}"
# 检测模式: yolo / hsv / auto
export AGV_DETECT_MODE="${AGV_DETECT_MODE:-auto}"

# === 串口配置 ===
# STM32 底盘主控 (CH340直连Nano)
export AGV_STM32_PORT="${AGV_STM32_PORT:-/dev/ttyUSB3}"

# 4个步进电机各占一个 TTL 转 USB（独立端口模式）
export AGV_PORT_M1="${AGV_PORT_M1:-/dev/ttyUSB0}"
export AGV_PORT_M2="${AGV_PORT_M2:-/dev/ttyUSB1}"
# M3/M4 后续扩展时取消注释
# export AGV_PORT_M3="${AGV_PORT_M3:-/dev/ttyUSB3}"
# export AGV_PORT_M4="${AGV_PORT_M4:-/dev/ttyACM0}"

# 摄像头索引
export AGV_CAM_MAIN="${AGV_CAM_MAIN:-0}"
export AGV_CAM_QR="${AGV_CAM_QR:-0}"

# 串口权限
for p in "$AGV_STM32_PORT" "$AGV_PORT_M1" "$AGV_PORT_M2" "$AGV_PORT_M3" "$AGV_PORT_M4"; do
    [ -n "$p" ] && [ -e "$p" ] && sudo chmod 666 "$p" 2>/dev/null
done

echo "=== AGV 上位机启动 ==="
echo "Python:  $($PYTHON --version)"
echo "YOLO:    $AGV_YOLO_MODEL"
echo "模式:    $AGV_DETECT_MODE"
echo "STM32:   $AGV_STM32_PORT"
echo "电机M1:  $AGV_PORT_M1"
echo "电机M2:  $AGV_PORT_M2"
echo "电机M3:  ${AGV_PORT_M3-(未配置)}"
echo "电机M4:  ${AGV_PORT_M4-(未配置)}"
echo "摄像头:  $AGV_CAM_MAIN"

exec "$PYTHON" main.py
