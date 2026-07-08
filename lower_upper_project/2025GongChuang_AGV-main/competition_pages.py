# -*- coding: utf-8 -*-
"""
比赛专用四页面 UI — 更新版视频界面
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QPushButton, QLabel, QSlider, QTextEdit, QProgressBar,
    QComboBox, QFrame, QSizePolicy, QSpacerItem, QSplitter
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

        # Current route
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
    """机械臂控制页"""
    signal_move_pose = Signal(str)
    signal_move_rel = Signal(int, int)
    signal_servo = Signal(int, float)
    signal_stop = Signal()
    signal_log = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._joint_vals = [0, 0, 0, 0]
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        left = QVBoxLayout()
        left.setSpacing(6)

        g_joint = QGroupBox("关节位置 (脉冲)")
        gl = QGridLayout(g_joint)
        gl.setSpacing(4)
        self._joint_lbls = {}
        for i in range(1, 5):
            lbl = QLabel("M{}: 0".format(i))
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "background:#1a1a30;color:#0f0;font:bold 14px monospace;"
                "border:1px solid #333;border-radius:4px;padding:6px;")
            gl.addWidget(lbl, 0, i - 1)
            self._joint_lbls[i] = lbl
        left.addWidget(g_joint)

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
                "QPushButton:hover{{background:{};border:1px solid #fff;}}".format(clr, clr))
            btn.clicked.connect(lambda _, n=name: self.signal_move_pose.emit(n))
            pl.addWidget(btn, i // 3, i % 3)
        left.addWidget(g_pose)

        # 手控
        g_hand = QGroupBox("XYZ 手控")
        hl = QGridLayout(g_hand)
        hl.setSpacing(4)
        hl.addWidget(QLabel("  X"), 0, 0)
        self.btn_x_up = QPushButton("← X+"); self.btn_x_left = QPushButton("X- →")
        self.btn_x_right = QPushButton("→ X-"); self.btn_x_down = QPushButton("X+ ←")
        for btn in [self.btn_x_up, self.btn_x_down, self.btn_x_left, self.btn_x_right]:
            btn.setStyleSheet("QPushButton{background:#3a4a6a;color:#fff;min-height:36px;border-radius:4px;}"
                              "QPushButton:hover{background:#5a6a8a;}")
        hl.addWidget(self.btn_x_left, 1, 0)
        hl.addWidget(self.btn_x_right, 1, 1)
        hl.addWidget(self.btn_x_up, 1, 2)
        hl.addWidget(self.btn_x_down, 1, 3)
        left.addWidget(g_hand)

        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setMaximumWidth(380)
        ly.addWidget(left_w)

        # 中: XYZ 手动控制
        mid = QVBoxLayout()
        mid.setSpacing(6)

        g_xyz = QGroupBox("XYZ 坐标 (mm)")
        xl = QGridLayout(g_xyz)
        xl.setSpacing(4)
        labels = [("X:", 0, 0), ("Y:", 1, 0), ("Z:", 2, 0)]
        self._xyz_entries = {}
        for txt, r, c in labels:
            xl.addWidget(QLabel(txt), r, c)
            e = QLabel("0")
            e.setStyleSheet("background:#1a1a30;color:#fff;font:bold 18px monospace;padding:8px;border:1px solid #444;border-radius:4px;")
            xl.addWidget(e, r, c + 1)
            self._xyz_entries[txt[0]] = e
        mid.addWidget(g_xyz)

        g_move = QGroupBox("增量移动 (mm)")
        ml = QGridLayout(g_move)
        for i, (txt, off, clr) in enumerate([
            ("X+ 10mm", (10, 0), "#3a6a4a"), ("X- 10mm", (-10, 0), "#6a4a4a"),
            ("Y+ 10mm", (0, 10), "#3a5a6a"), ("Y- 10mm", (0, -10), "#6a5a4a"),
        ]):
            btn = QPushButton(txt)
            dx, dy = off
            btn.clicked.connect(lambda _, a=dx, b=dy: self.signal_move_rel.emit(a, b))
            btn.setStyleSheet(
                "QPushButton{{background:{};color:#fff;min-height:32px;border-radius:4px;}}"
                "QPushButton:hover{{background:{};}}".format(clr, clr))
            ml.addWidget(btn, i // 2, i % 2)
        mid.addWidget(g_move)
        mid.addStretch()
        ly.addLayout(mid, 1)

        # 右: 舵机
        right = QVBoxLayout()
        right.setSpacing(6)

        g_servo = QGroupBox("舵机控制")
        sl = QGridLayout(g_servo)
        sl.setSpacing(4)
        sl.addWidget(QLabel("选择舵机:"), 0, 0)
        self.servo_combo = QComboBox()
        self.servo_combo.addItems(["舵机1: 夹爪", "舵机2: 倾斜", "舵机3: 旋转", "舵机4: 升降"])
        sl.addWidget(self.servo_combo, 0, 1)
        sl.addWidget(QLabel("角度 (0-180):"), 1, 0)
        self.servo_angle = QLabel("90")
        self.servo_angle.setStyleSheet("background:#1a1a30;color:#0ff;font:bold 18px;padding:4px;border:1px solid #444;border-radius:4px;")
        sl.addWidget(self.servo_angle, 1, 1)
        self.servo_slider = QSlider(Qt.Horizontal)
        self.servo_slider.setRange(0, 180)
        self.servo_slider.setValue(90)
        self.servo_slider.valueChanged.connect(lambda v: self.servo_angle.setText(str(v)))
        sl.addWidget(self.servo_slider, 2, 0, 1, 2)
        btn_servo = QPushButton("执行舵机")
        btn_servo.setStyleSheet("QPushButton{background:#6a4a8c;color:#fff;min-height:36px;border-radius:4px;}"
                                "QPushButton:hover{background:#8a6aac;}")
        btn_servo.clicked.connect(
            lambda: self.signal_servo.emit(self.servo_combo.currentIndex() + 1, self.servo_slider.value()))
        sl.addWidget(btn_servo, 3, 0, 1, 2)
        right.addWidget(g_servo)

        g_stop = QGroupBox("急停")
        sl2 = QVBoxLayout(g_stop)
        btn_stop = QPushButton("⏹ 紧急停止")
        btn_stop.setStyleSheet(
            "QPushButton{background:#8c2a2a;color:#fff;font:bold 18px;min-height:50px;border-radius:6px;}"
            "QPushButton:hover{background:#ac3a3a;}")
        btn_stop.clicked.connect(self.signal_stop.emit)
        sl2.addWidget(btn_stop)
        right.addWidget(g_stop)

        right.addStretch()
        right_w = QWidget()
        right_w.setLayout(right)
        right_w.setMaximumWidth(240)
        ly.addWidget(right_w)

    def _style(self):
        self.setStyleSheet("QGroupBox{color:#ccc;font:bold 12px;border:1px solid #444;border-radius:6px;margin-top:10px;padding-top:10px;}"
                           "QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px;}"
                           "QComboBox{background:#1a1a30;color:#fff;padding:4px;border:1px solid #555;border-radius:4px;}")

    def update_joints(self, c1, c2, c3, c4):
        vals = [c1, c2, c3, c4]
        for i, v in enumerate(vals):
            if self._joint_vals[i] != v:
                self._joint_vals[i] = v
                self._joint_lbls[i + 1].setText("M{}: {}".format(i + 1, v))


# ============================================================
#  Tab 1: 视觉检测 — 更新版
# ============================================================
class VisionPage(QWidget):
    """视觉页 — 大画面摄像头 + YOLO/HSV + ArUco"""
    signal_detect_mode = Signal(int)
    signal_aruco_read = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._detection_str = "无检测"
        self._aruco_str = "---"
        self._detection_items = []  # 用于在Qt侧画YOLO框
        self._cached_pixmap = None
        self._setup()
        self._style()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(6, 6, 6, 6)
        ly.setSpacing(8)

        # === 左: 视频区 （大画面）===
        left = QVBoxLayout()
        left.setSpacing(6)

        self.cam_label = QLabel()
        self.cam_label.setAlignment(Qt.AlignCenter)
        self.cam_label.setMinimumSize(640, 400)
        self.cam_label.setStyleSheet(
            "background:#0a0a15;border:2px solid #444;border-radius:6px;color:#555;font-size:14px;")
        self.cam_label.setText("等待摄像头画面...")
        left.addWidget(self.cam_label, 1)

        # 下方: mask 小窗口 + 检测信息
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        self.mask_label = QLabel("Mask")
        self.mask_label.setAlignment(Qt.AlignCenter)
        self.mask_label.setMinimumSize(200, 120)
        self.mask_label.setStyleSheet(
            "background:#0a0a15;border:1px solid #444;border-radius:4px;color:#555;")
        bottom.addWidget(self.mask_label)

        # 检测信息面板
        info_box = QGroupBox("检测信息")
        info_l = QVBoxLayout(info_box)
        info_l.setSpacing(2)
        self.yolo_label = QLabel("无检测")
        self.yolo_label.setStyleSheet("color:#ff0;font:bold 14px;background:#1a1a30;padding:6px;border-radius:4px;")
        info_l.addWidget(self.yolo_label)
        self.fps_label = QLabel("FPS: --")
        self.fps_label.setStyleSheet("color:#0f0;font:12px monospace;")
        info_l.addWidget(self.fps_label)
        self.res_label = QLabel("分辨率: --")
        self.res_label.setStyleSheet("color:#888;font:11px;")
        info_l.addWidget(self.res_label)
        bottom.addWidget(info_box, 1)

        left.addLayout(bottom)
        ly.addLayout(left, 2)

        # === 右: 控制面板 ===
        right = QVBoxLayout()
        right.setSpacing(6)

        # 检测模式
        g_mode = QGroupBox("检测模式")
        ml = QVBoxLayout(g_mode)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "YOLO + ArUco (比赛)",
            "HSV 物料检测",
            "HSV 色环检测",
        ])
        self.mode_combo.currentIndexChanged.connect(
            lambda i: self.signal_detect_mode.emit(
                2 if i == 0 else (0 if i == 1 else 1)))
        ml.addWidget(self.mode_combo)
        right.addWidget(g_mode)

        # 检测结果
        g_yolo = QGroupBox("检测结果")
        yl = QGridLayout(g_yolo)
        yl.setSpacing(4)
        yl.addWidget(QLabel("物品:"), 0, 0)
        self.item_label = QLabel("---")
        self.item_label.setStyleSheet("color:#ff0;font:bold 20px;")
        yl.addWidget(self.item_label, 0, 1)
        yl.addWidget(QLabel("置信度:"), 1, 0)
        self.conf_label = QLabel("---")
        self.conf_label.setStyleSheet("color:#0f0;font:bold 16px;")
        yl.addWidget(self.conf_label, 1, 1)
        yl.addWidget(QLabel("坐标:"), 2, 0)
        self.pos_label = QLabel("---")
        self.pos_label.setStyleSheet("color:#0ff;font:12px;")
        yl.addWidget(self.pos_label, 2, 1)
        right.addWidget(g_yolo)

        # ArUco
        g_aruco = QGroupBox("ArUco (DICT_5X5_250)")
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
        al.addWidget(self.btn_scan, 3, 0, 1, 2)
        right.addWidget(g_aruco)

        right.addStretch()
        ly.addLayout(right, 1)

    def set_camera_frame(self, qimage, detections=None):
        """显示摄像头画面，可选带YOLO检测框叠加"""
        if qimage is None or qimage.isNull():
            return
        try:
            w = self.cam_label.width()
            h = self.cam_label.height()
            if w <= 0 or h <= 0:
                return
            scaled = qimage.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pix = QPixmap.fromImage(scaled)

            # 如果YOLO有检测结果，直接在pixmap上画框
            if detections:
                painter = QPainter(pix)
                painter.setRenderHint(QPainter.Antialiasing)
                pw = pix.width(); ph = pix.height()
                # 缩放因子（从原图到pixmap）
                sx = pw / qimage.width() if qimage.width() > 0 else 1
                sy = ph / qimage.height() if qimage.height() > 0 else 1

                for det in detections:
                    bbox = det.get("b", [0,0,0,0])
                    conf = det.get("c", 0)
                    name = det.get("n", "?")
                    item_id = det.get("i", 0)

                    x1 = int(bbox[0] * sx)
                    y1 = int(bbox[1] * sy)
                    x2 = int(bbox[2] * sx)
                    y2 = int(bbox[3] * sy)

                    pen = QPen(QColor(0, 255, 0), 2)
                    painter.setPen(pen)
                    painter.drawRect(x1, y1, x2 - x1, y2 - y1)

                    # 中心点
                    painter.setBrush(QColor(0, 255, 0, 180))
                    painter.setPen(Qt.NoPen)
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    painter.drawEllipse(QPointF(cx, cy), 4, 4)

                    # 标签背景
                    label = "{} {:.0f}%".format(name, conf * 100)
                    font = QFont("sans-serif", 10, QFont.Bold)
                    painter.setFont(font)
                    fm = painter.fontMetrics()
                    tw = fm.horizontalAdvance(label) + 8
                    th = fm.height() + 4
                    painter.setBrush(QColor(0, 180, 0, 180))
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(x1, y1 - th - 2, tw, th, 3, 3)
                    painter.setPen(QColor(255, 255, 255))
                    painter.drawText(x1 + 4, y1 - 4, label)

                painter.end()

            self.cam_label.setPixmap(pix)
            self._cached_pixmap = pix
        except Exception:
            pass

    def set_mask_frame(self, qimage):
        if qimage is None or qimage.isNull():
            return
        try:
            w = self.mask_label.width()
            h = self.mask_label.height()
            if w <= 0 or h <= 0:
                return
            scaled = qimage.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.mask_label.setPixmap(QPixmap.fromImage(scaled))
        except Exception:
            pass

    def update_detection(self, text, color="#ff0"):
        self.yolo_label.setText(text)
        lower = text.lower()
        if any(x in lower for x in ("tv", "ac", "fridge")) or any(x in text for x in ("电视机", "空调", "冰箱", "家电")):
            color = "#6cf"
        elif any(x in lower for x in ("clothes", "toothbrush", "tissue")) or any(x in text for x in ("衣服", "牙刷", "卫生纸", "日用品")):
            color = "#ffd60a"
        elif any(x in lower for x in ("apple", "banana", "orange")) or any(x in text for x in ("苹果", "香蕉", "橘子", "水果")):
            color = "#6f6"
        self.yolo_label.setStyleSheet("color:{};".format(color))

    def update_detection_info(self, item_id, conf, cx, cy, bbox):
        """更新检测结果面板"""
        names = {
            0: "电视机", 1: "苹果", 2: "衣服",
            3: "牙刷", 4: "空调", 5: "香蕉",
            6: "卫生纸", 7: "橘子", 8: "冰箱",
        }
        name = names.get(item_id, "未知({})".format(item_id))
        self.item_label.setText(name)
        if conf > 0:
            self.conf_label.setText("{:.1f}%".format(conf * 100))
        else:
            self.conf_label.setText("---")
        if cx > 0 and cy > 0:
            self.pos_label.setText("({}, {})".format(cx, cy))
        else:
            self.pos_label.setText("---")

    def update_aruco(self, aruco_id, item_name, zone):
        self.aruco_id_lbl.setText("{}".format(aruco_id) if aruco_id > 0 else "---")
        self.aruco_item_lbl.setText(item_name if item_name else "---")
        self.aruco_zone_lbl.setText(zone if zone else "---")

    def set_fps(self, fps):
        self.fps_label.setText("FPS: {:.1f}".format(fps))

    def set_resolution(self, w, h):
        self.res_label.setText("分辨率: {}×{}".format(w, h))

    def set_detections(self, detections):
        """缓存检测结果用于Qt绘制"""
        self._detection_items = detections if detections else []

    def _style(self):
        self.setStyleSheet(
            "QGroupBox{color:#ccc;font:bold 12px;border:1px solid #444;border-radius:6px;"
            "margin-top:10px;padding-top:10px;}"
            "QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px;}"
            "QComboBox{background:#1a1a30;color:#fff;padding:4px;border:1px solid #555;border-radius:4px;}")


# ============================================================
#  Tab 2: 任务流程
# ============================================================
class TaskPage(QWidget):
    """任务流程页 — 10步状态机 + 地图 + 日志"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._logs = []
        self._setup()

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(8)

        # 左: 10步流程
        left = QVBoxLayout()
        left.setSpacing(4)
        g_steps = QGroupBox("任务步骤")
        sl = QVBoxLayout(g_steps)
        sl.setSpacing(3)
        self._step_btns = {}
        for i, name in enumerate(STEP_NAMES):
            btn = QPushButton("{:2d}/10  {}".format(i + 1, name))
            btn.setEnabled(False)
            btn.setStyleSheet(
                "QPushButton{background:#1a1a30;color:#888;text-align:left;padding:6px 10px;"
                "border:1px solid #333;border-radius:4px;}"
                "QPushButton:disabled{color:#555;}")
            sl.addWidget(btn)
            self._step_btns[i + 1] = btn
        left.addWidget(g_steps)
        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setMaximumWidth(200)
        ly.addWidget(left_w)

        # 中: 地图
        mid = QVBoxLayout()
        self.map = MiniMap()
        mid.addWidget(self.map, 1)
        ly.addLayout(mid, 2)

        # 右: 日志
        right = QVBoxLayout()
        g_log = QGroupBox("运行日志")
        gl = QVBoxLayout(g_log)
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setStyleSheet(
            "background:#0a0a15;color:#0f0;font:11px monospace;border:1px solid #333;")
        gl.addWidget(self.log_area)
        btn_clear = QPushButton("清空日志")
        btn_clear.setStyleSheet(
            "QPushButton{background:#3a3a4a;color:#ccc;min-height:24px;border-radius:4px;}"
            "QPushButton:hover{background:#5a5a6a;}")
        btn_clear.clicked.connect(self.clear_logs)
        gl.addWidget(btn_clear)
        right.addWidget(g_log)
        ly.addLayout(right, 1)

    def update_step(self, step_idx, state="active"):
        """state: active/done/error"""
        if step_idx not in self._step_btns:
            return
        btn = self._step_btns[step_idx]
        colors = {"active": ("#2a4a2a", "#0f0", True),
                  "done": ("#2a4a2a", "#0f0", False),
                  "error": ("#4a2a2a", "#f66", False)}
        bg, fg, en = colors.get(state, ("#1a1a30", "#888", False))
        btn.setStyleSheet(
            "QPushButton{background:{};color:{};text-align:left;padding:6px 10px;"
            "border:1px solid {};border-radius:4px;}}".format(bg, fg, fg))
        btn.setEnabled(en)

    def add_log(self, msg):
        self._logs.append(msg)
        if len(self._logs) > 500:
            self._logs.pop(0)
        self.log_area.append(msg)
        self.log_area.verticalScrollBar().setValue(
            self.log_area.verticalScrollBar().maximum())

    def clear_logs(self):
        self._logs.clear()
        self.log_area.clear()

    def reset_steps(self):
        for btn in self._step_btns.values():
            btn.setStyleSheet(
                "QPushButton{background:#1a1a30;color:#888;text-align:left;padding:6px 10px;"
                "border:1px solid #333;border-radius:4px;}"
                "QPushButton:disabled{color:#555;}")
            btn.setEnabled(False)


# ============================================================
#  Tab 3: 比赛控制
# ============================================================
class CompetitionDisplayPage(QWidget):
    """比赛控制页"""
    signal_go = Signal()
    signal_stop = Signal()
    signal_reset = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup()
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._running = False
        self._elapsed = 0

    def _setup(self):
        ly = QHBoxLayout(self)
        ly.setContentsMargins(8, 8, 8, 8)
        ly.setSpacing(10)

        # 左: 倒计时
        left = QVBoxLayout()
        left.setSpacing(6)

        g_timer = QGroupBox("比赛倒计时")
        tl = QVBoxLayout(g_timer)
        tl.setAlignment(Qt.AlignCenter)
        self.time_label = QLabel("20:00")
        self.time_label.setStyleSheet(
            "color:#0ff;font:bold 52px monospace;background:#0a0a15;"
            "border:2px solid #0ff;border-radius:12px;padding:16px;")
        self.time_label.setAlignment(Qt.AlignCenter)
        tl.addWidget(self.time_label)
        status_l = QHBoxLayout()
        self.status_light = QLabel("●")
        self.status_light.setStyleSheet("color:#666;font:24px;")
        status_l.addWidget(self.status_light)
        self.status_text = QLabel("等待开始")
        self.status_text.setStyleSheet("color:#888;font:bold 14px;")
        status_l.addWidget(self.status_text)
        tl.addLayout(status_l)
        left.addWidget(g_timer)

        g_ctrl = QGroupBox("控制")
        cl = QHBoxLayout(g_ctrl)
        cl.setSpacing(8)
        self.btn_go = QPushButton("▶ 开始")
        self.btn_go.setStyleSheet(
            "QPushButton{background:#2a6a2a;color:#fff;font:bold 16px;min-height:44px;"
            "min-width:100px;border-radius:6px;}QPushButton:hover{background:#3a8a3a;}")
        self.btn_go.clicked.connect(lambda: self.signal_go.emit())
        cl.addWidget(self.btn_go)
        self.btn_stop = QPushButton("⏹ 停止")
        self.btn_stop.setStyleSheet(
            "QPushButton{background:#8c2a2a;color:#fff;font:bold 16px;min-height:44px;"
            "min-width:100px;border-radius:6px;}QPushButton:hover{background:#ac3a3a;}")
        self.btn_stop.clicked.connect(lambda: self.signal_stop.emit())
        cl.addWidget(self.btn_stop)
        self.btn_reset = QPushButton("↺ 重置")
        self.btn_reset.setStyleSheet(
            "QPushButton{background:#5a5a3a;color:#fff;font:bold 16px;min-height:44px;"
            "min-width:100px;border-radius:6px;}QPushButton:hover{background:#7a7a5a;}")
        self.btn_reset.clicked.connect(lambda: self.signal_reset.emit())
        cl.addWidget(self.btn_reset)
        left.addWidget(g_ctrl)

        g_order = QGroupBox("物品目标顺序")
        ol = QVBoxLayout(g_order)
        ol.setSpacing(2)
        self.order_display = QLabel("<等待二维码>")
        self.order_display.setStyleSheet(
            "color:#ff0;font:bold 14px;background:#1a1a30;padding:8px;"
            "border:1px solid #555;border-radius:4px;min-height:40px;")
        ol.addWidget(self.order_display)
        left.addWidget(g_order)

        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setMaximumWidth(300)
        ly.addWidget(left_w)

        # 中间: 地图
        mid = QVBoxLayout()
        self.map = MiniMap()
        mid.addWidget(self.map, 1)
        ly.addLayout(mid, 2)

        # 右: 进度与检测区
        right = QVBoxLayout()
        right.setSpacing(6)

        g_prog = QGroupBox("任务进度")
        pl = QVBoxLayout(g_prog)
        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 10)
        self.prog_bar.setValue(0)
        self.prog_bar.setTextVisible(True)
        self.prog_bar.setStyleSheet(
            "QProgressBar{background:#1a1a30;border:1px solid #444;border-radius:4px;"
            "text-align:center;color:#fff;height:28px;}"
            "QProgressBar::chunk{background:#2a7a2a;border-radius:4px;}")
        pl.addWidget(self.prog_bar)
        self.step_text = QLabel("就绪")
        self.step_text.setStyleSheet("color:#ccc;font:bold 12px;")
        pl.addWidget(self.step_text)
        right.addWidget(g_prog)

        g_item = QGroupBox("当前检测")
        il = QGridLayout(g_item)
        il.setSpacing(4)
        items = [("肉类", "#f66"), ("蔬菜", "#0f0"), ("水果", "#ff0"), ("饮料", "#0ff")]
        for i, (nm, clr) in enumerate(items):
            lbl = QLabel(nm + ": ✗")
            lbl.setStyleSheet("color:{};font:bold 14px;".format(clr))
            il.addWidget(lbl, i // 2, i % 2)
            setattr(self, "_item_{}".format(i + 1), lbl)
        right.addWidget(g_item)

        g_aruco = QGroupBox("ArUco 检测区")
        al = QVBoxLayout(g_aruco)
        self.aruco_display = QLabel("等待识别...")
        self.aruco_display.setStyleSheet(
            "color:#0ff;font:bold 12px;background:#1a1a30;padding:8px;"
            "border:1px solid #555;border-radius:4px;min-height:60px;")
        al.addWidget(self.aruco_display)
        right.addWidget(g_aruco)

        right.addStretch()
        ly.addLayout(right, 1)

    def start_timer(self):
        self._running = True
        self._elapsed = 0
        self._timer.start(1000)
        self.status_light.setStyleSheet("color:#0f0;font:24px;")
        self.status_text.setText("比赛进行中")
        self.status_text.setStyleSheet("color:#0f0;font:bold 14px;")

    def stop_timer(self):
        self._running = False
        self._timer.stop()
        self.status_light.setStyleSheet("color:#f60;font:24px;")
        self.status_text.setText("已停止")
        self.status_text.setStyleSheet("color:#f60;font:bold 14px;")

    def reset_timer(self):
        self._running = False
        self._timer.stop()
        self._elapsed = 0
        self.time_label.setText("20:00")
        self.prog_bar.setValue(0)
        self.step_text.setText("就绪")
        self.status_light.setStyleSheet("color:#666;font:24px;")
        self.status_text.setText("等待开始")
        self.status_text.setStyleSheet("color:#888;font:bold 14px;")

    def _tick(self):
        self._elapsed += 1
        remaining = max(0, 20 * 60 - self._elapsed)
        m, s = divmod(remaining, 60)
        self.time_label.setText("{:02d}:{:02d}".format(m, s))
        if remaining <= 0:
            self.stop_timer()

    def update_step(self, step_idx, total=10):
        self.prog_bar.setValue(step_idx)
        self.step_text.setText("步骤 {}/{}".format(step_idx, total))

    def set_order(self, order_str):
        self.order_display.setText(order_str)

    def update_item_status(self, item_id, delivered=False):
        lbl = getattr(self, "_item_{}".format(item_id), None)
        if lbl:
            lbl.setText(lbl.text()[:-1] + ("✓" if delivered else "✗"))

    def update_aruco(self, text):
        self.aruco_display.setText(text)
