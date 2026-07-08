#!/bin/bash
# AGV Web 示教系统启动脚本 v2.0 — SSH 直连版
# 用法: ./start_teach.sh [端口号]
# 默认端口: 8080
#
# 环境变量配置:
#   AGV_SSH_HOST=Nano_IP      (默认: 10.33.245.196)
#   AGV_SSH_USER=username     (默认: kalun)
#   AGV_SSH_PASSWORD=password (无默认值，需自行设置)

PORT=${1:-8080}

echo "============================================"
echo "  AGV Web 示教系统 v2.0"
echo "  SSH 直连版"
echo "============================================"
echo ""

# 检查 Python
PYTHON=$(command -v python3 || command -v python)
if [ -z "$PYTHON" ]; then
    echo "[错误] 未找到 Python"
    exit 1
fi
echo "[OK] Python: $($PYTHON --version)"

# 检查依赖
echo ""
echo "[检查] 依赖..."

# Flask
$PYTHON -c "import flask" 2>/dev/null || {
    echo "[安装] Flask..."
    pip install flask -q
}

# paramiko (SSH)
$PYTHON -c "import paramiko" 2>/dev/null || {
    echo "[安装] paramiko (SSH)..."
    pip install paramiko -q
}

# flask-cors (可选)
$PYTHON -c "import flask_cors" 2>/dev/null || {
    pip install flask-cors -q 2>/dev/null
}

echo "[OK] 依赖检查完成"
echo ""

# 读取 SSH 配置
SSH_HOST="${AGV_SSH_HOST:-10.33.245.196}"
SSH_USER="${AGV_SSH_USER:-kalun}"
SSH_PASSWORD="${AGV_SSH_PASSWORD:-}"

echo "[SSH] 目标: $SSH_USER@$SSH_HOST"
echo ""

# 检查 nano_agent.py 是否存在
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/nano_agent.py" ]; then
    echo "[OK] nano_agent.py 就绪"
else
    echo "[警告] nano_agent.py 不存在，将自动从服务器上传到 Nano"
fi

# 检查 teach_pendant.html
if [ -f "$SCRIPT_DIR/teach_pendant.html" ]; then
    echo "[OK] teach_pendant.html 就绪"
else
    echo "[错误] teach_pendant.html 不存在"
    exit 1
fi

echo ""
echo "============================================"
echo "  启动服务器..."
echo ""
echo "  SSH 连接:   ssh $SSH_USER@$SSH_HOST"
echo "  Nano 代理:  http://$SSH_HOST:9090"
echo "  本机端口:   $PORT"
echo ""
echo "  局域网访问: http://<本机IP>:$PORT"
echo "  本地访问:   http://127.0.0.1:$PORT"
echo ""
echo "  按 Ctrl+C 停止服务器"
echo "============================================"
echo ""

# 切换到脚本所在目录
cd "$SCRIPT_DIR"

# 启动服务器
exec $PYTHON teach_pendant_server.py $PORT
