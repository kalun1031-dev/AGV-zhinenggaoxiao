import sys
from PySide6 import QtWidgets, QtCore, QtGui
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QMainWindow

from HMI.Ui_hmi_view import Ui_MainWindow
from HMI.competition_pages import (
    ArmControlPage, VisionPage, TaskPage, CompetitionDisplayPage
)

import numpy as np
import cv2

# ===== 单独运行测试 =====
if __name__ == '__main__':
    app = QApplication(sys.argv)
    mw = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(mw)
    mw.show()
    sys.exit(app.exec())

# ===== 正式 MainWindow =====
class MainWindow(QMainWindow, Ui_MainWindow):
    window_closing_signal = Signal()

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self.setupUi(self)

        # ---- 比赛专用四页面 ----
        self.arm_page = ArmControlPage()
        self.vision_page = VisionPage()
        self.task_page = TaskPage()
        self.comp_display_page = CompetitionDisplayPage()

        self.tabWidget.insertTab(0, self.arm_page, "机械臂")
        self.tabWidget.insertTab(1, self.vision_page, "视觉")
        self.tabWidget.insertTab(2, self.task_page, "任务")
        self.tabWidget.insertTab(3, self.comp_display_page, "比赛")

        # 彻底删除旧页 (当前共 8 页, 旧页在索引 4-7)
        total = self.tabWidget.count()
        for _ in range(4, total):
            self.tabWidget.removeTab(4)  # 每次删索引 4, 后面的自动前移

        self.tabWidget.setCurrentIndex(0)
        self.showFullScreen()

    # ===== 窗口控制 =====
    def closeEvent(self, event):
        self.window_closing_signal.emit()
        event.accept()

    def my_showNormal(self):
        self.showNormal()
        self.resize(1080, 720)

    # ===== 日志 =====
    def add_log_message(self, message):
        ts = QtCore.QDateTime.currentDateTime().toString("hh:mm:ss")
        text = "[{}] {}".format(ts, message)
        self.task_page.add_log(message)

    def show_error_message(self, message):
        self.task_page.add_log("ERROR: " + message)

    # ===== 状态 =====
    def update_connection_status(self, status):
        color = "green" if "已连接" in status else "red"
        self.connectionLabel.setText("状态: {}".format(status))
        self.connectionLabel.setStyleSheet("color: {};".format(color))

    def update_system_status(self, status):
        self.sysLabel.setText("系统: {}".format(status))

    # ===== 关节 → ArmPage =====
    def update_joint_positions(self, clk1, clk2, clk3, clk4):
        self.arm_page.update_joints(clk1, clk2, clk3, clk4)

    # ===== 视频帧 =====
    def update_video_frame_1(self, frame):
        """主摄像头 → VisionPage"""
        try:
            if frame is not None and hasattr(frame, "size") and frame.size:
                self.vision_page.set_camera_frame(self._cv2qimg(frame))
            self._show_on_label(frame, self.frameLabel)
        except Exception:
            pass

    def update_video_frame_2(self, frame):
        """Mask → VisionPage"""
        if frame is not None and frame.size:
            f = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
            self.vision_page.set_mask_frame(self._cv2qimg(f))
        self._show_on_label(frame, self.frameLabel_2)

    def update_video_frame_3(self, frame):
        self._show_on_label(frame, self.frameLabel_3)

    def update_video_frame_4(self, frame):
        self._show_on_label(frame, self.frameLabel_4)

    def _show_on_label(self, frame, label):
        if frame is None or not hasattr(frame, "size") or frame.size == 0:
            return
        if len(frame.shape) == 3:
            f = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pix = QPixmap.fromImage(
                QImage(f.data, f.shape[1], f.shape[0], f.strides[0], QImage.Format_RGB888))
        else:
            pix = QPixmap.fromImage(
                QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],
                       QImage.Format_Grayscale8))
        ratio = max(frame.shape[1] / label.width(), frame.shape[0] / label.height())
        pix.setDevicePixelRatio(ratio)
        label.setAlignment(Qt.AlignCenter)
        label.setPixmap(pix)

    @staticmethod
    def _cv2qimg(frame):
        if len(frame.shape) == 3:
            f = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return QImage(f.data, f.shape[1], f.shape[0], f.strides[0], QImage.Format_RGB888)
        return QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],
                      QImage.Format_Grayscale8)
