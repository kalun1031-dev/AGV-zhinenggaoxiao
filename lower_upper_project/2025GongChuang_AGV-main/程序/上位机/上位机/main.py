#!/usr/bin/env python3
"""
AGV 上位机主程序 — 整合 YOLO 检测 + ArUco 定位 + STM32 控制
基于本目录 YOLO TensorRT 推理服务 (trt_yolo_server.py) + TRT 客户端 (trt_client.py)

工作流程:
  1. 启动摄像头 (V4L2)
  2. 连接 TRT YOLO 推理服务 (localhost:9999)
  3. 循环: 采集帧 → YOLO检测 → ArUco检测 → 更新GUI
  4. 任务调度: 根据 YOLO+ArUco 结果控制 STM32 底盘/机械臂
"""
import sys
import os
import time
import threading

# ── Qt 插件路径 (Jetson Nano 环境) ──────────────────────────────
QT_PLUGIN = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
if os.path.isdir(QT_PLUGIN):
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = QT_PLUGIN
os.environ["QT_QPA_PLATFORM"] = "xcb"

# ── 等待 X11 (Jetson 自启动时 X11 可能还没准备好) ───────────────
for _ in range(30):
    if os.path.exists("/tmp/.X11-unix/X0"):
        break
    time.sleep(0.3)

from PySide6.QtWidgets import QApplication
from gui import MainWindow
from vision import VisionProcessor
from task_manager import TaskManager


class NanoOnlySTM32:
    """UI-side placeholder; nano_agent owns the real STM32 serial port."""
    connected = True
    last_status = "nano_agent"

    def stop(self):
        return True

    def close(self):
        pass

    def move_to(self, *args, **kwargs):
        return False

    def set_arm(self, *args, **kwargs):
        return False

    def set_gripper(self, *args, **kwargs):
        return False


def main():
    app = QApplication(sys.argv)

    # 初始化各模块
    vision = VisionProcessor()
    stm32 = NanoOnlySTM32()
    task_mgr = TaskManager(vision, stm32)

    # 创建 GUI
    window = MainWindow(vision, stm32, task_mgr)
    window.show()

    # 启动视觉线程
    vision.start()
    task_mgr.start()

    # 窗口关闭时清理
    def on_close():
        task_mgr.stop()
        vision.stop()
        stm32.close()
        app.quit()

    window.closing.connect(on_close)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
