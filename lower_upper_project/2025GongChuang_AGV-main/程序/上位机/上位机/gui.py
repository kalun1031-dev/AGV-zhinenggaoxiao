#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Custom AGV operator UI.

The UI is intentionally wired to the real runtime objects:
  - VisionProcessor for camera, YOLO and ArUco.
  - STM32Controller for lower-level serial status/stop fallback.
  - nano_agent HTTP API for chassis, arm and servo control.
"""
import json
import threading
import time
from datetime import datetime
from urllib.error import URLError
from urllib.request import Request, urlopen

import cv2

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from task_manager import NAV_POINTS, ZONE_TO_POINT


C = {
    "bg": "#0b0f14",
    "panel": "#111923",
    "panel2": "#172231",
    "line": "#2b3b4f",
    "soft": "#91a4b7",
    "muted": "#5d6f82",
    "text": "#e7eef7",
    "cyan": "#21c7d9",
    "green": "#29c36a",
    "red": "#f05252",
    "amber": "#f5b94c",
    "blue": "#4f8cff",
    "violet": "#a884ff",
}

FONT = "Noto Sans CJK SC"


def font(size=11, weight=QFont.Normal):
    f = QFont(FONT, size)
    f.setWeight(weight)
    return f


def panel_style():
    return (
        "QGroupBox{background:%s;border:1px solid %s;border-radius:6px;"
        "margin-top:18px;color:%s;font-weight:bold;padding-top:8px;}"
        "QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 6px;}"
    ) % (C["panel"], C["line"], C["text"])


def btn_style(kind="ghost"):
    if kind == "danger":
        bg, border = C["red"], "#ff8585"
    elif kind == "ok":
        bg, border = C["green"], "#69df97"
    elif kind == "primary":
        bg, border = C["blue"], "#80aaff"
    elif kind == "warn":
        bg, border = C["amber"], "#ffd47a"
    else:
        return (
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:5px;padding:7px 10px;font-weight:bold;}"
            "QPushButton:hover{background:%s;border-color:%s;}"
            "QPushButton:pressed{background:#0c121a;}"
        ) % (C["panel2"], C["text"], C["line"], "#1d2a3a", C["cyan"])
    return (
        "QPushButton{background:%s;color:#061015;border:1px solid %s;"
        "border-radius:5px;padding:7px 10px;font-weight:bold;}"
        "QPushButton:hover{background:%s;}"
        "QPushButton:pressed{background:#0c121a;color:%s;}"
    ) % (bg, border, border, bg)


class NanoClient:
    def __init__(self, host="127.0.0.1", port=9090):
        self.base = "http://{}:{}".format(host, port)
        self.ok = False

    def _req(self, method, path, body=None, timeout=2):
        try:
            data = json.dumps(body).encode("utf-8") if body else None
            req = Request(
                self.base + path,
                data=data,
                headers={"Content-Type": "application/json"},
            )
            req.method = method
            with urlopen(req, timeout=timeout) as resp:
                self.ok = True
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except Exception:
            self.ok = False
            return None

    def status(self):
        return self._req("GET", "/api/status")

    def navpoints(self):
        return self._req("GET", "/api/navpoints")

    def poses(self):
        return self._req("GET", "/api/poses")

    def chassis_rel(self, x, y, t):
        return self._req("POST", "/api/chassis/rel", {"x": x, "y": y, "t": t})

    def chassis_abs(self, x, y, t=300):
        return self._req("POST", "/api/chassis/abs", {"x": x, "y": y, "t": t})

    def chassis_rotate(self, angle, speed=50):
        return self._req("POST", "/api/chassis/rotate", {"angle": angle, "speed": speed})

    def chassis_stop(self):
        return self._req("POST", "/api/chassis/stop")

    def arm_pose(self, name):
        return self._req("POST", "/api/arm/pose", {"name": name})

    def arm_home(self):
        return self._req("POST", "/api/arm/home")

    def arm_jog_rel(self, joint, direction, steps=50):
        return self._req(
            "POST", "/api/arm/jog_rel",
            {"joint": joint, "direction": direction, "steps": steps},
        )

    def arm_movetoxyz(self, x, y, z):
        return self._req("POST", "/api/arm/movetoxyz", {"x": x, "y": y, "z": z})

    def servo_move(self, addr, angle):
        return self._req("POST", "/api/servo", {"addr": addr, "angle": angle})


class StatusDot(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedSize(10, 10)
        self.set(False)

    def set(self, ok):
        color = C["green"] if ok else C["red"]
        self.setStyleSheet("background:%s;border-radius:5px;" % color)


class ActionButton(QPushButton):
    def __init__(self, text, kind="ghost"):
        super().__init__(text)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFont(font(11, QFont.Bold))
        self.setStyleSheet(btn_style(kind))


class LogBox(QTextEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setMinimumHeight(84)
        self.setMaximumHeight(96)
        self.setStyleSheet(
            "QTextEdit{background:#070b10;color:%s;border:1px solid %s;"
            "border-radius:6px;font-family:Consolas,Microsoft YaHei;font-size:11px;padding:6px;}"
            % (C["soft"], C["line"])
        )

    def add(self, level, text):
        color = {"ok": C["green"], "err": C["red"], "warn": C["amber"]}.get(level, C["soft"])
        ts = datetime.now().strftime("%H:%M:%S")
        self.append('<span style="color:%s">[%s]</span> <span style="color:%s">%s</span>'
                    % (C["muted"], ts, color, text))
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())


class VideoPanel(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("background:#05080c;border:1px solid %s;border-radius:6px;" % C["line"])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.image = QLabel("等待摄像头画面")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumSize(520, 360)
        self.image.setStyleSheet("color:%s;font-size:18px;font-weight:bold;" % C["muted"])
        layout.addWidget(self.image, 1)

    def set_frame(self, frame):
        if frame is None:
            self.image.setText("无摄像头画面")
            return
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        qimg = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg)
        pix = pix.scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image.setPixmap(pix)


class Metric(QFrame):
    def __init__(self, title, value="--", color=None):
        super().__init__()
        self.setStyleSheet("background:%s;border:1px solid %s;border-radius:6px;" % (C["panel2"], C["line"]))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet("color:%s;font-size:10px;" % C["muted"])
        self.v = QLabel(value)
        self.v.setFont(font(15, QFont.Bold))
        self.v.setStyleSheet("color:%s;" % (color or C["text"]))
        layout.addWidget(t)
        layout.addWidget(self.v)

    def set(self, value, color=None):
        self.v.setText(str(value))
        if color:
            self.v.setStyleSheet("color:%s;" % color)


class ChassisPad(QGroupBox):
    def __init__(self, nano, log_fn):
        super().__init__("底盘控制")
        self.nano = nano
        self.log = log_fn
        self.setStyleSheet(panel_style())
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        row = QHBoxLayout()
        row.addWidget(QLabel("速度"))
        self.speed = QSlider(Qt.Horizontal)
        self.speed.setRange(10, 100)
        self.speed.setValue(50)
        self.speed_label = QLabel("50%")
        self.speed_label.setStyleSheet("color:%s;" % C["green"])
        self.speed.valueChanged.connect(lambda v: self.speed_label.setText("{}%".format(v)))
        row.addWidget(self.speed, 1)
        row.addWidget(self.speed_label)
        layout.addLayout(row)

        grid = QGridLayout()
        grid.setSpacing(6)
        self._move_btn(grid, "↑", 0, 1, 0, 120)
        self._move_btn(grid, "←", 1, 0, -120, 0)
        stop = ActionButton("停止", "danger")
        stop.clicked.connect(self.stop)
        grid.addWidget(stop, 1, 1)
        self._move_btn(grid, "→", 1, 2, 120, 0)
        self._move_btn(grid, "↓", 2, 1, 0, -120)
        layout.addLayout(grid)

        row2 = QHBoxLayout()
        left = ActionButton("左转 90", "ghost")
        right = ActionButton("右转 90", "ghost")
        left.clicked.connect(lambda: self._run("底盘左转", self.nano.chassis_rotate, -90, self.speed.value()))
        right.clicked.connect(lambda: self._run("底盘右转", self.nano.chassis_rotate, 90, self.speed.value()))
        row2.addWidget(left)
        row2.addWidget(right)
        layout.addLayout(row2)

    def _move_btn(self, grid, text, row, col, x, y):
        btn = ActionButton(text, "primary")
        btn.setMinimumHeight(44)
        btn.clicked.connect(lambda: self._run("底盘相对移动", self.nano.chassis_rel, x, y, 300))
        grid.addWidget(btn, row, col)

    def _run(self, label, fn, *args):
        threading.Thread(target=lambda: self.log("ok" if fn(*args) else "err", label), daemon=True).start()

    def stop(self):
        threading.Thread(target=lambda: self.log("warn", "底盘停止" if self.nano.chassis_stop() else "底盘停止失败"), daemon=True).start()


class ArmPanel(QGroupBox):
    def __init__(self, nano, log_fn):
        super().__init__("机械臂 / 舵机")
        self.nano = nano
        self.log = log_fn
        self.setStyleSheet(panel_style())
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        pose_grid = QGridLayout()
        poses = [("回零", "HOME"), ("搜索", "SEARCH"), ("抓取", "PICK"), ("抬起", "LIFT"), ("放置", "PLACE")]
        for i, (title, pose) in enumerate(poses):
            b = ActionButton(title, "ghost")
            b.clicked.connect(lambda _, p=pose: self._run("机械臂姿态 " + p, self.nano.arm_pose, p))
            pose_grid.addWidget(b, i // 3, i % 3)
        layout.addLayout(pose_grid)

        joint_grid = QGridLayout()
        self.step = QSpinBox()
        self.step.setRange(1, 500)
        self.step.setValue(50)
        joint_grid.addWidget(QLabel("步长"), 0, 0)
        joint_grid.addWidget(self.step, 0, 1)
        for idx in range(4):
            joint_grid.addWidget(QLabel("J{}".format(idx + 1)), idx + 1, 0)
            minus = ActionButton("-", "ghost")
            plus = ActionButton("+", "ghost")
            minus.clicked.connect(lambda _, j=idx: self._jog(j, -1))
            plus.clicked.connect(lambda _, j=idx: self._jog(j, 1))
            joint_grid.addWidget(minus, idx + 1, 1)
            joint_grid.addWidget(plus, idx + 1, 2)
        layout.addLayout(joint_grid)

        servo_row = QGridLayout()
        controls = [
            ("夹爪开", 1, 90), ("夹爪合", 1, 10),
            ("相机前", 2, 90), ("相机下", 2, 0),
        ]
        for i, (title, addr, angle) in enumerate(controls):
            b = ActionButton(title, "warn")
            b.clicked.connect(lambda _, a=addr, v=angle: self._run("{} {}°".format(title, v), self.nano.servo_move, a, v))
            servo_row.addWidget(b, i // 2, i % 2)
        layout.addLayout(servo_row)

    def _run(self, label, fn, *args):
        threading.Thread(target=lambda: self.log("ok" if fn(*args) else "err", label), daemon=True).start()

    def _jog(self, joint, direction):
        self._run("J{} jog".format(joint + 1), self.nano.arm_jog_rel, joint, direction, self.step.value())


class RoutePanel(QGroupBox):
    def __init__(self, nano, log_fn):
        super().__init__("导航点")
        self.nano = nano
        self.log = log_fn
        self.setStyleSheet(panel_style())
        layout = QGridLayout(self)
        layout.setSpacing(6)
        for i, (name, pt) in enumerate(NAV_POINTS.items()):
            b = ActionButton("{} ({},{})".format(name, pt["x"], pt["y"]), "ghost")
            b.clicked.connect(lambda _, p=pt, n=name: self._go(n, p))
            layout.addWidget(b, i // 2, i % 2)

    def _go(self, name, point):
        def worker():
            ok = self.nano.chassis_abs(point["x"], point["y"], 300)
            self.log("ok" if ok else "err", "导航到 " + name)
        threading.Thread(target=worker, daemon=True).start()


class MainWindow(QMainWindow):
    closing = Signal()
    log_signal = Signal(str, str)

    def __init__(self, vision, stm32, task_mgr):
        super().__init__()
        self.vision = vision
        self.stm32 = stm32
        self.task_mgr = task_mgr
        self.task_mgr.manual_mode = True
        self.nano = NanoClient()
        self.nano_status = None

        self.setWindowTitle("AGV Robocom Operator Console")
        self.setMinimumSize(1000, 620)
        screen = QApplication.primaryScreen()
        if screen:
            size = screen.size()
            self.resize(min(size.width(), 1280), min(size.height(), 760))
        else:
            self.resize(1100, 680)
        self.setStyleSheet("QMainWindow{background:%s;} QLabel{color:%s;}" % (C["bg"], C["text"]))

        self._build()
        self._wire_timers()
        self.log_signal.connect(self.log.add)

    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        outer.addWidget(self._top_bar())

        body = QHBoxLayout()
        body.setSpacing(8)
        self.video = VideoPanel()
        body.addWidget(self.video, 3)
        body.addWidget(self._right_panel(), 2)
        outer.addLayout(body, 1)

        self.log = LogBox()
        outer.addWidget(self.log)

    def _top_bar(self):
        bar = QFrame()
        bar.setFixedHeight(48)
        bar.setStyleSheet("background:%s;border:1px solid %s;border-radius:6px;" % (C["panel"], C["line"]))
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 0, 12, 0)
        title = QLabel("AGV 竞赛操控台")
        title.setFont(font(18, QFont.Bold))
        title.setStyleSheet("color:%s;" % C["cyan"])
        layout.addWidget(title)
        layout.addStretch()

        self.status_widgets = {}
        for key, label in [
            ("nano", "nano_agent"),
            ("stm32", "STM32"),
            ("cam", "Camera"),
            ("trt", "YOLO TRT"),
        ]:
            dot = StatusDot()
            text = QLabel(label)
            text.setStyleSheet("color:%s;font-size:11px;" % C["soft"])
            layout.addWidget(dot)
            layout.addWidget(text)
            layout.addSpacing(10)
            self.status_widgets[key] = dot
        self.clock = QLabel("--:--:--")
        self.clock.setStyleSheet("color:%s;font-size:12px;" % C["soft"])
        layout.addWidget(self.clock)
        return bar

    def _right_panel(self):
        panel = QFrame()
        panel.setStyleSheet("background:%s;border:1px solid %s;border-radius:6px;" % (C["panel"], C["line"]))
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        metrics = QGridLayout()
        self.m_item = Metric("YOLO", "等待", C["cyan"])
        self.m_conf = Metric("置信度", "0%", C["green"])
        self.m_zone = Metric("目标区", "--", C["amber"])
        self.m_fps = Metric("FPS", "0", C["violet"])
        metrics.addWidget(self.m_item, 0, 0)
        metrics.addWidget(self.m_conf, 0, 1)
        metrics.addWidget(self.m_zone, 1, 0)
        metrics.addWidget(self.m_fps, 1, 1)
        layout.addLayout(metrics)

        self.aruco_label = QLabel("ArUco: 等待识别")
        self.aruco_label.setStyleSheet(
            "background:%s;border:1px solid %s;border-radius:5px;padding:8px;color:%s;"
            % (C["panel2"], C["line"], C["soft"])
        )
        layout.addWidget(self.aruco_label)

        workflow = QGroupBox("任务流程")
        workflow.setStyleSheet(panel_style())
        wf = QGridLayout(workflow)
        actions = [
            ("手动检测", "primary", self.manual_detect),
            ("确认物品", "ok", self.confirm_item),
            ("前往目标区", "primary", self.go_target_zone),
            ("放置复位", "warn", self.place_and_home),
            ("一键流程", "ok", self.start_sequence),
            ("紧急停止", "danger", self.estop),
        ]
        for i, (title, kind, slot) in enumerate(actions):
            b = ActionButton(title, kind)
            b.setMinimumHeight(38)
            b.clicked.connect(slot)
            wf.addWidget(b, i // 2, i % 2)
        layout.addWidget(workflow)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(
            "QTabWidget::pane{border:1px solid %s;border-radius:5px;background:%s;}"
            "QTabBar::tab{background:%s;color:%s;padding:7px 14px;border:1px solid %s;}"
            "QTabBar::tab:selected{background:%s;color:%s;}"
            % (C["line"], C["panel"], C["panel2"], C["soft"], C["line"], C["panel"], C["cyan"])
        )
        self.tabs.addTab(self._scroll_tab(ChassisPad(self.nano, self.thread_log)), "底盘")
        self.tabs.addTab(self._scroll_tab(ArmPanel(self.nano, self.thread_log)), "机械臂")
        self.tabs.addTab(self._scroll_tab(RoutePanel(self.nano, self.thread_log)), "导航")
        layout.addWidget(self.tabs, 1)

        self.state_label = QLabel("状态: 空闲")
        self.state_label.setStyleSheet("color:%s;font-weight:bold;" % C["soft"])
        layout.addWidget(self.state_label)
        return panel

    def _scroll_tab(self, widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(widget)
        scroll.setStyleSheet("QScrollArea{background:%s;border:none;}" % C["panel"])
        return scroll

    def _wire_timers(self):
        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self.refresh)
        self.ui_timer.start(200)

        self.health_timer = QTimer(self)
        self.health_timer.timeout.connect(self.poll_health)
        self.health_timer.start(1500)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(lambda: self.clock.setText(datetime.now().strftime("%H:%M:%S")))
        self.clock_timer.start(1000)
        self.clock.setText(datetime.now().strftime("%H:%M:%S"))
        self.poll_health()
        self.log.add("ok", "操控台已启动")

    def thread_log(self, level, text):
        self.log_signal.emit(level, text)

    def refresh(self):
        frame = self.vision.draw_debug_frame()
        self.video.set_frame(frame)

        yolo = self.vision.yolo_result
        if yolo:
            self.m_item.set("{} / id{}".format(yolo["item_name"], yolo.get("item_id", "?")), C["cyan"])
            self.m_conf.set("{:.0%}".format(yolo["conf"]), C["green"] if yolo["conf"] >= 0.5 else C["amber"])
            self.m_zone.set("{} / {}".format(yolo["zone"], yolo["zone_name"]), C["amber"])
        else:
            self.m_item.set("等待", C["muted"])
            self.m_conf.set("0%", C["muted"])
            self.m_zone.set("--", C["muted"])
        self.m_fps.set(str(self.vision.fps), C["violet"])

        aruco = self.vision.aruco_result
        if aruco:
            self.aruco_label.setText("ArUco: ID{}  {}区  {}".format(aruco["id"], aruco["zone"], aruco["name"]))
            self.aruco_label.setStyleSheet(
                "background:%s;border:1px solid %s;border-radius:5px;padding:8px;color:%s;font-weight:bold;"
                % (C["panel2"], C["violet"], C["violet"])
            )
        else:
            self.aruco_label.setText("ArUco: 等待识别")
            self.aruco_label.setStyleSheet(
                "background:%s;border:1px solid %s;border-radius:5px;padding:8px;color:%s;"
                % (C["panel2"], C["line"], C["soft"])
            )

        self.state_label.setText("状态: {}    视觉: {}".format(self.task_mgr.state, self.vision.status))
        self.status_widgets["cam"].set(self.vision.cap is not None and self.vision.cap.isOpened())
        self.status_widgets["trt"].set(self.vision.trt.available)
        self.status_widgets["stm32"].set(bool(getattr(self.stm32, "connected", False)))

    def poll_health(self):
        def worker():
            self.nano_status = self.nano.status()
            self.log_signal.emit("ok" if self.nano_status else "warn",
                                 "nano_agent 在线" if self.nano_status else "nano_agent 离线")
            self.status_widgets["nano"].set(bool(self.nano_status))
        threading.Thread(target=worker, daemon=True).start()

    def manual_detect(self):
        def worker():
            dets = self.vision.detect_current_frame()
            if dets:
                best = self.vision.yolo_result
                self.thread_log("ok", "检测到 {} {:.0%}".format(best["item_name"], best["conf"]))
            else:
                self.thread_log("warn", "本帧未检测到目标")
        threading.Thread(target=worker, daemon=True).start()

    def confirm_item(self):
        item = self.task_mgr.manual_detect()
        if not item:
            self.log.add("warn", "没有可确认的 YOLO 目标")
            return
        if self.task_mgr.manual_confirm():
            self.task_mgr.state = "已确认物品"
            self.log.add("ok", "已确认: {} -> {}区".format(item["item_name"], item["zone"]))
        else:
            self.log.add("err", "确认失败")

    def go_target_zone(self):
        item = self.task_mgr.current_item or self.vision.yolo_result
        if not item:
            self.log.add("warn", "没有目标物品，无法导航")
            return
        point_key = ZONE_TO_POINT.get(item.get("zone"), "P_Wait")
        point = NAV_POINTS.get(point_key, NAV_POINTS["P_Wait"])

        def worker():
            ok = self.nano.chassis_abs(point["x"], point["y"], 300)
            self.thread_log("ok" if ok else "err", "前往{}: ({},{})".format(point_key, point["x"], point["y"]))
            if ok:
                self.task_mgr.state = "前往目标区"
        threading.Thread(target=worker, daemon=True).start()

    def place_and_home(self):
        def worker():
            ok1 = self.nano.arm_pose("PLACE")
            time.sleep(0.3)
            ok2 = self.nano.servo_move(1, 90)
            time.sleep(0.3)
            ok3 = self.nano.arm_home()
            self.task_mgr.state = "完成" if (ok1 or ok2 or ok3) else "错误"
            self.thread_log("ok" if (ok1 or ok2 or ok3) else "err", "放置复位完成" if (ok1 or ok2 or ok3) else "放置复位失败")
        threading.Thread(target=worker, daemon=True).start()

    def start_sequence(self):
        item = self.task_mgr.manual_detect()
        if not item:
            self.log.add("warn", "一键流程需要先检测到目标")
            return
        self.task_mgr.manual_confirm()
        self.log.add("ok", "开始流程: {} -> {}区".format(item["item_name"], item["zone"]))

        def worker():
            self.task_mgr.state = "已确认物品"
            time.sleep(0.3)
            point_key = ZONE_TO_POINT.get(item.get("zone"), "P_Wait")
            point = NAV_POINTS.get(point_key, NAV_POINTS["P_Wait"])
            ok = self.nano.chassis_abs(point["x"], point["y"], 300)
            self.thread_log("ok" if ok else "err", "导航指令: " + point_key)
            self.task_mgr.state = "前往目标区" if ok else "错误"
        threading.Thread(target=worker, daemon=True).start()

    def estop(self):
        self.log.add("err", "紧急停止")
        self.task_mgr.state = "错误"

        def worker():
            self.nano.chassis_stop()
            try:
                self.stm32.stop()
            except Exception:
                pass
            self.thread_log("warn", "停止指令已发送")
        threading.Thread(target=worker, daemon=True).start()

    def closeEvent(self, event):
        for timer in (self.ui_timer, self.health_timer, self.clock_timer):
            timer.stop()
        self.closing.emit()
        super().closeEvent(event)
