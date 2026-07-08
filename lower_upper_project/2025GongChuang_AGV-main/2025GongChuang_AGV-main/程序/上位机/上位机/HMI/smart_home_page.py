# -*- coding: utf-8 -*-
"""
智能家居操控页面 — Smart Home Control Page
包含4个功能模块：小件搬运、地面杂物、环境检测、快递取件
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QPushButton, QLabel, QSlider, QProgressBar,
    QTextEdit, QComboBox, QSpinBox, QFrame, QSizePolicy,
    QScrollArea, QCheckBox
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QColor, QPalette


class SmartHomePage(QWidget):
    """智能家居操控页面"""

    # 信号
    log_signal = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._setup_demo_timer()
        self._apply_style()

    # ==================== UI 布局 ====================

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 标题
        title = QLabel("🏠 智能家居操控平台")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: bold; padding: 6px;")
        main_layout.addWidget(title)

        # 上半部分：2x2 功能模块网格
        grid = QGridLayout()
        grid.setSpacing(10)

        grid.addWidget(self._create_transport_module(), 0, 0)
        grid.addWidget(self._create_cleaning_module(), 0, 1)
        grid.addWidget(self._create_environment_module(), 1, 0)
        grid.addWidget(self._create_package_module(), 1, 1)

        main_layout.addLayout(grid, 1)

        # 底部日志
        log_group = QGroupBox("📋 操作日志")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(80)
        self.log_text.setStyleSheet("background: #1a1a2e; color: #0f0; font-family: monospace;")
        log_layout.addWidget(self.log_text)
        main_layout.addWidget(log_group)

        self.log_signal.connect(self._append_log)

    # ==================== 模块1：小件物品搬运 ====================

    def _create_transport_module(self):
        group = self._create_group("📦 小件物品搬运控制")

        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        # 状态
        self.transport_status = QLabel("● 就绪")
        self.transport_status.setStyleSheet("color: #0f0; font-weight: bold; font-size: 13px;")
        layout.addWidget(self.transport_status)

        # 方向控制
        dir_group = QGroupBox("方向控制")
        dir_grid = QGridLayout(dir_group)
        dir_grid.setSpacing(4)

        btn_style = ("QPushButton{font-size:16px;min-width:50px;min-height:40px;"
                     "background:#3a3a5c;color:white;border:1px solid #555;border-radius:4px}"
                     "QPushButton:hover{background:#4a4a7c}"
                     "QPushButton:pressed{background:#2a2a4c}")

        self.btn_up = QPushButton("▲ 前")
        self.btn_up.setStyleSheet(btn_style)
        self.btn_up.clicked.connect(lambda: self._demo_action("小件搬运：向前移动"))

        self.btn_down = QPushButton("▼ 后")
        self.btn_down.setStyleSheet(btn_style)
        self.btn_down.clicked.connect(lambda: self._demo_action("小件搬运：向后移动"))

        self.btn_left = QPushButton("◄ 左")
        self.btn_left.setStyleSheet(btn_style)
        self.btn_left.clicked.connect(lambda: self._demo_action("小件搬运：向左移动"))

        self.btn_right = QPushButton("► 右")
        self.btn_right.setStyleSheet(btn_style)
        self.btn_right.clicked.connect(lambda: self._demo_action("小件搬运：向右移动"))

        dir_grid.addWidget(self.btn_up, 0, 1)
        dir_grid.addWidget(self.btn_left, 1, 0)
        dir_grid.addWidget(QWidget(), 1, 1)  # 空
        dir_grid.addWidget(self.btn_right, 1, 2)
        dir_grid.addWidget(self.btn_down, 2, 1)

        layout.addWidget(dir_group)

        # 速度 + 急停
        row = QHBoxLayout()
        row.addWidget(QLabel("速度:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(5)
        self.speed_slider.valueChanged.connect(
            lambda v: self._demo_action("小件搬运：速度设为 {}".format(v)))
        row.addWidget(self.speed_slider)
        self.speed_label = QLabel("5")
        self.speed_label.setMinimumWidth(20)
        self.speed_slider.valueChanged.connect(
            lambda v: self.speed_label.setText(str(v)))
        row.addWidget(self.speed_label)

        self.btn_stop = QPushButton("⏹ 急停")
        self.btn_stop.setStyleSheet(
            "QPushButton{background:#cc3333;color:white;font-weight:bold;min-height:35px;border-radius:4px}"
            "QPushButton:hover{background:#ee4444}")
        self.btn_stop.clicked.connect(lambda: self._demo_action("小件搬运：紧急停止！"))
        row.addWidget(self.btn_stop)
        layout.addLayout(row)

        return group

    # ==================== 模块2：地面杂物搬运 ====================

    def _create_cleaning_module(self):
        group = self._create_group("🧹 地面杂物搬运操作")

        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        # 模式选择
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("清洁模式:"))
        self.clean_mode = QComboBox()
        self.clean_mode.addItems(["自动巡航", "定点清扫", "沿边清扫", "强力模式"])
        self.clean_mode.currentTextChanged.connect(
            lambda t: self._demo_action("地面清洁：切换到 {}".format(t)))
        mode_row.addWidget(self.clean_mode)
        layout.addLayout(mode_row)

        # 区域选择
        area_row = QHBoxLayout()
        area_row.addWidget(QLabel("目标区域:"))
        self.area_combo = QComboBox()
        self.area_combo.addItems(["客厅", "卧室", "厨房", "走廊", "全屋"])
        area_row.addWidget(self.area_combo)
        self.btn_start_clean = QPushButton("▶ 开始")
        self.btn_start_clean.setStyleSheet(
            "QPushButton{background:#2e8b57;color:white;font-weight:bold;min-height:28px;border-radius:3px}"
            "QPushButton:hover{background:#3e9b67}")
        self.btn_start_clean.clicked.connect(
            lambda: self._demo_cleaning_start())
        area_row.addWidget(self.btn_start_clean)
        layout.addLayout(area_row)

        # 进度
        layout.addWidget(QLabel("清洁进度:"))
        self.clean_progress = QProgressBar()
        self.clean_progress.setRange(0, 100)
        self.clean_progress.setValue(0)
        self.clean_progress.setTextVisible(True)
        layout.addWidget(self.clean_progress)

        # 集尘袋
        dust_row = QHBoxLayout()
        dust_row.addWidget(QLabel("集尘袋:"))
        self.dust_status = QLabel("● 正常 (78%)")
        self.dust_status.setStyleSheet("color: #0f0; font-weight: bold;")
        dust_row.addWidget(self.dust_status)
        dust_row.addStretch()
        layout.addLayout(dust_row)

        self.clean_status = QLabel("● 待机中")
        self.clean_status.setStyleSheet("color: #aaa;")
        layout.addWidget(self.clean_status)

        return group

    # ==================== 模块3：环境检测与提醒 ====================

    def _create_environment_module(self):
        group = self._create_group("🌡 环境检测与提醒")

        layout = QGridLayout(group)
        layout.setSpacing(6)

        # 传感器读数
        sensors = [
            ("温度", "25.6°C", "正常", "#0f0"),
            ("湿度", "48% RH", "正常", "#0f0"),
            ("PM2.5", "12 μg/m³", "优", "#0f0"),
            ("CO₂", "450 ppm", "正常", "#0f0"),
            ("燃气", "0 ppm", "安全", "#0f0"),
            ("烟雾", "无", "安全", "#0f0"),
        ]

        self.env_labels = {}
        for i, (name, value, status, color) in enumerate(sensors):
            row = i // 3
            col = i % 3
            frame = QFrame()
            frame.setFrameStyle(QFrame.Box)
            frame.setStyleSheet(
                "QFrame{{background:#2a2a3e; border:1px solid #444; border-radius:4px; padding:4px}}")
            fl = QVBoxLayout(frame)
            fl.setSpacing(2)
            name_lbl = QLabel(name)
            name_lbl.setStyleSheet("font-size:11px; color:#aaa;")
            name_lbl.setAlignment(Qt.AlignCenter)
            value_lbl = QLabel(value)
            value_lbl.setStyleSheet(
                "font-size:15px; font-weight:bold; color:{};".format(color))
            value_lbl.setAlignment(Qt.AlignCenter)
            fl.addWidget(name_lbl)
            fl.addWidget(value_lbl)
            self.env_labels[name] = value_lbl
            layout.addWidget(frame, row, col)

        # 提醒按钮
        self.btn_env_check = QPushButton("🔍 全面检测")
        self.btn_env_check.setStyleSheet(
            "QPushButton{background:#3a5a8c;color:white;min-height:30px;border-radius:4px}"
            "QPushButton:hover{background:#4a6a9c}")
        self.btn_env_check.clicked.connect(self._demo_env_check)
        layout.addWidget(self.btn_env_check, 2, 0, 1, 3)

        return group

    # ==================== 模块4：快递拿取及拆袋 ====================

    def _create_package_module(self):
        group = self._create_group("📬 快递拿取及拆袋")

        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        # 快递状态流程
        steps = [
            ("step1", "① 扫码识别"),
            ("step2", "② 夹爪抓取"),
            ("step3", "③ 搬运移动"),
            ("step4", "④ 拆袋开封"),
            ("step5", "⑤ 物品取出"),
        ]

        self.pkg_steps = {}
        step_layout = QHBoxLayout()
        for key, text in steps:
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "background:#333;color:#777;padding:4px 6px;border-radius:3px;font-size:11px;")
            step_layout.addWidget(lbl)
            self.pkg_steps[key] = lbl
        layout.addLayout(step_layout)

        # 扫码区
        scan_row = QHBoxLayout()
        self.btn_scan = QPushButton("📷 扫描快递单")
        self.btn_scan.setStyleSheet(
            "QPushButton{background:#5a4a8c;color:white;min-height:32px;border-radius:4px}"
            "QPushButton:hover{background:#6a5a9c}")
        self.btn_scan.clicked.connect(self._demo_package_flow)
        scan_row.addWidget(self.btn_scan)
        self.pkg_code_label = QLabel("未识别")
        self.pkg_code_label.setStyleSheet("color:#aaa;font-family:monospace;")
        scan_row.addWidget(self.pkg_code_label)
        layout.addLayout(scan_row)

        # 夹爪控制
        grip_row = QHBoxLayout()
        grip_row.addWidget(QLabel("夹爪力度:"))
        self.grip_slider = QSlider(Qt.Horizontal)
        self.grip_slider.setRange(1, 10)
        self.grip_slider.setValue(6)
        grip_row.addWidget(self.grip_slider)
        self.grip_val = QLabel("6")
        self.grip_slider.valueChanged.connect(lambda v: self.grip_val.setText(str(v)))
        grip_row.addWidget(self.grip_val)
        layout.addLayout(grip_row)

        # 演示按钮
        demo_row = QHBoxLayout()
        self.btn_demo_open = QPushButton("🎬 演示拆袋流程")
        self.btn_demo_open.setStyleSheet(
            "QPushButton{background:#c07830;color:white;font-weight:bold;min-height:35px;border-radius:4px}"
            "QPushButton:hover{background:#d08840}")
        self.btn_demo_open.clicked.connect(self._demo_package_flow)
        demo_row.addWidget(self.btn_demo_open)

        self.pkg_status = QLabel("● 等待指令")
        self.pkg_status.setStyleSheet("color:#aaa;font-weight:bold;")
        demo_row.addWidget(self.pkg_status)
        layout.addLayout(demo_row)

        return group

    # ==================== Demo 逻辑 ====================

    def _setup_demo_timer(self):
        self._demo_timer = QTimer()
        self._demo_timer.timeout.connect(self._demo_tick)
        self._demo_timer.setInterval(800)
        self._demo_step = 0
        self._demo_total = 0

    def _demo_action(self, msg):
        """通用 Demo 动作"""
        self.log_signal.emit("[Demo] " + msg)

    def _demo_cleaning_start(self):
        """地面清洁 Demo"""
        area = self.area_combo.currentText()
        self._demo_action("地面清洁：{} 开始清扫".format(area))
        self.clean_status.setText("● 清扫中...")
        self.clean_status.setStyleSheet("color: #ff0;")
        self._demo_step = 0
        self._demo_total = 20
        self._demo_timer.start()

    def _demo_tick(self):
        """Demo 定时器回调"""
        self._demo_step += 1
        pct = min(int(self._demo_step * 100 / self._demo_total), 100)
        self.clean_progress.setValue(pct)
        if self._demo_step >= self._demo_total:
            self._demo_timer.stop()
            self.clean_progress.setValue(100)
            self.clean_status.setText("● 清扫完成 ✓")
            self.clean_status.setStyleSheet("color: #0f0;")
            self._demo_action("地面清洁：完成！")

    def _demo_env_check(self):
        """环境检测 Demo"""
        import random
        updates = {
            "温度": "{}°C".format(round(random.uniform(18, 32), 1)),
            "湿度": "{}% RH".format(random.randint(35, 65)),
            "PM2.5": "{} μg/m³".format(random.randint(5, 80)),
            "CO₂": "{} ppm".format(random.randint(350, 800)),
        }
        for name, lbl in self.env_labels.items():
            if name in updates:
                new_val = updates[name]
                lbl.setText(new_val)
                if "PM2.5" in name and int(updates[name].split()[0]) > 35:
                    lbl.setStyleSheet("font-size:15px; font-weight:bold; color: #ff6600;")
                elif "CO₂" in name and int(updates[name].split()[0]) > 600:
                    lbl.setStyleSheet("font-size:15px; font-weight:bold; color: #ff6600;")
                else:
                    lbl.setStyleSheet("font-size:15px; font-weight:bold; color: #0f0;")
        self._demo_action("环境检测：数据已刷新")

    def _demo_package_flow(self):
        """快递流程 Demo (5步动画)"""
        self._pkg_flow_step = 0
        self._pkg_timer = QTimer()
        self._pkg_timer.timeout.connect(self._pkg_flow_tick)
        self._pkg_timer.setInterval(1200)

        for lbl in self.pkg_steps.values():
            lbl.setStyleSheet("background:#333;color:#777;padding:4px 6px;border-radius:3px;font-size:11px;")

        self._pkg_timer.start()
        self._pkg_flow_tick()

    def _pkg_flow_tick(self):
        steps = ["step1", "step2", "step3", "step4", "step5"]
        actions = [
            "扫码：运单号 SF1234567890",
            "夹爪抓取：快递箱已夹稳",
            "搬运：快递箱移动至操作台",
            "拆袋：封装已开启",
            "物品取出：完成 ✓",
        ]
        step_styles = {
            "step1": "扫码识别",
            "step2": "夹爪抓取",
            "step3": "搬运移动",
            "step4": "拆袋开封",
            "step5": "物品取出",
        }

        if self._pkg_flow_step < 5:
            key = steps[self._pkg_flow_step]
            self.pkg_steps[key].setStyleSheet(
                "background:#4a8c3f;color:white;font-weight:bold;padding:4px 6px;border-radius:3px;font-size:11px;")
            self._demo_action("快递流程：[{}] {}".format(step_styles[key], actions[self._pkg_flow_step]))
            self.pkg_status.setText("● " + step_styles[key] + "...")
            self.pkg_status.setStyleSheet("color:#ff0;font-weight:bold;")
            self._pkg_flow_step += 1
        else:
            self._pkg_timer.stop()
            self.pkg_status.setText("● 取件完成 ✓")
            self.pkg_status.setStyleSheet("color:#0f0;font-weight:bold;")
            self.pkg_code_label.setText("SF1234567890 ✓")
            self.pkg_code_label.setStyleSheet("color:#0f0;font-family:monospace;")

    # ==================== 辅助方法 ====================

    def _create_group(self, title):
        """创建统一样式的分组框"""
        group = QGroupBox(title)
        group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #e0e0e0;
                background: #222236;
                border: 1px solid #444;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        return group

    def _append_log(self, msg):
        """追加日志"""
        import datetime
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_text.append("[{}] {}".format(ts, msg))

    def _apply_style(self):
        """全局样式"""
        self.setStyleSheet("""
            SmartHomePage {
                background: #1a1a2e;
                color: #e0e0e0;
            }
            QLabel {
                color: #ccc;
            }
            QPushButton {
                color: white;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 4px 10px;
            }
            QComboBox, QSpinBox {
                background: #2a2a3e;
                color: white;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 3px;
            }
            QSlider::groove:horizontal {
                background: #333;
                height: 6px;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #5a8acc;
                width: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
            QProgressBar {
                background: #2a2a3e;
                border: 1px solid #555;
                border-radius: 4px;
                text-align: center;
                color: white;
                height: 18px;
            }
            QProgressBar::chunk {
                background: #4a8c3f;
                border-radius: 3px;
            }
        """)
