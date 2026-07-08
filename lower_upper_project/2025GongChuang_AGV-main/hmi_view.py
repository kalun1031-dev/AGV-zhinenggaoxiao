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

if __name__ == "__main__":
    app = QApplication(sys.argv)
    mw = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(mw)
    mw.show()
    sys.exit(app.exec())

class MainWindow(QMainWindow, Ui_MainWindow):
    window_closing_signal = Signal()

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self.setupUi(self)
        self.arm_page = ArmControlPage()
        self.vision_page = VisionPage()
        self.task_page = TaskPage()
        self.comp_display_page = CompetitionDisplayPage()
        self.tabWidget.insertTab(0, self.arm_page, "Arm")
        self.tabWidget.insertTab(1, self.vision_page, "Vision")
        self.tabWidget.insertTab(2, self.task_page, "Task")
        self.tabWidget.insertTab(3, self.comp_display_page, "Match")
        total = self.tabWidget.count()
        for _ in range(4, total):
            self.tabWidget.removeTab(4)
        self.tabWidget.setCurrentIndex(1)
        self.showFullScreen()

    def closeEvent(self, event):
        self.window_closing_signal.emit()
        event.accept()

    def my_showNormal(self):
        self.showNormal()
        self.resize(1080, 720)

    def add_log_message(self, message):
        ts = QtCore.QDateTime.currentDateTime().toString("hh:mm:ss")
        self.task_page.add_log(message)

    def show_error_message(self, message):
        self.task_page.add_log("ERROR: " + message)

    def update_connection_status(self, status):
        color = "green" if "connected" in status else "red"
        self.connectionLabel.setText("Status: " + status)
        self.connectionLabel.setStyleSheet("color: " + color)

    def update_system_status(self, status):
        self.sysLabel.setText("System: " + status)

    def update_joint_positions(self, clk1, clk2, clk3, clk4):
        self.arm_page.update_joints(clk1, clk2, clk3, clk4)

    def update_video_frame_1(self, frame, detections=None):
        if frame is not None and frame.size:
            qimg = self._cv2qimg(frame)
            self.vision_page.set_camera_frame(qimg, detections)

    def update_video_frame_2(self, frame):
        if frame is not None and frame.size:
            f = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
            self.vision_page.set_mask_frame(self._cv2qimg(f))

    def update_video_frame_3(self, frame):
        pass

    def update_video_frame_4(self, frame):
        pass

    @staticmethod
    def _cv2qimg(frame):
        if len(frame.shape) == 3:
            f = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return QImage(f.data, f.shape[1], f.shape[0], f.strides[0], QImage.Format_RGB888)
        return QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],
                      QImage.Format_Grayscale8)
