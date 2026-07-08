#!/bin/bash
# === AGV Complete Startup ===

# Kill old processes
pkill -f trt_yolo 2>/dev/null
pkill -f 'python.*main.py' 2>/dev/null
sleep 2

# Ensure libxcb-cursor fix
if [ ! -f ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0.conda ]; then
    mv ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0 ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0.conda 2>/dev/null
    cp /usr/lib/aarch64-linux-gnu/libxcb-cursor.so.0.0.0 ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0.0.0 2>/dev/null
    ln -sf ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0.0.0 ~/miniforge3/envs/agv/lib/libxcb-cursor.so.0 2>/dev/null
fi

# Start TRT server
export TRT_ENGINE_PATH=/home/kalun/agv_上位机/models/robocom_v2_best.engine
export TRT_PORT=9999
nohup /usr/bin/python3.6 -u /home/kalun/agv_上位机/trt_yolo_server.py > /tmp/trt_tcp.log 2>&1 &
TRT_PID=$!
echo "TRT PID: $TRT_PID"

# Wait for TRT
for i in $(seq 1 15); do
    sleep 1
    if ss -tlnp 2>/dev/null | grep -q 9999; then
        echo "TRT ready after ${i}s"
        break
    fi
done

# Restart nodm (to restart AGV)
if [ -n "${AGV_SUDO_PASSWORD:-}" ]; then
    echo "$AGV_SUDO_PASSWORD" | sudo -S -p '' systemctl restart nodm 2>/dev/null
else
    sudo -n systemctl restart nodm 2>/dev/null || echo "[WARN] set AGV_SUDO_PASSWORD to restart nodm automatically"
fi
echo "nodm restarted"
