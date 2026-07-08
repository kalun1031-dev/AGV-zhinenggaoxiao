# -*- coding: utf-8 -*-
"""
比赛专用四页面 UI
  Tab 0: 机械臂控制 — 关节实时显示、预设姿态、XYZ手控、舵机
  Tab 1: 视觉检测   — 摄像头画面、YOLO/HSV切换、ArUco结果
  Tab 2: 任务流程   — 10步状态机+地图+日志
  Tab 3: 比赛控制   — 倒计时+检测区+ArUco区+进度+GO/STOP
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QPushButton, QLabel, QSlider, QTextEdit, QProgressBar,
    QComboBox, QFrame, QSizePolicy, QSpacerItem
)
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Signal
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QImage, QPixmap
)
import time, os

# ============================================================
#  场地 + 路由数据 (共享)
# ============================================================
FW, FH = 4500, 4300
POINTS_NAV = {
    "P0_Start": (500, 3800), "P1_Cross": (1200, 2200),
    "P2_E": (2200, 3300), "P3_D": (3000, 2200),
    "P4_A": (3900, 3400), "P5_B": (3900, 600), "P6_C": (700, 600),
}
ZONES_NAV = {
    "F": (50, 3200, 350, 4300, "起始区"), "E": (1600, 2700, 2800, 3700, "货物区"),
    "D": (2400, 1600, 3600, 2800, "识别区"), "A": (3200, 2800, 4400, 4200, "投放A"),
    "B": (3200, 100, 4400, 1300, "投放B"), "C": (100, 100, 1500, 1300, "投放C"),
}
ALL_ROUTES = [
    ("F→E", [(500, 3800), (1200, 2200), (2200, 3300)], QColor(255, 200, 0)),
    ("E→D", [(2200, 3300), (3000, 2200)], QColor(0, 200, 255)),
    ("D→A", [(3000, 2200), (3900, 3400)], QColor(255, 80, 80)),
    ("D→B", [(3000, 2200), (3900, 600)], QColor(80, 200, 255)),
    ("D→C", [(3000, 2200), (1200, 2200), (700, 600)], QColor(80, 255, 80)),
]
POSE_LIST = ["HOME", "SEARCH", "PICK_READY", "PICK", "LIFT", "PLACE"]
STEP_NAMES = ["S1 初始化", "S2 前往E区", "S3 搜索物品", "S4 靠近+抓取",
              "S5 前往D区", "S6 读ArUco", "S7 前往目标", "S8 放置", "S9 返回E区", "S10 返回F区"]


# ============================================================
#  MiniMap 画布 (共享)
# ============================================================
class MiniMap(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 260)
        self._car = QPointF(500, 3800)
        self._route_pts = []
        self._done_pts = set()

    def set_car(self, x, y):
        self._car = QPointF(x, y)
        self.update()

    def set_route(self, pts):
        self._route_pts = pts
        self.update()

    def add_done(self, name):
        self._done_pts.add(name)
        self.update()

    def reset(self):
        self._done_pts.clear()
        self._route_pts.clear()
        self._car = QPointF(500, 3800)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        m = 20
        scale = min((w - 2 * m) / FW, (h - 2 * m) / FH)
        ox = m + (w - 2 * m - FW * scale) / 2
        oy = h - m - FH * scale

        def sx(x):
            return ox + x * scale

        def sy(y):
            return oy + (FH - y) * scale

        p.fillRect(self.rect(), QColor(14, 14, 30))

        # Zones
        zc = {"F": (0, 200, 0, 35), "E": (255, 180, 0, 35), "D": (0, 160, 255, 35),
              "A": (255, 60, 60, 35), "B": (60, 180, 255, 35), "C": (60, 255, 60, 35)}
        for nm, (x1, y1, x2, y2, lbl) in ZONES_NAV.items():
            r, g, b, a = zc.get(nm, (80, 80, 80, 30))
            p.setBrush(QColor(r, g, b, a))
            p.setPen(QColor(r, g, b, 100))
            p.drawRect(QRectF(sx(x1), sy(y2), (x2 - x1) * scale, (y2 - y1) * scale))
            cx = sx((x1 + x2) / 2)
            cy = sy((y1 + y2) / 2)
            p.setPen(QColor(r, g, b, 180))
            p.setFont(QFont("sans-serif", max(8, int(scale / 45))))
            p.drawText(QRectF(cx - 40, cy - 8, 80, 16), Qt.AlignCenter, "{} {}".format(nm, lbl))

        # All routes dim
        pen = QPen(QColor(255, 255, 255, 25), 1, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        for _, pts, _ in ALL_ROUTES:
            pp = QPainterPath()
            pp.moveTo(sx(pts[0][0]), sy(pts[0][1]))
            for px, py in pts[1:]:
                pp.lineTo(sx(px), sy(py))
            p.drawPath(pp)

        # Current route highlight
        if self._route_pts:
            pen2 = QPen(QColor(0, 255, 200), 3)
            p.setPen(pen2)
            pp2 = QPainterPath()
            pp2.moveTo(sx(self._route_pts[0][0]), sy(self._route_pts[0][1]))
            for px, py in self._route_pts[1:]:
                pp2.lineTo(sx(px), sy(py))
            p.drawPath(pp2)

        # Waypoints
        for nm, (px, py) in POINTS_NAV.items():
            done = nm in self._done_pts
            r = 5 if done else 3
            clr = QColor(0, 255, 150) if done else QColor(255, 255, 255, 120)
            p.setBrush(clr)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(sx(px), sy(py)), r, r)

        # Car
        p.setBrush(QColor(255, 50, 50))
        p.setPen(QPen(QColor(255, 255, 255), 2))
        p.drawEllipse(QPointF(sx(self._car.x()), sy(self._car.y())), 7, 7)
        p.end()


# ============================================================
#  Tab 0: 机械臂控制
# ============================================================
class ArmControlPage(QWidget):
    """机械臂控制页 — 关节实时、预设姿态、手控、舵机"""
    signal_move_pose = Signal(str)  # 预设姿态名
    signal_move_rel = Signal(int, int)  # dx, dy
    signal_servo = Signal(int, float)  # servo_id, angle
    signal_stop = Signal()
    signal_log = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._joint_vals = [0, 0, 0, 0]  # M1~M4 pulse display
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        # === 左: 关节实时 ===
        left = QVBoxLayout()
        left.setSpacing(6)

        g_joint = QGroupBox("关节位置 (脉冲)")
        gl = QGridLayout(g_joint)
        gl.setSpacing(4)
        self._joint_lbls = {}
        hdr = QHBoxLayout()
        for i in range(1, 5):
            lbl = QLabel("M{}: 0".format(i))
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "background:#1a1a30;color:#0f0;font:bold 14px monospace;"
                "border:1px solid #333;border-radius:4px;padding:6px;")
            gl.addWidget(lbl, 0, i - 1)
            self._joint_lbls[i] = lbl
        left.addWidget(g_joint)

        # 姿态预设
        g_pose = QGroupBox("预设姿态")
        pl = QGridLayout(g_pose)
        pl.setSpacing(4)
        poses = [
            ("HOME", "运输收起", "#4a6a4a"),
            ("SEARCH", "搜索观察", "#4a5a6a"),
            ("PICK_READY", "准备抓取", "#6a5a4a"),
            ("PICK", "抓取下降", "#6a4a4a"),
            ("LIFT", "运输抬起", "#5a4a6a"),
            ("PLACE", "放置释放", "#4a6a5a"),
        ]
        for i, (name, desc, clr) in enumerate(poses):
            btn = QPushButton("{}\n{}".format(name, desc))
            btn.setStyleSheet(
                "QPushButton{{background:{};color:#fff;font:bold 11px;"
                "min-height:44px;border-radius:5px;border:1px solid #555;}}"
                "QPushButton:hover{{border:2px solid #0f0;}}".format(clr))
            btn.clicked.connect(lambda checked, n=name: self.signal_move_pose.emit(n))
            pl.addWidget(btn, i // 3, i % 3)
        left.addWidget(g_pose)

        # 紧急停止
        self.btn_estop = QPushButton("紧急停止")
        self.btn_estop.setStyleSheet(
            "QPushButton{background:#8b0000;color:#fff;font:bold 16px;"
            "min-height:40px;border-radius:6px;}"
            "QPushButton:hover{background:#bb0000;}")
        self.btn_estop.clicked.connect(lambda: self.signal_stop.emit())
        left.addWidget(self.btn_estop)

        ly.addLayout(left, 1)

        # === 中: 舵机 + 动作 ===
        mid = QVBoxLayout()
        mid.setSpacing(6)

        g_servo = QGroupBox("舵机控制")
        sl = QGridLayout(g_servo)
        sl.setSpacing(4)
        servo_cfgs = [
            ("夹爪", 1, (100, 215)),
            ("摄像头", 2, (150, 180)),
        ]
        for i, (label, sid, rng) in enumerate(servo_cfgs):
            sl.addWidget(QLabel(label), i, 0)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(rng[0], rng[1])
            slider.setValue(rng[1])
            slider.valueChanged.connect(
                lambda v, sid=sid: self.signal_servo.emit(sid, float(v)))
            sl.addWidget(slider, i, 1)
            val = QLabel(str(rng[1]))
            val.setStyleSheet("color:#0ff;font:bold 11px;min-width:30px;")
            slider.valueChanged.connect(lambda v, lbl=val: lbl.setText(str(v)))
            sl.addWidget(val, i, 2)
        mid.addWidget(g_servo)

        g_move = QGroupBox("相对移动")
        ml = QGridLayout(g_move)
        ml.setSpacing(3)
        self.btn_fwd = QPushButton("▲ 前")
        self.btn_back = QPushButton("▼ 后")
        self.btn_left = QPushButton("◀ 左")
        self.btn_right = QPushButton("▶ 右")
        for btn, dx, dy in [(self.btn_fwd, 0, 30), (self.btn_back, 0, -30),
                            (self.btn_left, -30, 0), (self.btn_right, 30, 0)]:
            btn.setStyleSheet(
                "QPushButton{background:#333;color:#fff;min-height:36px;"
                "border-radius:4px;font-size:14px;}"
                "QPushButton:hover{background:#4a6a9c;}")
            btn.clicked.connect(lambda checked, a=dx, b=dy: self.signal_move_rel.emit(a, b))
        ml.addWidget(self.btn_fwd, 0, 1)
        ml.addWidget(self.btn_left, 1, 0)
        ml.addWidget(QWidget(), 1, 1)
        ml.addWidget(self.btn_right, 1, 2)
        ml.addWidget(self.btn_back, 2, 1)
        mid.addWidget(g_move)

        mid.addStretch()
        ly.addLayout(mid, 1)

        # === 右: XYZ 手控 ===
        right = QVBoxLayout()
        right.setSpacing(6)

        g_xyz = QGroupBox("XYZ 坐标控制")
        xl = QGridLayout(g_xyz)
        xl.setSpacing(4)
        self._xyz_sliders = {}
        self._xyz_labels = {}
        axes = [("X", -200, 200, 0.0), ("Y", 0, 400, 175.0), ("Z", 0, 300, 199.0)]
        for i, (axis, lo, hi, default) in enumerate(axes):
            xl.addWidget(QLabel(axis), i, 0)
            sld = QSlider(Qt.Horizontal)
            sld.setRange(int(lo * 10), int(hi * 10))
            sld.setValue(int(default * 10))
            sld.setStyleSheet("QSlider::groove:horizontal{background:#333;height:6px;border-radius:3px;}"
                              "QSlider::handle:horizontal{background:#5a8acc;width:14px;margin:-4px 0;border-radius:7px;}")
            xl.addWidget(sld, i, 1)
            self._xyz_sliders[axis] = sld
            lbl = QLabel("{:.1f}".format(default))
            lbl.setStyleSheet("color:#0ff;font:bold 11px;min-width:40px;")
            xl.addWidget(lbl, i, 2)
            self._xyz_labels[axis] = lbl
            sld.valueChanged.connect(lambda v, ll=lbl, ax=axis: ll.setText("{:.1f}".format(v / 10.0)))
        right.addWidget(g_xyz)

        g_log = QGroupBox("日志")
        gl2 = QVBoxLayout(g_log)
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumHeight(80)
        self._log.setStyleSheet("background:#0a0a1a;color:#0f0;font:10px monospace;")
        gl2.addWidget(self._log)
        right.addWidget(g_log)
        self.signal_log.connect(lambda m: self._log.append("[{}] {}".format(
            __import__("datetime").datetime.now().strftime("%H:%M:%S"), m)))

        ly.addLayout(right, 1)

    def update_joints(self, m1, m2, m3, m4):
        for i, v in enumerate([m1, m2, m3, m4], 1):
            self._joint_lbls[i].setText("M{}: {}".format(i, v))

    def _style(self):
        self.setStyleSheet("""
            QGroupBox{font-size:11px;font-weight:bold;color:#bbb;background:#1a1a2e;
                       border:1px solid #333;border-radius:5px;margin-top:6px;padding-top:14px;}
            QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 4px;}
            QLabel{color:#bbb;}
        """)

# ============================================================
#  Tab 1: 视觉检测
# ============================================================
class VisionPage(QWidget):
    """视觉页 — 摄像头画面 + YOLO/HSV + ArUco"""
    signal_detect_mode = Signal(int)  # 0=物料 1=色环 2=比赛
    signal_aruco_read = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._detection_str = "无检测"
        self._aruco_str = "---"
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        # 左: 视频区
        left = QVBoxLayout()
        left.setSpacing(6)

        self.cam_label = QLabel("摄像头画面")
        self.cam_label.setAlignment(Qt.AlignCenter)
        self.cam_label.setMinimumSize(500, 340)
        self.cam_label.setStyleSheet(
            "background:#0a0a15;border:2px solid #333;border-radius:6px;color:#555;font-size:14px;")
        left.addWidget(self.cam_label, 1)

        self.mask_label = QLabel("Mask")
        self.mask_label.setAlignment(Qt.AlignCenter)
        self.mask_label.setMinimumSize(500, 100)
        self.mask_label.setStyleSheet(
            "background:#0a0a15;border:1px solid #333;border-radius:4px;color:#555;")
        self.mask_label.setMaximumHeight(100)
        left.addWidget(self.mask_label)

        ly.addLayout(left, 2)

        # 右: 控制
        right = QVBoxLayout()
        right.setSpacing(6)

        # 检测模式
        g_mode = QGroupBox("检测模式")
        ml = QVBoxLayout(g_mode)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "YOLOv5 (物品检测)",
            "YOLOv5 + ArUco (比赛)",
            "HSV 物料检测",
            "HSV 色环检测",
        ])
        self.mode_combo.currentIndexChanged.connect(
            lambda i: self.signal_detect_mode.emit(
                # mode 0=物料 1=色环 2=YOLO比赛
                2 if i <= 1 else (i - 2)))
        ml.addWidget(self.mode_combo)
        right.addWidget(g_mode)

        # YOLO 结果
        g_yolo = QGroupBox("检测结果")
        yl = QGridLayout(g_yolo)
        yl.setSpacing(4)
        self.yolo_label = QLabel("无检测")
        self.yolo_label.setStyleSheet("color:#ff0;font:bold 16px;background:#1a1a30;padding:6px;border-radius:4px;")
        yl.addWidget(self.yolo_label, 0, 0, 1, 2)
        right.addWidget(g_yolo)

        # ArUco
        g_aruco = QGroupBox("ArUco 识别 (DICT_5X5_250)")
        al = QGridLayout(g_aruco)
        al.setSpacing(4)
        al.addWidget(QLabel("码ID:"), 0, 0)
        self.aruco_id_lbl = QLabel("---")
        self.aruco_id_lbl.setStyleSheet("color:#0ff;font:bold 18px;")
        al.addWidget(self.aruco_id_lbl, 0, 1)
        al.addWidget(QLabel("物品:"), 1, 0)
        self.aruco_item_lbl = QLabel("---")
        self.aruco_item_lbl.setStyleSheet("color:#ff0;font:bold 20px;")
        al.addWidget(self.aruco_item_lbl, 1, 1)
        al.addWidget(QLabel("目标区:"), 2, 0)
        self.aruco_zone_lbl = QLabel("---")
        self.aruco_zone_lbl.setStyleSheet("color:#f0f;font:bold 22px;")
        al.addWidget(self.aruco_zone_lbl, 2, 1)
        self.btn_scan = QPushButton("扫描 ArUco")
        self.btn_scan.setStyleSheet(
            "QPushButton{background:#3a5a8c;color:#fff;min-height:30px;border-radius:4px;}"
            "QPushButton:hover{background:#4a6a9c;}")
        self.btn_scan.clicked.connect(lambda: self.signal_aruco_read.emit())
        al.addWidget(self.btn_scan, 2, 0, 1, 2)
        right.addWidget(g_aruco)

        right.addStretch()
        ly.addLayout(right, 1)

    def set_camera_frame(self, qimage):
        if qimage and not qimage.isNull():
            scaled = qimage.scaled(self.cam_label.width(), self.cam_label.height(),
                                   Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.cam_label.setPixmap(QPixmap.fromImage(scaled))

    def set_mask_frame(self, qimage):
        if qimage and not qimage.isNull():
            scaled = qimage.scaled(self.mask_label.width(), self.mask_label.height(),
                                   Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.mask_label.setPixmap(QPixmap.fromImage(scaled))

    def update_detection(self, text, color="#ff0"):
        self.yolo_label.setText(text)
        lower = text.lower()
        if any(x in lower for x in ("tv", "ac", "fridge")) or any(x in text for x in ("电视机", "空调", "冰箱", "家电")):
            color = "#6cf"
        elif any(x in lower for x in ("clothes", "toothbrush", "tissue")) or any(x in text for x in ("衣服", "牙刷", "卫生纸", "日用品")):
            color = "#ffd60a"
        elif any(x in lower for x in ("apple", "banana", "orange")) or any(x in text for x in ("苹果", "香蕉", "橘子", "水果")):
            color = "#6f6"
        self.yolo_label.setStyleSheet("color:{};font:bold 16px;background:#1a1a30;"
                                      "padding:6px;border-radius:4px;".format(color))

    def update_aruco(self, aruco_id, zone="", item_name=""):
        self.aruco_id_lbl.setText(str(aruco_id) if aruco_id else "---")
        self.aruco_item_lbl.setText(item_name if item_name else "---")
        self.aruco_zone_lbl.setText(zone if zone else "---")

    def _style(self):
        self.setStyleSheet("""
            QGroupBox{font-size:11px;font-weight:bold;color:#bbb;background:#1a1a2e;
                       border:1px solid #333;border-radius:5px;margin-top:6px;padding-top:14px;}
            QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 4px;}
            QLabel{color:#bbb;}
            QComboBox{background:#2a2a3e;color:#fff;border:1px solid #555;border-radius:3px;padding:4px;}
        """)

# ============================================================
#  Tab 2: 任务流程
# ============================================================
class TaskPage(QWidget):
    """任务页 — 状态机 + 地图 + 日志"""
    signal_go = Signal()
    signal_stop = Signal()
    signal_return_f = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._step_idx = 0
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        # 左: 状态机 + 地图
        left = QVBoxLayout()
        left.setSpacing(6)

        g_state = QGroupBox("任务状态机")
        sl = QGridLayout(g_state)
        sl.setSpacing(3)
        self._step_lbls = []
        for i, name in enumerate(STEP_NAMES):
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("background:#222;color:#555;padding:3px 4px;border-radius:3px;font-size:10px;")
            sl.addWidget(lbl, i // 2, i % 2)
            self._step_lbls.append(lbl)
        left.addWidget(g_state)

        g_map = QGroupBox("场地导航")
        ml = QVBoxLayout(g_map)
        self.map_widget = MiniMap()
        ml.addWidget(self.map_widget)
        left.addWidget(g_map, 1)

        ly.addLayout(left, 1)

        # 右: 控制 + 日志
        right = QVBoxLayout()
        right.setSpacing(6)

        g_ctrl = QGroupBox("任务控制")
        cl = QVBoxLayout(g_ctrl)
        cl.setSpacing(4)
        btn_style = ("QPushButton{{min-height:36px;border-radius:5px;font:bold 14px;color:#fff;}}"
                     "QPushButton:hover{{border:2px solid #fff;}}")
        self.btn_go = QPushButton("▶ GO 开始比赛")
        self.btn_go.setStyleSheet(btn_style + "QPushButton{background:#2e8b57;}")
        self.btn_go.clicked.connect(lambda: self.signal_go.emit())
        cl.addWidget(self.btn_go)
        self.btn_stop = QPushButton("■ STOP 停止")
        self.btn_stop.setStyleSheet(btn_style + "QPushButton{background:#8b0000;}")
        self.btn_stop.clicked.connect(lambda: self.signal_stop.emit())
        cl.addWidget(self.btn_stop)
        self.btn_return = QPushButton("返回 F 区")
        self.btn_return.setStyleSheet(btn_style + "QPushButton{background:#3a5a8c;}")
        self.btn_return.clicked.connect(lambda: self.signal_return_f.emit())
        cl.addWidget(self.btn_return)
        right.addWidget(g_ctrl)

        g_log = QGroupBox("任务日志")
        ll = QVBoxLayout(g_log)
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumHeight(120)
        self._log.setStyleSheet("background:#0a0a1a;color:#0f0;font:10px monospace;")
        ll.addWidget(self._log)
        right.addWidget(g_log)

        self.status_lbl = QLabel("● 等待比赛开始")
        self.status_lbl.setStyleSheet("color:#aaa;font:bold 13px;padding:4px;background:#111;border-radius:4px;")
        right.addWidget(self.status_lbl)

        ly.addLayout(right, 1)

    def set_active_step(self, idx):
        for i, lbl in enumerate(self._step_lbls):
            if i < idx:
                lbl.setStyleSheet("background:#2a5a2f;color:#afa;padding:3px 4px;border-radius:3px;font-size:10px;")
            elif i == idx:
                lbl.setStyleSheet("background:#4a8c3f;color:#fff;font-weight:bold;padding:3px 4px;border-radius:3px;font-size:10px;")
            else:
                lbl.setStyleSheet("background:#222;color:#555;padding:3px 4px;border-radius:3px;font-size:10px;")
        self._step_idx = idx

    def set_car_pos(self, x, y):
        self.map_widget.set_car(x, y)

    def set_route(self, pts):
        self.map_widget.set_route(pts)

    def add_done_point(self, name):
        self.map_widget.add_done(name)

    def reset_all(self):
        for lbl in self._step_lbls:
            lbl.setStyleSheet("background:#222;color:#555;padding:3px 4px;border-radius:3px;font-size:10px;")
        self.map_widget.reset()
        self._log.clear()
        self.status_lbl.setText("● 等待比赛开始")
        self.status_lbl.setStyleSheet("color:#aaa;font:bold 13px;padding:4px;background:#111;border-radius:4px;")

    def add_log(self, msg):
        import datetime
        self._log.append("[{}] {}".format(datetime.datetime.now().strftime("%H:%M:%S"), msg))

    def set_status(self, text, color="#ff0"):
        self.status_lbl.setText("● " + text)
        self.status_lbl.setStyleSheet(
            "color:{};font:bold 13px;padding:4px;background:#111;border-radius:4px;".format(color))

    def _style(self):
        self.setStyleSheet("""
            QGroupBox{font-size:11px;font-weight:bold;color:#bbb;background:#1a1a2e;
                       border:1px solid #333;border-radius:5px;margin-top:6px;padding-top:14px;}
            QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 4px;}
            QLabel{color:#bbb;}
        """)


# ============================================================
#  Tab 3: 比赛显示
# ============================================================
class CompetitionDisplayPage(QWidget):
    """比赛显示页 — 倒计时、检测、进度"""
    signal_go = Signal()
    signal_stop = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer_sec = 20 * 60
        self._timer_active = False
        self._tick_timer = QTimer()
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.setInterval(1000)
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        # 左: 倒计时 + 检测
        left = QVBoxLayout()
        left.setSpacing(6)

        g_timer = QGroupBox("比赛倒计时")
        tl = QVBoxLayout(g_timer)
        self.timer_lbl = QLabel("20:00")
        self.timer_lbl.setAlignment(Qt.AlignCenter)
        self.timer_lbl.setStyleSheet(
            "font:bold 48px monospace;color:#0f0;background:#111;"
            "border:3px solid #0f0;border-radius:10px;padding:10px;")
        tl.addWidget(self.timer_lbl)
        left.addWidget(g_timer)

        g_detect = QGroupBox("检测信息")
        dl = QGridLayout(g_detect)
        dl.setSpacing(4)
        dl.addWidget(QLabel("物品:"), 0, 0)
        self.det_item = QLabel("---")
        self.det_item.setStyleSheet("color:#ff0;font:bold 18px;")
        dl.addWidget(self.det_item, 0, 1)
        dl.addWidget(QLabel("置信度:"), 1, 0)
        self.det_conf = QLabel("---")
        self.det_conf.setStyleSheet("color:#0f0;font:bold 16px;")
        dl.addWidget(self.det_conf, 1, 1)
        dl.addWidget(QLabel("ArUco ID:"), 2, 0)
        self.det_aruco = QLabel("---")
        self.det_aruco.setStyleSheet("color:#0ff;font:bold 16px;")
        dl.addWidget(self.det_aruco, 2, 1)
        dl.addWidget(QLabel("物品名:"), 3, 0)
        self.det_aruco_item = QLabel("---")
        self.det_aruco_item.setStyleSheet("color:#ff0;font:bold 18px;")
        dl.addWidget(self.det_aruco_item, 3, 1)
        dl.addWidget(QLabel("目标:"), 4, 0)
        self.det_zone = QLabel("---")
        self.det_zone.setStyleSheet("color:#f0f;font:bold 22px;")
        dl.addWidget(self.det_zone, 4, 1)
        left.addWidget(g_detect)

        ly.addLayout(left, 1)

        # 右: 进度 + 控制
        right = QVBoxLayout()
        right.setSpacing(6)

        g_prog = QGroupBox("搬运进度")
        pl = QVBoxLayout(g_prog)
        self._done_lbls = {}
        items = [(1, "肉类"), (2, "蔬菜"), (3, "水果"), (4, "饮料")]
        for iid, name in items:
            lbl = QLabel("○ {}".format(name))
            lbl.setStyleSheet("color:#555;font-size:13px;")
            pl.addWidget(lbl)
            self._done_lbls[iid] = lbl
        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 4)
        self.prog_bar.setTextVisible(True)
        self.prog_bar.setMaximumHeight(16)
        self.prog_bar.setStyleSheet(
            "QProgressBar{background:#222;border:1px solid #444;border-radius:3px;text-align:center;color:#fff;}"
            "QProgressBar::chunk{background:#4a8c3f;border-radius:2px;}")
        pl.addWidget(self.prog_bar)
        right.addWidget(g_prog)

        g_ctrl = QGroupBox("比赛控制")
        cl = QVBoxLayout(g_ctrl)
        cl.setSpacing(4)
        self.btn_go2 = QPushButton("▶ GO!")
        self.btn_go2.setStyleSheet(
            "QPushButton{background:#2e8b57;color:#fff;font:bold 18px;min-height:45px;border-radius:6px;}"
            "QPushButton:hover{background:#3e9b67;}")
        self.btn_go2.clicked.connect(lambda: self.signal_go.emit())
        cl.addWidget(self.btn_go2)
        self.btn_stop2 = QPushButton("■ STOP")
        self.btn_stop2.setStyleSheet(
            "QPushButton{background:#8b0000;color:#fff;font:bold 16px;min-height:38px;border-radius:6px;}"
            "QPushButton:hover{background:#ab0000;}")
        self.btn_stop2.clicked.connect(lambda: self.signal_stop.emit())
        cl.addWidget(self.btn_stop2)
        right.addWidget(g_ctrl)

        self.state_lbl = QLabel("● IDLE")
        self.state_lbl.setStyleSheet("color:#aaa;font:bold 14px;padding:6px;background:#111;border-radius:4px;")
        right.addWidget(self.state_lbl)

        ly.addLayout(right, 1)

    def mark_done(self, item_id):
        lbl = self._done_lbls.get(item_id)
        if lbl:
            lbl.setText("● {}".format({
                0: "电视机", 1: "苹果", 2: "衣服",
                3: "牙刷", 4: "空调", 5: "香蕉",
                6: "卫生纸", 7: "橘子", 8: "冰箱",
            }.get(item_id, "?")))
            lbl.setStyleSheet("color:#0f0;font-size:13px;font-weight:bold;")
        self.prog_bar.setValue(self.prog_bar.value() + 1)

    def update_detect(self, item_name="---", conf=0, aruco_id=0, zone="", aruco_item=""):
        self.det_item.setText(item_name)
        self.det_conf.setText("{:.0%}".format(conf) if conf else "---")
        self.det_aruco.setText(str(aruco_id) if aruco_id else "---")
        self.det_aruco_item.setText(aruco_item if aruco_item else "---")
        self.det_zone.setText(zone if zone else "---")

    def update_state(self, state_text):
        cmap = {"IDLE": ("● IDLE", "#aaa"), "SEARCH": ("● 搜索中", "#ff0"),
                "NAVIGATE": ("● 导航中", "#0ff"), "PLACE": ("● 放置中", "#f0f"),
                "DONE": ("● 完成!", "#0f0"), "RETURN": ("● 返航中", "#ff0")}
        txt, clr = cmap.get(state_text, ("● " + state_text, "#0f0"))
        self.state_lbl.setText(txt)
        self.state_lbl.setStyleSheet("color:{};font:bold 14px;padding:6px;background:#111;border-radius:4px;".format(clr))

    def start_timer(self):
        self._timer_sec = 20 * 60
        self._timer_active = True
        self._tick_timer.start()

    def stop_timer(self):
        self._timer_active = False
        self._tick_timer.stop()

    def reset(self):
        self.stop_timer()
        self._timer_sec = 20 * 60
        self.timer_lbl.setText("20:00")
        self.timer_lbl.setStyleSheet(
            "font:bold 48px monospace;color:#0f0;background:#111;"
            "border:3px solid #0f0;border-radius:10px;padding:10px;")
        self.det_item.setText("---")
        self.det_conf.setText("---")
        self.det_aruco.setText("---")
        self.det_aruco_item.setText("---")
        self.det_zone.setText("---")
        self.prog_bar.setValue(0)
        for iid, lbl in self._done_lbls.items():
            lbl.setText("○ {}".format({
                0: "电视机", 1: "苹果", 2: "衣服",
                3: "牙刷", 4: "空调", 5: "香蕉",
                6: "卫生纸", 7: "橘子", 8: "冰箱",
            }.get(iid, "?")))
            lbl.setStyleSheet("color:#555;font-size:13px;")
        self.state_lbl.setText("● IDLE")
        self.state_lbl.setStyleSheet("color:#aaa;font:bold 14px;padding:6px;background:#111;border-radius:4px;")

    def _tick(self):
        if self._timer_sec > 0:
            self._timer_sec -= 1
        m, s = divmod(self._timer_sec, 60)
        self.timer_lbl.setText("{:02d}:{:02d}".format(m, s))
        if self._timer_sec < 120:
            self.timer_lbl.setStyleSheet(
                "font:bold 48px monospace;color:#f00;background:#200;"
                "border:3px solid #f00;border-radius:10px;padding:10px;")

    def _style(self):
        self.setStyleSheet("""
            QGroupBox{font-size:11px;font-weight:bold;color:#bbb;background:#1a1a2e;
                       border:1px solid #333;border-radius:5px;margin-top:6px;padding-top:14px;}
            QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 4px;}
            QLabel{color:#bbb;}
        """)
