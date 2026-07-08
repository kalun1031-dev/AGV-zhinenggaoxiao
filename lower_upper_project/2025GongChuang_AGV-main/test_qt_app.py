import sys, os
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["DISPLAY"] = ":0"
from PySide6.QtWidgets import QApplication
import cv2
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
print("Creating QApp...")
try:
    app = QApplication(sys.argv)
    print("QApp OK!")
    app.quit()
except Exception as e:
    print("Error:", e)
