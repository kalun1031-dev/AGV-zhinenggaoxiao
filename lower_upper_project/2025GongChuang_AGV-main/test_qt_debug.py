import os, sys

os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
os.environ["QT_DEBUG_PLUGINS"] = "1"
os.environ["DISPLAY"] = ":0"

import PySide6.QtCore
print("Qt version:", PySide6.QtCore.qVersion())

from PySide6.QtGui import QGuiApplication

try:
    app = QGuiApplication(sys.argv)
    print("Platform:", app.platformName())
except Exception as e:
    print("Error:", e)
