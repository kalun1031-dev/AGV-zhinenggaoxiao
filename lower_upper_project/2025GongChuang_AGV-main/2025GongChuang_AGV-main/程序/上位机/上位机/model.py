import time
import threading
import sys
import os
from PySide6.QtCore import QObject, Signal, Slot

# ========== 比赛规则常量 (实景搬运赛 V2) ==========
# 场地尺寸 (mm)
FIELD_WIDTH = 4500
FIELD_HEIGHT = 4300

# 物品类型 (YOLO 标签名必须匹配)
ITEM_TYPES = {1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}
ITEM_LABELS_EN = {1: "meat", 2: "vegetable", 3: "fruit", 4: "drink"}

# YOLO 模型配置
YOLO_CLASSES = ["meat", "vegetable", "fruit", "drink"]
YOLO_CLS_TO_ITEM = {0: 1, 1: 2, 2: 3, 3: 4}

# ArUco Marker → 目标区域 + 物品名称 (比赛官方 DICT_5X5_250)
# ID=1:肉类→A  ID=2:蔬菜→B  ID=3:水果→C  ID=4:饮料→指定
ARUCO_ZONE_MAP  = {1: "A", 2: "B", 3: "C", 4: "C"}
ARUCO_ITEM_MAP  = {1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}
ARUCO_DICT      = "DICT_5X5_250"  # 比赛确认字典类型

# 功能区 (左下角为原点 0,0)
ZONE_DESC = {
    "F": "起始区(充电区)",
    "E": "货物区",
    "D": "二维码识别区",
    "A": "投放区A",
    "B": "投放区B",
    "C": "投放区C",
}

# 导航点坐标 (mm, 左下角原点)
NAV_POINTS = {
    "P0_Start": (500, 3800),   # F区 出发
    "P1_Cross": (1200, 2200),  # 主通道交叉口
    "P2_E":     (2200, 3300),  # E区 货物搜索
    "P3_D":     (3000, 2200),  # D区 二维码识别
    "P4_A":     (3900, 3400),  # A区 投放
    "P5_B":     (3900, 600),   # B区 投放
    "P6_C":     (700, 600),    # C区 投放
}

# 路线规划 (按 zone 返回导航点序列)
ROUTES = {
    # F → E: P0 → P1 → P2
    "F_to_E": ["P0_Start", "P1_Cross", "P2_E"],
    # E → D: P2 → P3
    "E_to_D": ["P2_E", "P3_D"],
    # D → A: P3 → P4 (上坡)
    "D_to_A": ["P3_D", "P4_A"],
    # D → B: P3 → P5 (下坡)
    "D_to_B": ["P3_D", "P5_B"],
    # D → C: P3 → P1 → P6
    "D_to_C": ["P3_D", "P1_Cross", "P6_C"],
    # A → E: P4 → P2
    "A_to_E": ["P4_A", "P2_E"],
    # B → E: P5 → P2
    "B_to_E": ["P5_B", "P2_E"],
    # C → E: P6 → P1 → P2
    "C_to_E": ["P6_C", "P1_Cross", "P2_E"],
    # E → F: P2 → P1 → P0
    "E_to_F": ["P2_E", "P1_Cross", "P0_Start"],
}

# 比赛时间限制 (秒)
MATCH_TIME_LIMIT = 20 * 60

# ========== 机械臂固定姿态库 ==========
# (Tx, Ty, Tz) 全局坐标 → 关节脉冲由 robocal.pos_cal_global() 自动转换
ARM_POSES = {
    "HOME": {
        "desc": "运输姿态, 机械臂收起",
        "tx": 0, "ty": 175, "tz": 199,
    },
    "SEARCH": {
        "desc": "搜索姿态, 摄像头朝前观察",
        "tx": 0, "ty": 298, "tz": 155,
    },
    "PICK_READY": {
        "desc": "准备抓取, 末端悬停于物品上方",
        "tx": 0, "ty": 289, "tz": 234,
    },
    "PICK": {
        "desc": "抓取高度, 下降至物品表面",
        "tx": 0, "ty": 350, "tz": 185,
    },
    "LIFT": {
        "desc": "运输高度, 抬起后安全移动",
        "tx": 0, "ty": 175, "tz": 199,
    },
    "PLACE": {
        "desc": "放置高度, 目标区释放物品",
        "tx": 0, "ty": 289, "tz": 210,
    },
}

# ========== 抓取规则常量 ==========
ALIGN_TOLERANCE_PX = 10       # 视觉对准误差阈值 (像素)
GRIPPER_CLOSE_TIME = 0.3      # 夹爪闭合时间 (秒)
GRIPPER_OPEN_TIME = 0.3       # 夹爪打开时间 (秒)
ARM_MOVE_TIMEOUT = 3.0        # 机械臂单次运动超时 (秒)
PICK_CONFIRM_DELAY = 0.3      # 抓取后确认延迟
PLACE_CONFIRM_DELAY = 0.3     # 放置后确认延迟
POSCALI_MIN_DISTANCE = 2.0    # 视觉定位精度阈值
SCAN_TIMEOUT = 12.0           # 物品搜索超时
ARUCO_READ_TIMEOUT = 5.0      # ArUco 读取超时
def get_route_waypoints(route_key):
    """获取路线的途经点坐标列表"""
    if route_key in ROUTES:
        return [NAV_POINTS[k] for k in ROUTES[route_key]]
    return []


def get_zone_return_route(zone):
    """获取从投放区返回 E 区的路线"""
    key = "{}_to_E".format(zone)
    return get_route_waypoints(key) if key in ROUTES else []


class RobotModel:
    def __init__(self):
        # 运行平台
        env_platform = os.environ.get("AGV_PLATFORM")
        if env_platform is not None:
            self.platform = int(env_platform)
        else:
            self.platform = 0 if sys.platform == "win32" else 1

        # 检测模式
        self.detect_mode = os.environ.get("AGV_DETECT_MODE", "auto")
        self.yolo_model_path = os.environ.get("AGV_YOLO_MODEL",
            os.path.expanduser("~/agv_上位机/models/best.pt"))

        self.lock = threading.Lock()

        # ---- 系统状态 ----
        self.connection_status = "未接"
        self.system_status = "离线"
        self.start_time = time.time()
        self.operation_count = 0

        # ---- 舵机状态 ----
        self.servo1_state = False
        self.servo2_state = False
        self.servo3_state = 0
        self.servo4_state = 1

        # ---- 比赛状态 ----
        self.mainTaskIsRunning = False
        self.subTaskNum = 0
        self.currentBatch = 0
        self.taskLock = False
        self.catchHeight = 113

        # 比赛状态机
        self.competition_state = "IDLE"
        self.current_item_id = 0
        self.current_aruco_id = 0
        self.current_target_zone = ""
        self.completed_items = []
        self.remaining_items = [1, 2, 3, 4]
        self.match_start_time = 0
        self.match_elapsed = 0

        # ---- 视觉检测结果 ----
        self.detected_item_id = IntVar(0)
        self.detected_confidence = FloatVar(0.0)
        self.detected_aruco_id = IntVar(0)
        self.target_zone = StringVar("")

        # ---- 机械臂参数 ----
        self.trackingEnabled = False
        self.speedmodeEnabled = False

        self.xPos = FloatVar(0.0)
        self.yPos = FloatVar(175.0)
        self.zPos = FloatVar(199.0)
        self.speedX = FloatVar(0.0)
        self.speedY = FloatVar(0.0)
        self.alpha0 = FloatVar(0.0)
        self.armDirection = IntVar(1)
        self.QRdata = StringVar("等待比赛开始")
        self.isCarReached = IntVar(0)
        self.isRotateReached = IntVar(0)

        # HSV (降级方案)
        self.hMin = IntVar(0)
        self.hMax = IntVar(179)
        self.sMin = IntVar(0)
        self.sMax = IntVar(255)
        self.vMin = IntVar(0)
        self.vMax = IntVar(255)

    def increment_operation_count(self):
        self.operation_count += 1

    def get_uptime(self):
        return time.time() - self.start_time

    def reset_competition(self):
        self.competition_state = "IDLE"
        self.current_item_id = 0
        self.current_aruco_id = 0
        self.current_target_zone = ""
        self.completed_items = []
        self.remaining_items = [1, 2, 3, 4]
        self.match_start_time = time.time()
        self.match_elapsed = 0
        self.detected_item_id.set(0)
        self.detected_confidence.set(0.0)
        self.detected_aruco_id.set(0)
        self.target_zone.set("")


class FloatVar(QObject):
    value_changed = Signal(float)

    def __init__(self, value=0.0):
        super().__init__()
        self._value = float(value)

    def get(self):
        return self._value

    def set(self, value):
        if self._value != value:
            self._value = float(value)
            self.value_changed.emit(self._value)


class IntVar(QObject):
    value_changed = Signal(int)

    def __init__(self, value=0):
        super().__init__()
        self._value = int(value)

    def get(self):
        return self._value

    def set(self, value):
        if self._value != value:
            self._value = int(value)
            self.value_changed.emit(self._value)


class StringVar(QObject):
    value_changed = Signal(str)

    def __init__(self, value=""):
        super().__init__()
        self._value = str(value)

    def get(self):
        return self._value

    def set(self, value):
        if self._value != value:
            self._value = str(value)
            self.value_changed.emit(self._value)


GLOBAL_MODEL = RobotModel()
