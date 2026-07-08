import sys, os, time
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["DISPLAY"] = ":0"
for i in range(20):
    if os.path.exists("/tmp/.X11-unix/X0"):
        break
    time.sleep(0.3)

print("T1", flush=True)
from PySide6.QtWidgets import QApplication, QLabel

import cv2
import numpy as np
import threading

os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
print("T2", flush=True)

try:
    from presenter import AppPresenter
    print("T3-AGV-OK", flush=True)
except Exception as e:
    print(f"T3-AGV-FAIL: {e}", flush=True)

app = QApplication(sys.argv)
w = QLabel("TEST")
w.resize(800, 480)
w.show()
print("T4-EXEC", flush=True)
sys.exit(app.exec())
