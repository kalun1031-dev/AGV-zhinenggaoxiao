# -*- coding: utf-8 -*-
"""
比赛专用UI界面 — 实景搬运赛
鸟瞰地图 + 路线可视化 + 状态机 + 检测结果 + ArUco + 倒计时
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QPushButton, QLabel, QFrame, QTextEdit,
    QProgressBar
)
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Signal
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPolygonF
)


# ===== 场地 & 路线数据 =====
FIELD_W, FIELD_H = 4500, 4300

POINTS = {
    "P0_Start": (500, 3800),       # F区
    "P1_Cross": (1200, 2200),      # 交叉口
    "P2_E": (2200, 3300),          # 货物区
    "P3_D": (3000, 2200),          # 二维码区
    "P4_A": (3900, 3400),          # 投放A
    "P5_B": (3900, 600),           # 投放B
    "P6_C": (700, 600),            # 投放C
}

ZONES = {
    "F": (50, 3200, 350, 4300, "起始区"),
    "E": (1600, 2700, 2800, 3700, "货物区"),
    "D": (2400, 1600, 3600, 2800, "二维码识别区"),
    "A": (3200, 2800, 4400, 4200, "投放区A"),
    "B": (3200, 100, 4400, 1300, "投放区B"),
    "C": (100, 100, 1500, 1300, "投放区C"),
}

ROUTES_COORDS = [
    ("F→E", [(500, 3800), (1200, 2200), (2200, 3300)], QColor(255, 200, 0)),
    ("E→D", [(2200, 3300), (3000, 2200)], QColor(0, 200, 255)),
    ("D→A", [(3000, 2200), (3900, 3400)], QColor(255, 80, 80)),
    ("D→B", [(3000, 2200), (3900, 600)], QColor(80, 200, 255)),
    ("D→C", [(3000, 2200), (1200, 2200), (700, 600)], QColor(80, 255, 80)),
]


class MapCanvas(QWidget):
    """场地鸟瞰图 Canvas"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 380)
        self._car_pos = QPointF(500, 3800)  # 小车位置
        self._current_route = []
        self._visited_waypoints = set()

    def set_car_pos(self, x, y):
        self._car_pos = QPointF(x, y)
        self.update()

    def set_current_route(self, route_pts):
        self._current_route = route_pts
        self.update()

    def add_visited(self, name):
        self._visited_waypoints.add(name)
        self.update()

    def clear_progress(self):
        self._visited_waypoints.clear()
        self._current_route = []
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        margin = 30
        sx = (w - 2 * margin) / FIELD_W
        sy = (h - 2 * margin) / FIELD_H
        scale = min(sx, sy)
        ox = margin + (w - 2 * margin - FIELD_W * scale) / 2
        oy = h - margin - FIELD_H * scale

        def tx(x):
            return ox + x * scale

        def ty(y):
            return oy + (FIELD_H - y) * scale

        # 底色
        painter.fillRect(self.rect(), QColor(18, 18, 36))

        # 功能区
        zone_colors = {"F": (0, 200, 0, 40), "E": (255, 180, 0, 40),
                       "D": (0, 160, 255, 40),
                       "A": (255, 60, 60, 40), "B": (60, 180, 255, 40),
                       "C": (60, 255, 60, 40)}
        for name, (x1, y1, x2, y2, label) in ZONES.items():
            r, g, b, a = zone_colors.get(name, (100, 100, 100, 40))
            painter.setBrush(QColor(r, g, b, a))
            painter.setPen(QPen(QColor(r, g, b, 120), 1))
            painter.drawRect(QRectF(tx(x1), ty(y2), (x2 - x1) * scale, (y2 - y1) * scale))
            # 标签
            cx = tx((x1 + x2) / 2)
            cy = ty((y1 + y2) / 2)
            painter.setPen(QColor(r, g, b, 200))
            painter.setFont(QFont("sans-serif", max(9, int(scale / 45))))
            painter.drawText(QRectF(cx - 50, cy - 10, 100, 20), Qt.AlignCenter,
                             "{} {}".format(name, label))

        # 所有路线 (灰色虚线)
        pen = QPen(QColor(255, 255, 255, 30), 1, Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        for _, pts, _ in ROUTES_COORDS:
            path = QPainterPath()
            path.moveTo(tx(pts[0][0]), ty(pts[0][1]))
            for px, py in pts[1:]:
                path.lineTo(tx(px), ty(py))
            painter.drawPath(path)

        # 当前路线 (高亮)
        if self._current_route:
            pen = QPen(QColor(0, 255, 200), 3, Qt.SolidLine)
            painter.setPen(pen)
            path = QPainterPath()
            path.moveTo(tx(self._current_route[0][0]), ty(self._current_route[0][1]))
            for px, py in self._current_route[1:]:
                path.lineTo(tx(px), ty(py))
            painter.drawPath(path)

        # 导航点
        font = QFont("sans-serif", max(8, int(scale / 55)))
        for name, (px, py) in POINTS.items():
            visited = name in self._visited_waypoints
            r = 6 if visited else 4
            color = QColor(0, 255, 150) if visited else QColor(255, 255, 255, 150)
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(tx(px), ty(py)), r, r)
            # 标签
            painter.setPen(QColor(255, 255, 255, 200))
            painter.setFont(font)
            short = name.replace("_", " ").replace("P0", "P0").replace("P6", "P6")
            painter.drawText(QRectF(tx(px) - 20, ty(py) - 22, 40, 16),
                             Qt.AlignCenter, short[:8])

        # 小车位置
        cx, cy = tx(self._car_pos.x()), ty(self._car_pos.y())
        painter.setBrush(QColor(255, 50, 50))
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        painter.drawEllipse(QPointF(cx, cy), 8, 8)
        # 方向指示
        painter.setPen(QPen(QColor(255, 255, 255), 3))
        painter.drawLine(QPointF(cx, cy), QPointF(cx - 5, cy - 10))

        painter.end()


class CompetitionPage(QWidget):
    """比赛专用操控页面"""

    log_signal = Signal(str)
    signal_go = Signal()
    signal_stop = Signal()
    signal_return_f = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer_val = 20 * 60  # 20分钟倒计时
        self._timer_active = False
        self._countdown_timer = QTimer()
        self._countdown_timer.timeout.connect(self._tick)
        self._countdown_timer.setInterval(1000)

        self._setup_ui()
        self._apply_style()

    # ==================== UI 布局 ====================
    def _setup_ui(self):
        main = QHBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(8)

        # ===== 左: 地图 =====
        left = QVBoxLayout()
        left.setSpacing(6)

        # 标题 + 倒计时
        header = QHBoxLayout()
        self.title_label = QLabel("比赛控制台")
        self.title_label.setStyleSheet("font-size:18px;font-weight:bold;color:#fff;")
        header.addWidget(self.title_label)
        header.addStretch()
        self.timer_label = QLabel("20:00")
        self.timer_label.setStyleSheet(
            "font-size:22px;font-weight:bold;color:#0f0;"
            "background:#111;padding:4px 14px;border-radius:6px;border:2px solid #0f0;")
        header.addWidget(self.timer_label)
        left.addLayout(header)

        # 地图
        map_group = QGroupBox("场地鸟瞰 (4500×4300mm)")
        map_group.setStyleSheet("QGroupBox{color:#aaa;font-size:11px;}")
        ml = QVBoxLayout(map_group)
        self.map_canvas = MapCanvas()
        ml.addWidget(self.map_canvas)
        left.addWidget(map_group, 1)

        main.addLayout(left, 3)

        # ===== 右: 控制面板 =====
        right = QVBoxLayout()
        right.setSpacing(6)

        # --- 比赛控制 ---
        ctrl = QGroupBox("比赛控制")
        cl = QVBoxLayout(ctrl)
        cl.setSpacing(6)

        btn_row = QHBoxLayout()
        self.btn_go = QPushButton("▶ GO!")
        self.btn_go.setStyleSheet(
            "QPushButton{background:#2e8b57;color:#fff;font-size:16px;font-weight:bold;"
            "min-height:38px;border-radius:6px;}"
            "QPushButton:hover{background:#3e9b67}"
            "QPushButton:pressed{background:#1e7b47}")
        self.btn_go.clicked.connect(lambda: self.signal_go.emit())
        btn_row.addWidget(self.btn_go)

        self.btn_stop = QPushButton("■ STOP")
        self.btn_stop.setStyleSheet(
            "QPushButton{background:#8b0000;color:#fff;font-size:16px;font-weight:bold;"
            "min-height:38px;border-radius:6px;}"
            "QPushButton:hover{background:#ab0000}")
        self.btn_stop.clicked.connect(lambda: self.signal_stop.emit())
        btn_row.addWidget(self.btn_stop)
        cl.addLayout(btn_row)

        self.btn_return = QPushButton("返回 F 区")
        self.btn_return.setStyleSheet(
            "QPushButton{background:#3a5a8c;color:#fff;min-height:30px;border-radius:4px;}"
            "QPushButton:hover{background:#4a6a9c}")
        self.btn_return.clicked.connect(lambda: self.signal_return_f.emit())
        cl.addWidget(self.btn_return)
        right.addWidget(ctrl)

        # --- 状态机 ---
        state = QGroupBox("任务状态")
        sl = QVBoxLayout(state)

        self.step_labels = {}
        steps = [
            ("S1", "① 出发/初始化"),
            ("S2", "② 前往 E 区"),
            ("S3", "③ 搜索物品"),
            ("S4", "④ 靠近+抓取"),
            ("S5", "⑤ 前往 D 区"),
            ("S6", "⑥ 识别 ArUco"),
            ("S7", "⑦ 前往目标区"),
            ("S8", "⑧ 放置物品"),
            ("S9", "⑨ 返回 E 区"),
            ("S10", "⑩ 返回 F 区"),
        ]
        grid = QGridLayout()
        grid.setSpacing(3)
        for i, (key, text) in enumerate(steps):
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "background:#222;color:#555;padding:3px 5px;border-radius:3px;font-size:11px;")
            grid.addWidget(lbl, i // 2, i % 2)
            self.step_labels[key] = lbl
        sl.addLayout(grid)
        right.addWidget(state)

        # --- 检测结果 ---
        detect = QGroupBox("YOLO 检测")
        dl = QGridLayout(detect)
        dl.setSpacing(4)
        dl.addWidget(QLabel("物品:"), 0, 0)
        self.item_label = QLabel("---")
        self.item_label.setStyleSheet("color:#ff0;font-weight:bold;font-size:14px;")
        dl.addWidget(self.item_label, 0, 1)
        dl.addWidget(QLabel("置信度:"), 0, 2)
        self.conf_label = QLabel("---")
        self.conf_label.setStyleSheet("color:#0f0;font-weight:bold;font-size:14px;")
        dl.addWidget(self.conf_label, 0, 3)
        right.addWidget(detect)

        # --- ArUco ---
        aruco = QGroupBox("ArUco 识别")
        al = QGridLayout(aruco)
        al.setSpacing(4)
        al.addWidget(QLabel("码ID:"), 0, 0)
        self.aruco_id_label = QLabel("---")
        self.aruco_id_label.setStyleSheet("color:#0ff;font-weight:bold;font-size:14px;")
        al.addWidget(self.aruco_id_label, 0, 1)
        al.addWidget(QLabel("目标区:"), 0, 2)
        self.aruco_zone_label = QLabel("---")
        self.aruco_zone_label.setStyleSheet("color:#f0f;font-weight:bold;font-size:16px;")
        al.addWidget(self.aruco_zone_label, 0, 3)
        right.addWidget(aruco)

        # --- 完成情况 ---
        done = QGroupBox("搬运进度")
        dl2 = QHBoxLayout(done)
        dl2.setSpacing(12)
        for i, name in {1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}.items():
            lbl = QLabel("● {}".format(name))
            lbl.setStyleSheet("color:#555;font-size:12px;")
            dl2.addWidget(lbl)
            setattr(self, "done_{}".format(i), lbl)
        self.done_progress = QProgressBar()
        self.done_progress.setRange(0, 4)
        self.done_progress.setValue(0)
        self.done_progress.setTextVisible(True)
        self.done_progress.setMaximumHeight(14)
        self.done_progress.setStyleSheet(
            "QProgressBar{background:#222;border:1px solid #444;border-radius:3px;text-align:center;}"
            "QProgressBar::chunk{background:#4a8c3f;border-radius:2px;}")
        dl2.addWidget(self.done_progress)
        right.addWidget(done)

        # --- 当前状态 ---
        self.status_label = QLabel("● IDLE — 等待比赛开始")
        self.status_label.setStyleSheet(
            "color:#aaa;font-weight:bold;font-size:12px;padding:4px;"
            "background:#111;border-radius:4px;")
        right.addWidget(self.status_label)

        # --- 日志 ---
        log_group = QGroupBox("日志")
        ll = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(60)
        self.log_text.setStyleSheet("background:#0a0a1a;color:#0f0;font:monospace 10px;")
        ll.addWidget(self.log_text)
        right.addWidget(log_group)

        main.addLayout(right, 2)
        self.log_signal.connect(self._log)

    # ==================== 公共方法 ====================

    def update_competition_state(self, state):
        """更新状态机高亮"""
        mapping = {
            "IDLE": ("S1", "● IDLE"),
            "SEARCH": ("S3", "● 搜索中"),
            "APPROACH": ("S4", "● 靠近目标"),
            "GRAB": ("S4", "● 抓取中"),
            "READ_ARUCO": ("S6", "● 读码中"),
            "NAVIGATE": ("S7", "● 导航中"),
            "PLACE": ("S8", "● 放置中"),
            "RETURN_TO_E": ("S9", "● 返回E区"),
            "RETURN": ("S10", "● 返回F区"),
            "DONE": ("S10", "● 完成!"),
        }
        active_key, status_text = mapping.get(state, ("S1", "● RUNNING"))
        self.status_label.setText(status_text)
        self.status_label.setStyleSheet(
            "color:#ff0;font-weight:bold;font-size:12px;padding:4px;background:#111;border-radius:4px;")
        for key, lbl in self.step_labels.items():
            if key == active_key:
                lbl.setStyleSheet("background:#4a8c3f;color:#fff;font-weight:bold;"
                                  "padding:3px 5px;border-radius:3px;font-size:11px;")
            elif self._step_before(key, active_key):
                lbl.setStyleSheet("background:#2a5a2f;color:#afa;"
                                  "padding:3px 5px;border-radius:3px;font-size:11px;")
            else:
                lbl.setStyleSheet("background:#222;color:#555;padding:3px 5px;"
                                  "border-radius:3px;font-size:11px;")

    def _step_before(self, key, current):
        order = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10"]
        return order.index(key) < order.index(current)

    def update_detection(self, item_id, confidence):
        names = {1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}
        self.item_label.setText(names.get(item_id, "---"))
        self.conf_label.setText("{:.0%}".format(confidence) if confidence > 0 else "---")

    def update_aruco(self, aruco_id, zone):
        zones = {1: "A", 2: "B", 3: "C"}
        self.aruco_id_label.setText(str(aruco_id) if aruco_id else "---")
        self.aruco_zone_label.setText(zone if zone else "---")
        if zone:
            self.aruco_zone_label.setStyleSheet("color:#f0f;font-weight:bold;font-size:18px;")

    def mark_item_done(self, item_id):
        lbl = getattr(self, "done_{}".format(item_id), None)
        if lbl:
            lbl.setText("✔ {}".format({1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}.get(item_id, "?")))
            lbl.setStyleSheet("color:#0f0;font-size:12px;font-weight:bold;")
        self.done_progress.setValue(self.done_progress.value() + 1)

    def update_car_pos(self, x, y):
        self.map_canvas.set_car_pos(x, y)

    def highlight_route(self, pts):
        self.map_canvas.set_current_route(pts)

    def clear_map(self):
        self.map_canvas.clear_progress()

    def reset_ui(self):
        """重置所有 UI 状态"""
        self._timer_val = 20 * 60
        self._timer_active = False
        self.timer_label.setText("20:00")
        self.timer_label.setStyleSheet(
            "font-size:22px;font-weight:bold;color:#0f0;"
            "background:#111;padding:4px 14px;border-radius:6px;border:2px solid #0f0;")
        self.clear_map()
        self.done_progress.setValue(0)
        for i in range(1, 5):
            lbl = getattr(self, "done_{}".format(i), None)
            if lbl:
                lbl.setText("● {}".format({1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}.get(i, "?")))
                lbl.setStyleSheet("color:#555;font-size:12px;")
        self.update_detection(0, 0)
        self.update_aruco(0, "")
        self.update_competition_state("IDLE")
        self.status_label.setText("● IDLE — 等待比赛开始")
        self.status_label.setStyleSheet("color:#aaa;font-weight:bold;font-size:12px;"
                                        "padding:4px;background:#111;border-radius:4px;")
        self.map_canvas.set_car_pos(*POINTS["P0_Start"])

    def start_timer(self):
        self._timer_val = 20 * 60
        self._timer_active = True
        self._countdown_timer.start()

    def stop_timer(self):
        self._timer_active = False
        self._countdown_timer.stop()

    def _tick(self):
        if self._timer_val > 0:
            self._timer_val -= 1
        m, s = divmod(self._timer_val, 60)
        self.timer_label.setText("{:02d}:{:02d}".format(m, s))
        if self._timer_val < 120:
            self.timer_label.setStyleSheet(
                "font-size:22px;font-weight:bold;color:#f00;"
                "background:#200;padding:4px 14px;border-radius:6px;border:2px solid #f00;")

    def _log(self, msg):
        import datetime
        self.log_text.append("[{}] {}".format(
            datetime.datetime.now().strftime("%H:%M:%S"), msg))

    def _apply_style(self):
        self.setStyleSheet("""
            QGroupBox {
                font-size: 12px; font-weight: bold; color: #ccc;
                background: #1a1a2e; border: 1px solid #333;
                border-radius: 5px; margin-top: 6px; padding-top: 14px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 8px; padding: 0 4px;
            }
            QLabel { color: #bbb; }
        """)
