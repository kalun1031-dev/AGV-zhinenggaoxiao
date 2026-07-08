#!/bin/bash
# AGV 上位机部署脚本 — 通过 SSH 传输到 Jetson Nano
# 用法: ./deploy.sh [jetson_ip] [jetson_user]
# 默认: ./deploy.sh 192.168.137.2 kalun

JETSON_IP="${1:-192.168.137.2}"
JETSON_USER="${2:-kalun}"
TARGET_DIR="/home/${JETSON_USER}/agv_上位机"
SOURCE_DIR="$(dirname "$0")"

echo "====================================="
echo " AGV 上位机 Jetson Nano 部署工具"
echo "====================================="
echo "目标: ${JETSON_USER}@${JETSON_IP}"
echo "路径: ${TARGET_DIR}"
echo ""

# 测试 SSH 连接
echo "测试 SSH 连接..."
if ! ssh -o ConnectTimeout=5 -o BatchMode=no "${JETSON_USER}@${JETSON_IP}" "echo SSH连接成功" 2>/dev/null; then
    echo "错误: 无法连接到 Jetson Nano"
    echo "请确认:"
    echo "  1. Jetson Nano 已开机并联网"
    echo "  2. IP 地址正确: ${JETSON_IP}"
    echo "  3. 用户名正确: ${JETSON_USER}"
    exit 1
fi

# 创建目标目录
ssh "${JETSON_USER}@${JETSON_IP}" "mkdir -p ${TARGET_DIR}/HMI"

# 部署核心 Python 文件
echo ""
echo "部署核心文件..."
CORE_FILES=(
    "main.py"
    "model.py"
    "presenter.py"
    "stm32.py"
    "robocal.py"
    "ZDT.py"
    "video_processor.py"
    "video_window.py"
    "task.py"
    "matter_params.py"
    "positional_PID.py"
    "miku.png"
)

for f in "${CORE_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}/${f}" ]; then
        scp -q "${SOURCE_DIR}/${f}" "${JETSON_USER}@${JETSON_IP}:${TARGET_DIR}/"
        echo "  ✓ ${f}"
    else
        echo "  ✗ ${f} (文件不存在，跳过)"
    fi
done

# 部署 HMI 目录
echo ""
echo "部署 HMI 文件..."
HMI_FILES=(
    "hmi_view.py"
    "hmi_view.ui"
    "QtMyWidgets.py"
    "Ui_hmi_view.py"
)

for f in "${HMI_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}/HMI/${f}" ]; then
        scp -q "${SOURCE_DIR}/HMI/${f}" "${JETSON_USER}@${JETSON_IP}:${TARGET_DIR}/HMI/"
        echo "  ✓ HMI/${f}"
    else
        echo "  ✗ HMI/${f} (文件不存在，跳过)"
    fi
done

# 部署脚本文件
echo ""
echo "部署脚本文件..."
for f in "run.sh" "setup_jetson.sh"; do
    if [ -f "${SOURCE_DIR}/${f}" ]; then
        scp -q "${SOURCE_DIR}/${f}" "${JETSON_USER}@${JETSON_IP}:${TARGET_DIR}/"
        ssh "${JETSON_USER}@${JETSON_IP}" "chmod +x ${TARGET_DIR}/${f}"
        echo "  ✓ ${f} (已赋予执行权限)"
    fi
done

echo ""
echo "====================================="
echo " 文件传输完成！"
echo "====================================="
echo ""
echo "接下来请在 Jetson Nano 上执行:"
echo "  ssh ${JETSON_USER}@${JETSON_IP}"
echo "  cd ${TARGET_DIR}"
echo "  ./setup_jetson.sh   # 首次部署需安装依赖"
echo "  ./run.sh            # 启动上位机"
