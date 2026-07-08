#!/bin/bash
# AGV 上位机 Jetson Nano 环境配置脚本
# 用法: chmod +x setup_jetson.sh && ./setup_jetson.sh

set -e

echo "====================================="
echo " AGV 上位机 Jetson Nano 环境配置"
echo "====================================="

# 检查是否为 Jetson Nano
if [ -f /proc/device-tree/model ]; then
    MODEL=$(tr -d '\0' < /proc/device-tree/model)
    echo "检测到设备: $MODEL"
else
    echo "警告: 无法检测到 Jetson 设备型号"
fi

# 更新软件源
echo ""
echo "[1/5] 更新软件包列表..."
sudo apt-get update -qq

# 安装系统依赖
echo ""
echo "[2/5] 安装系统依赖..."
sudo apt-get install -y -qq \
    libzbar0 \
    python3-pip \
    python3-dev \
    zlib1g-dev \
    libjpeg-dev \
    libfreetype6-dev

# 检查 OpenCV (Jetson Nano 自带 CUDA 优化版，不从 pip 安装)
echo ""
echo "[3/5] 检查 OpenCV..."
python3 -c "import cv2; print('OpenCV 版本:', cv2.__version__)" 2>/dev/null && \
    echo "OpenCV 已安装 (系统自带)" || \
    echo "警告: OpenCV 未安装，请检查 JetPack 安装"

# 检查 numpy
python3 -c "import numpy; print('NumPy 版本:', numpy.__version__)" 2>/dev/null && \
    echo "NumPy 已安装" || \
    { echo "安装 NumPy..."; pip3 install numpy; }

# 安装 Python 依赖
echo ""
echo "[4/5] 安装 Python 依赖..."
pip3 install --upgrade pip -q
pip3 install pyserial pyzbar PySide6

# 验证依赖
echo ""
echo "[5/5] 验证安装..."
PASS=1

check_module() {
    python3 -c "import $1" 2>/dev/null && echo "  ✓ $1" || { echo "  ✗ $1 安装失败!"; PASS=0; }
}

check_module "cv2"
check_module "numpy"
check_module "serial"
check_module "pyzbar.pyzbar"
check_module "PySide6"
check_module "PySide6.QtWidgets"

echo ""
if [ $PASS -eq 1 ]; then
    echo "====================================="
    echo " 环境配置完成，所有依赖就绪！"
    echo "====================================="
    echo ""
    echo "启动方式:"
    echo "  cd ~/agv_上位机 && ./run.sh"
else
    echo "====================================="
    echo " 部分依赖安装失败，请检查后重试"
    echo "====================================="
    exit 1
fi
