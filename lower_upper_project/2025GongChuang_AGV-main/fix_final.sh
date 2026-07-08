#!/bin/bash
# === AGV 终极修复 ===

# 1. 修复 main.py
cat > ~/agv_上位机/main.py << 'PYEOF'
import sys, os
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
os.environ["QT_QPA_PLATFORM"] = "xcb"

from PySide6.QtWidgets import QApplication
import cv2, numpy as np, time, threading
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"

from presenter import AppPresenter
from task import TaskProcessor

exit_program = False

def main():
    global exit_program
    app = QApplication(sys.argv)
    presenter = AppPresenter()
    tp = TaskProcessor(presenter)
    presenter.vision.start()
    presenter.arm.start()
    tp.start_background_tasks()
    presenter.view.show()
    tp.start_main_tasks()
    presenter.add_log("主窗口已显示，任务已启动")
    def on_close():
        global exit_program
        exit_program = True
        tp.stop_main_tasks()
        tp.stop_background_tasks()
        presenter.shutdown()
        cv2.destroyAllWindows()
        app.quit()
    presenter.view.window_closing_signal.connect(on_close)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
PYEOF

# 2. 修复 start_agv.sh（干净的版本）
cp ~/Desktop/start_agv.sh ~/Desktop/start_agv.sh.bak3 2>/dev/null
cat > ~/Desktop/start_agv.sh << 'SHEOF'
#!/bin/bash
xhost + 2>/dev/null
sudo /usr/local/bin/reset_camera.sh 2>/dev/null
xset s off; xset -dpms; xset s noblank
chmod 666 /dev/ttyUSB0 /dev/ttyCH343USB0 /dev/ttyCH343USB1 /dev/ttyCH343USB2 /dev/ttyCH343USB3 2>/dev/null

export LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu/tegra:/usr/lib/aarch64-linux-gnu:$LD_LIBRARY_PATH
export CUDA_HOME=/usr/local/cuda
export PATH=/usr/local/cuda/bin:$PATH
export OPENCV_VIDEOIO_PRIORITY_V4L2=100
export OMP_NUM_THREADS=2
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
export DISPLAY=:0
export QT_QPA_PLATFORM_PLUGIN_PATH=/home/kalun/miniforge3/envs/agv/lib/qt6/plugins
export QT_QPA_PLATFORM=xcb
export AGV_YOLO_MODEL=/home/kalun/agv_上位机/models/best.pt
export AGV_CAM_MAIN=0
export AGV_CAM_QR=0
export AGV_STM32_PORT=/dev/ttyUSB0
export AGV_PORT_M1=/dev/ttyCH343USB0
export AGV_PORT_M2=/dev/ttyCH343USB1
export AGV_PORT_M3=/dev/ttyCH343USB2
export AGV_PORT_M4=/dev/ttyCH343USB3

echo "[AGV Boot] TRT..."
TRT_ENGINE_PATH=/home/kalun/agv_上位机/models/robocom_v2_best.engine TRT_PORT=9999 nohup python3.6 -u /home/kalun/agv_上位机/trt_yolo_server.py > /tmp/trt_tcp.log 2>&1 &
TRT_PID=$!
sleep 8

export PYTHONPATH=/home/kalun/agv_上位机
cd /home/kalun/agv_上位机
export QT_QPA_PLATFORM_PLUGIN_PATH=/home/kalun/miniforge3/envs/agv/lib/qt6/plugins
exec /home/kalun/miniforge3/envs/agv/bin/python /home/kalun/agv_上位机/main.py
SHEOF

# 3. 清理 __pycache__
find ~/agv_上位机 -name '__pycache__' -exec rm -rf {} \; 2>/dev/null
find ~/miniforge3/envs/agv/lib/python3.10/site-packages/cv2/__pycache__ -name 'config*' -delete 2>/dev/null

# 4. 验证语法
/home/kalun/miniforge3/envs/agv/bin/python -c "
import py_compile
py_compile.compile('/home/kalun/agv_上位机/main.py', doraise=True)
print('[SYNTAX OK] main.py')
"

# 5. 重启 nodm
if [ -n "${AGV_SUDO_PASSWORD:-}" ]; then
    echo "$AGV_SUDO_PASSWORD" | sudo -S -p '' systemctl restart nodm 2>/dev/null
else
    sudo -n systemctl restart nodm 2>/dev/null || echo "[WARN] set AGV_SUDO_PASSWORD to restart nodm automatically"
fi
echo "[DONE] nodm restarted, wait 30s..."

# 6. 等30秒检查
sleep 35
ps aux | grep -E "[m]ain.py|[X]org" | grep -v grep
echo "===NODM==="
journalctl -u nodm --no-pager 2>/dev/null | tail -5
