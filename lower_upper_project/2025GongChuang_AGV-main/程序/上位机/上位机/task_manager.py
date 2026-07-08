#!/usr/bin/env python3
"""
任务调度模块 — AGV 搬运任务逻辑:
  1. 检测到物品 (YOLO) → 确认抓取
  2. 寻找对应区域 (ArUco) → 移动到目标区
  3. 放置物品 → 回到等待状态
"""
import threading
import time
import logging

logger = logging.getLogger("TaskManager")

# ── AGV 状态机 ────────────────────────────────────────────────
STATE_IDLE         = "空闲"           # 等待任务
STATE_DETECTING    = "检测中"         # 检测物品
STATE_CONFIRMED    = "已确认物品"     # 确认物品类别
STATE_SEEKING_ZONE = "寻找目标区"     # 寻找 ArUco 目标区
STATE_MOVING       = "前往目标区"     # 底盘移动中
STATE_PLACING      = "放置物品"       # 机械臂放置
STATE_DONE         = "完成"           # 完成一次搬运
STATE_ERROR        = "错误"           # 异常状态

# ── 导航点 (与 nano_agent.py 保持一致) ─────────────────────────
NAV_POINTS = {
    "P0_Start":   {"x": 500,  "y": 3800},
    "P1_Cross":   {"x": 1200, "y": 2200},
    "P2_E":       {"x": 2200, "y": 3300},
    "P3_D":       {"x": 3000, "y": 2200},
    "P4_A":       {"x": 3900, "y": 3400},
    "P5_B":       {"x": 3900, "y": 600},
    "P6_C":       {"x": 700,  "y": 600},
    "P_Wait":     {"x": 1200, "y": 1200},
}

ZONE_TO_POINT = {
    "A": "P4_A",
    "B": "P5_B",
    "C": "P6_C",
}

# ── 机械臂姿态 ────────────────────────────────────────────────
ARM_HOME      = (180, 180, 270, 210)
ARM_SEARCH    = (180, 150, 200, 210)
ARM_PICK      = (180, 130, 180, 180)
ARM_LIFT      = (180, 160, 240, 210)
ARM_PLACE     = (180, 140, 200, 200)
GRIPPER_OPEN  = 90
GRIPPER_CLOSE = 10


class TaskManager:
    """AGV 搬运任务管理器 (状态机)"""

    def __init__(self, vision, stm32):
        self.vision = vision
        self.stm32 = stm32

        self._lock = threading.Lock()
        self._state = STATE_IDLE
        self._current_item = None       # 当前检测到的物品信息
        self._target_zone = None        # 目标区域
        self._last_yolo = None          # 上一次有效的 YOLO 结果
        self._running = False
        self._thread = None
        self._manual_mode = False       # 手动模式 (仅显示, 不自动执行)

    # ── 属性 ───────────────────────────────────────────────────

    @property
    def state(self):
        with self._lock:
            return self._state

    @state.setter
    def state(self, value):
        with self._lock:
            self._state = value

    @property
    def current_item(self):
        with self._lock:
            return self._current_item

    @property
    def manual_mode(self):
        return self._manual_mode

    @manual_mode.setter
    def manual_mode(self, value):
        self._manual_mode = value

    # ── 生命周期 ───────────────────────────────────────────────

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._task_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)

    # ── 手动控制 ───────────────────────────────────────────────

    def manual_detect(self):
        """手动触发一次检测"""
        yolo = self.vision.yolo_result
        if yolo:
            self._last_yolo = yolo
            return yolo
        return None

    def manual_confirm(self):
        """手动确认物品并开始搬运"""
        if self._last_yolo:
            self._current_item = self._last_yolo
            self._target_zone = self._last_yolo["zone"]
            return True
        return False

    # ── 主任务循环 ─────────────────────────────────────────────

    def _task_loop(self):
        """状态机主循环"""
        while self._running:
            try:
                self._run_state_machine()
            except Exception as e:
                logger.error(f"任务异常: {e}")
                self.state = STATE_ERROR
            time.sleep(0.1)

    def _run_state_machine(self):
        """状态机调度"""
        state = self.state

        if state == STATE_IDLE:
            self._handle_idle()

        elif state == STATE_DETECTING:
            self._handle_detecting()

        elif state == STATE_CONFIRMED:
            self._handle_confirmed()

        elif state == STATE_SEEKING_ZONE:
            self._handle_seeking_zone()

        elif state == STATE_MOVING:
            self._handle_moving()

        elif state == STATE_PLACING:
            self._handle_placing()

        elif state == STATE_DONE:
            self._handle_done()

        elif state == STATE_ERROR:
            self._handle_error()

    # ── 各状态处理 ─────────────────────────────────────────────

    def _handle_idle(self):
        """空闲 — 持续检测物品"""
        if self._manual_mode:
            return

        yolo = self.vision.yolo_result
        if yolo and yolo["conf"] >= 0.5:
            self._last_yolo = yolo
            self.state = STATE_DETECTING

    def _handle_detecting(self):
        """检测中 — 确认物品稳定出现"""
        # 连续 3 次检测到同一物品才确认
        for _ in range(3):
            time.sleep(0.2)
            yolo = self.vision.yolo_result
            if not yolo or yolo.get("item_id") != self._last_yolo.get("item_id"):
                self.state = STATE_IDLE
                return

        self._current_item = self._last_yolo
        self._target_zone = self._last_yolo["zone"]
        self.state = STATE_CONFIRMED

    def _handle_confirmed(self):
        """已确认 — 记录物品信息, 开始寻找目标区"""
        item_name = self._current_item["item_name"]
        zone = self._target_zone

        if self.stm32.connected:
            # 通知下位机: 已检测到物品
            self.stm32.send("ITEM", self._current_item["item_id"], zone)

        self.state = STATE_SEEKING_ZONE

    def _handle_seeking_zone(self):
        """寻找目标区 — 等待 ArUco 识别到目标区域"""
        if self._manual_mode:
            self.state = STATE_MOVING
            return

        aruco = self.vision.aruco_result
        if aruco and aruco["zone"] == self._target_zone:
            self.state = STATE_MOVING

    def _handle_moving(self):
        """前往目标区 — 发送移动指令"""
        zone = self._target_zone
        point_key = ZONE_TO_POINT.get(zone, "P_Wait")
        point = NAV_POINTS.get(point_key, NAV_POINTS["P_Wait"])

        if self.stm32.connected:
            self.stm32.move_to(point["x"], point["y"])
            # 等待移动完成 (实际应通过串口反馈判断)
            time.sleep(1)

        self.state = STATE_PLACING

    def _handle_placing(self):
        """放置物品 — 控制机械臂放置"""
        if self.stm32.connected:
            # 1. 移动到抓取姿态
            self.stm32.set_arm(*ARM_PICK)
            time.sleep(0.5)
            # 2. 夹爪闭合/吸泵开启
            self.stm32.set_gripper(GRIPPER_CLOSE)
            time.sleep(0.3)
            # 3. 抬起
            self.stm32.set_arm(*ARM_LIFT)
            time.sleep(0.5)
            # 4. 移动到放置姿态
            self.stm32.set_arm(*ARM_PLACE)
            time.sleep(0.5)
            # 5. 夹爪松开/吸泵关闭
            self.stm32.set_gripper(GRIPPER_OPEN)
            time.sleep(0.3)
            # 6. 回到初始姿态
            self.stm32.set_arm(*ARM_HOME)
            time.sleep(0.5)

        self.state = STATE_DONE

    def _handle_done(self):
        """完成 — 短暂等待后回到空闲"""
        time.sleep(2)
        self._current_item = None
        self._target_zone = None
        self._last_yolo = None
        self.state = STATE_IDLE

    def _handle_error(self):
        """错误 — 急停并等待复位"""
        if self.stm32.connected:
            self.stm32.stop()
        time.sleep(1)
        self.state = STATE_IDLE
