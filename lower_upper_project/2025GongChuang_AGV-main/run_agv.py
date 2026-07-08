#!/usr/bin/env python3
"""AGV启动包装器 - 先初始化Qt再导入cv2"""
import os
import sys

# 设置环境变量
os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/home/kalun/miniforge3/envs/agv/lib/qt6/plugins"
os.environ["QT_QPA_PLATFORM"] = "xcb"

# 先导入PySide6注册Qt插件,再导入cv2
from PySide6.QtWidgets import QApplication
import cv2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
for candidate in (
    os.path.join(BASE_DIR, "2025GongChuang_AGV-main", "程序", "上位机", "上位机"),
    "/home/kalun/agv_上位机/上位机",
    "/home/kalun/agv_上位机",
):
    if os.path.isdir(candidate):
        sys.path.insert(0, candidate)
        break
from presenter import AppPresenter
from task import TaskProcessor

exit_program = False

def main():
    global exit_program
    app = QApplication(sys.argv)
    presenter = AppPresenter()
    task_processor = TaskProcessor(presenter)
    presenter.vision.start()
    presenter.add_log("视频处理线程已启动")
    presenter.arm.start()
    presenter.add_log("机械臂插补线程已启动")
    task_processor.start_background_tasks()
    presenter.add_log("后台任务线程已启动")
    task_processor.start_main_tasks()
    presenter.add_log("主任务线程已启动")
    presenter.view.show()

    def on_main_window_closing():
        global exit_program
        exit_program = True
        task_processor.stop_main_tasks()
        task_processor.stop_background_tasks()
        presenter.shutdown()
        cv2.destroyAllWindows()
        print("程序已退出")
        app.quit()

    presenter.view.window_closing_signal.connect(on_main_window_closing)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
