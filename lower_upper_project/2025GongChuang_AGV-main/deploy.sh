#!/bin/bash
# AGV 上位机部署脚本 —— 将 Windows 开发的代码同步到 Jetson Nano
# 用法: ./deploy.sh [NANO_IP]
# 默认 IP: 192.168.137.2 (USB 直连)

NANO_IP="${1:-192.168.9.196}"
NANO_USER="${AGV_SSH_USER:-kalun}"
REMOTE_DIR="/home/${NANO_USER}/agv_上位机/上位机"

echo "=== 部署 AGV 上位机到 ${NANO_USER}@${NANO_IP} ==="

# 源文件目录
SRC_DIR="$(dirname "$0")/程序/上位机/上位机"
if [ ! -d "$SRC_DIR" ]; then
    SRC_DIR="$(dirname "$0")/程序/上位机"
fi

echo "源目录: $SRC_DIR"
echo "目标: ${NANO_USER}@${NANO_IP}:${REMOTE_DIR}"
echo ""

# 检查 SSH 连接
ssh -o ConnectTimeout=5 "${NANO_USER}@${NANO_IP}" "echo SSH 连接成功" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "错误: 无法连接到 ${NANO_IP}"
    echo "请确保 Jetson Nano 已开机并连接"
    echo "可用 IP:"
    echo "  USB:  192.168.137.2"
    echo "  WiFi: 10.122.35.196 (iQOO13 热点)"
    exit 1
fi

# 创建远程目录
ssh "${NANO_USER}@${NANO_IP}" "mkdir -p ${REMOTE_DIR}"

# 同步文件
echo "正在同步文件..."
scp "${SRC_DIR}/"*.py "${NANO_USER}@${NANO_IP}:${REMOTE_DIR}/"

if [ $? -eq 0 ]; then
    echo ""
    echo "=== 部署完成 ==="
    echo "远程路径: ${REMOTE_DIR}"
    echo ""
    echo "在 Nano 上手动启动:"
    echo "  ssh ${NANO_USER}@${NANO_IP}"
    echo "  cd ${REMOTE_DIR}"
    echo "  ../start_agv.sh"
    echo ""
    echo "或 SSH后执行:"
    echo "  source ~/miniforge3/etc/profile.d/conda.sh"
    echo "  conda activate agv"
    echo "  cd ${REMOTE_DIR}"
    echo "  python main.py"
else
    echo "部署失败!"
    exit 1
fi
