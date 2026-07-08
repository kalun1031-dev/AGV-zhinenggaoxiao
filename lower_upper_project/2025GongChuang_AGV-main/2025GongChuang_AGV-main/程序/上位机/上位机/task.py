# -*- coding: utf-8 -*-
"""
实景搬运赛 — 精确规则状态机
"""
import threading
import time
import numpy as np
import ZDT
from model import (
    GLOBAL_MODEL as gMODEL, ITEM_TYPES, ARUCO_ZONE_MAP,
    NAV_POINTS, ROUTES, ZONE_DESC, MATCH_TIME_LIMIT,
    ARM_POSES, ALIGN_TOLERANCE_PX, GRIPPER_CLOSE_TIME,
    GRIPPER_OPEN_TIME, ARM_MOVE_TIMEOUT, POSCALI_MIN_DISTANCE,
    SCAN_TIMEOUT, ARUCO_READ_TIMEOUT,
    get_route_waypoints
)
from robocal import MotionParams as MP
from presenter import AppPresenter
from stm32 import STM32Controller


class TaskProcessor:
    def __init__(self, presenter: AppPresenter):
        self.PRE = presenter
        self.arm = self.PRE.arm
        self.vision = self.PRE.vision
        self.stm32 = self.PRE.STM32
        self.pid1 = self.PRE.pid1
        self.pid2 = self.PRE.pid2
        self.mat1 = self.PRE.matter1

        # PID 变量
        self.feedback_distance = 0.0
        self.feedback_counter = 0
        self.relX = 0.0
        self.relY = 0.0
        self.PID_Task_target_update_flag = True
        self.PID_Task_speed_clear_flag = False
        self.PID_Task_set_speed = {"x": 0.0, "y": 0.0, "total": 0.0}
        self.PID_Task_reached_flag = False

        # 后台任务
        self.running_bg_tasks = False
        self.exit_flag_bg_tasks = False
        self.thread_bg_tasks = None
        self.running_main_task = False
        self.exit_flag_main_task = False
        self.thread_main_task = None

        # 频率控制
        self.prev_stm32_receive_time = 0.0
        self.prev_zdt_receive_time = 0.0
        self.prev_message_update_time = 0.0
        self.prev_pid_task_time = 0.0

        self._current_x = 0.0
        self._current_y = 0.0

        # 抓取状态 (夹爪状态跟踪)
        self._gripper_closed = False
        self._object_secured = False

    # ==================== 后台任务 ====================
    def run_bg_tasks(self):
        while not self.exit_flag_bg_tasks:
            time.sleep(0.001)
            curr = time.time()
            if curr - self.prev_stm32_receive_time >= 0.01:
                self.stm32.Data_Receive()
                self.prev_stm32_receive_time = curr
            if curr - self.prev_zdt_receive_time >= 0.01:
                ZDT.Receive()
                self.prev_zdt_receive_time = curr
            if curr - self.prev_message_update_time >= 0.1:
                self.Message_Update_Task()
                self.prev_message_update_time = curr
            if curr - self.prev_pid_task_time >= 0.02:
                self.PID_Task()
                self.prev_pid_task_time = curr

    # ==================== 比赛主任务 ====================
    def run_main_task(self):
        """实景搬运赛主任务 — 精确规则状态机"""
        self.vision.Detect_Mode = 2
        gMODEL.reset_competition()
        self._gripper_closed = False
        self._object_secured = False
        self._goto_pose("HOME", "归位")
        self.PRE.add_log("[比赛] 初始化完成, 从F区出发")

        self._navigate_route("F_to_E", "F→E 前往货物区")
        self._goto_pose("SEARCH", "搜索姿态")

        while self._is_running() and gMODEL.remaining_items:
            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time
            if gMODEL.match_elapsed > MATCH_TIME_LIMIT:
                self.PRE.add_log("[比赛] 超时！")
                break

            # ====== 搜索+对准 ======
            gMODEL.competition_state = "ALIGN"
            self.PRE.add_log("[比赛] YOLO 搜索物品...")
            self.arm.set_armDir_ui(1)

            if not self._scan_and_align():
                self.PRE.add_log("[比赛] 未检测到物品, 旋转继续搜索")
                self._car_rotate(90, 10)
                continue

            # ====== 准备抓取 ======
            gMODEL.competition_state = "PICK_READY"
            self.PRE.add_log("[比赛] 视觉对准完成, 准备抓取")
            self._goto_pose("PICK_READY", "准备抓取")
            time.sleep(0.2)

            # ====== 抓取 ======
            gMODEL.competition_state = "PICK"
            self.PRE.add_log("[比赛] 下降至抓取高度...")
            self._goto_pose("PICK", "抓取")

            # 闭合夹爪
            self.stm32.Gripper_En(1)
            time.sleep(GRIPPER_CLOSE_TIME)
            self._gripper_closed = True
            self.PRE.add_log("[比赛] 夹爪已闭合")

            # 确认抓取 → 抬起
            gMODEL.competition_state = "LIFT"
            time.sleep(0.3)
            self._goto_pose("LIFT", "运输高度")
            self._object_secured = True
            self.PRE.add_log("[比赛] 物品已抓取, 升至运输高度")

            # ====== E→D: 读 ArUco ======
            self._navigate_route("E_to_D", "E→D 二维码识别区")
            gMODEL.competition_state = "READ_ARUCO"
            self.PRE.add_log("[比赛] 读取 ArUco 码...")
            gMODEL.QRdata.set("扫描 ArUco...")

            zone = self._read_aruco()
            gMODEL.current_target_zone = zone
            gMODEL.target_zone.set(zone)
            gMODEL.QRdata.set("ArUco -> {}区".format(zone))
            self.PRE.add_log("[比赛] 目标: {}区".format(zone))

            # ====== 导航至目标区 ======
            gMODEL.competition_state = "NAVIGATE"
            nav_key = "D_to_{}".format(zone)
            nav_desc = {  # 类型描述
                "D_to_A": "D→A(上坡,减速)",
                "D_to_B": "D→B(下坡,减速)",
                "D_to_C": "D→C",
            }.get(nav_key, nav_key)
            self._navigate_route(nav_key, nav_desc)

            # ====== 放置 ======
            gMODEL.competition_state = "PLACE"
            self._goto_pose("PLACE", "放置高度")
            time.sleep(0.3)
            self.stm32.Gripper_En(0)
            time.sleep(GRIPPER_OPEN_TIME)
            self._gripper_closed = False
            self._object_secured = False
            item_name = ITEM_TYPES.get(gMODEL.current_item_id, "?")
            gMODEL.completed_items.append(gMODEL.current_item_id)
            gMODEL.remaining_items.remove(gMODEL.current_item_id)
            rest = [ITEM_TYPES.get(i, "?") for i in gMODEL.remaining_items]
            self.PRE.add_log("[比赛] {} 放置完成! 剩余: {}".format(item_name, rest))

            # 回升运输高度
            self._goto_pose("LIFT", "回升运输高度")

            # 返回 E 区
            if gMODEL.remaining_items:
                gMODEL.competition_state = "RETURN_TO_E"
                return_key = "{}_to_E".format(zone)
                self._navigate_route(return_key, "返回E区")
                self._goto_pose("SEARCH", "搜索姿态")

        # ====== 返回 F 区 ======
        gMODEL.competition_state = "RETURN"
        self._goto_pose("HOME", "归位")
        self._navigate_route("E_to_F", "返回F区")
        gMODEL.competition_state = "DONE"
        gMODEL.mainTaskIsRunning = False
        elapsed = time.time() - gMODEL.match_start_time
        gMODEL.QRdata.set("比赛完成!")
        self.PRE.add_log("[比赛] 全部完成! 用时 {:.1f}s".format(elapsed))

    # ==================== 核心动作 ====================

    def _scan_and_align(self):
        """YOLO 搜索 + 底盘视觉对准 (error_x < ALIGN_TOLERANCE_PX)"""
        gMODEL.trackingEnabled = True
        t0 = time.time()
        detected_once = False

        while time.time() - t0 < SCAN_TIMEOUT:
            if not self._is_running():
                return False
            iid = gMODEL.detected_item_id.get()
            if iid > 0 and iid in gMODEL.remaining_items:
                gMODEL.current_item_id = iid
                detected_once = True
                # 计算对准误差
                err_x = self.vision.relative_x
                if abs(err_x) < ALIGN_TOLERANCE_PX:
                    gMODEL.trackingEnabled = False
                    self.arm.trigger_MoveL_Speed(0, 0)
                    return True
            time.sleep(0.05)

        gMODEL.trackingEnabled = False
        if detected_once:
            # 超时但仍检测到了 → 尝试强制对准
            err_x = self.vision.relative_x
            return abs(err_x) < 20
        return False

    def _read_aruco(self):
        """读取 ArUco 码, 超时降级映射"""
        fallback = {1: "A", 2: "B", 3: "C", 4: "C"}
        t0 = time.time()
        while time.time() - t0 < ARUCO_READ_TIMEOUT:
            frame = getattr(self.vision, '_last_frame',
                            np.zeros((480, 640, 3), dtype=np.uint8))
            aruco_id, ok = self.vision.detect_aruco(frame)
            if ok:
                zone = self.vision.aruco_id_to_zone(aruco_id)
                if zone:
                    gMODEL.current_aruco_id = aruco_id
                    return zone
            time.sleep(0.1)
        zone = fallback.get(gMODEL.current_item_id, "A")
        self.PRE.add_log("[比赛] ArUco 未识别, 降至 → {} 区".format(zone))
        return zone

    def _goto_pose(self, pose_name, tag):
        """移动机械臂到预定义姿态"""
        if pose_name not in ARM_POSES:
            self.PRE.add_log("[!] 未知姿态: {}".format(pose_name))
            return
        p = ARM_POSES[pose_name]
        from robocal import MotionParams as MP
        self.PRE.add_log("[臂] {} ({})".format(p["desc"], tag))
        mt = self.arm.MoveP_AccDec(p["tx"], p["ty"], p["tz"], MP.VelAcc.ToTrackBegin)
        if mt:
            time.sleep(mt + 0.05)

    def _navigate_route(self, route_key, tag):
        """沿线逐点导航"""
        waypoints = get_route_waypoints(route_key)
        if not waypoints:
            self.PRE.add_log("[!] 路线不存在: {}".format(route_key))
            return
        self.PRE.add_log("[导航] {} ({} 点)".format(tag, len(waypoints)))
        for i, (x, y) in enumerate(waypoints):
            if not self._is_running():
                return
            # 上坡/下坡降速
            is_uphill = route_key in ("D_to_A",)
            is_downhill = route_key in ("D_to_B",)
            speed = 1.5 if (is_uphill or is_downhill) else 1.0
            t = int(25 * speed)
            gMODEL.isCarReached.set(0)
            self.stm32.CarMove_Abs([x, y, t])
            self._wait_car("", timeout=max(t * 2, 15.0))
            self._current_x = x
            self._current_y = y
        self.PRE.add_log("  [OK] {}".format(tag))

    # ==================== 工具函数 ====================

    def _is_running(self):
        return not self.exit_flag_main_task and gMODEL.mainTaskIsRunning

    def _car_rotate(self, angle, speed):
        gMODEL.isRotateReached.set(0)
        self.stm32.Car_Rotate(angle, speed)

    def _wait_car(self, tag, timeout=30.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if gMODEL.isCarReached.get():
                return True
            if not self._is_running():
                return False
            time.sleep(0.05)
        return False

    def _wait_rotate(self, tag, timeout=20.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if gMODEL.isRotateReached.get():
                return True
            if not self._is_running():
                return False
            time.sleep(0.05)
        return False

    # ==================== 保留方法 ====================

    def Arm_Init(self):
        """旧版兼容"""
        self._goto_pose("HOME", "初始姿态")

    def ArmTo_PosFix(self):
        self.arm.MoveP_AccDec(0, 298, 155, MP.VelAcc.ToTrackBegin)

    def ArmTo_PosFix_safe(self):
        mt = self.arm.MoveP_AccDec(0, 298, self.mat1.tray_hover[2],
                                   MP.VelAcc.ToTrackBegin)
        if mt:
            time.sleep(mt + 0.05)
        else:
            time.sleep(1)
        self.arm.MoveP_AccDec(0, 298, 155, [[0, 0], [1600, 160], [1600, 200]])

    def ArmFix_ToTrayHover(self):
        ZDT.Emm_V5_Pos_Control(3, 0, 2500, 210, 2800, 1, 0)
        time.sleep(0.2)
        self.arm.MoveJ_AccDec(MP.Pos_TrayHover, MP.VelAcc.ArmFix_ToTrayHover)

    def ArmFix_ToTrayHover_safe(self):
        mt1 = self.arm.MoveP_AccDec(
            0, 298, self.mat1.tray_hover[2],
            [[0, 0], [1600, 160], [1600, 200]])
        if mt1:
            time.sleep(mt1 + 0.05)
        else:
            time.sleep(1)
        mt2 = self.arm.MoveP_AccDec_global(
            self.mat1.tray_hover, MP.VelAcc.ArmFix_ToTrayHover)
        if mt2:
            time.sleep(mt2 + 0.05)
        else:
            time.sleep(1)

    def get_r(self):
        return gMODEL.isCarReached.get()

    def clear_r(self):
        gMODEL.isCarReached.set(0)

    def carmove_r(self, xyt):
        self.stm32.CarMove_Rel(xyt)

    def car_poscal(self, sta):
        self.vision.poscali_enable_flag = sta
        self.stm32.Start_or_Stop_PosCali(sta, self.arm.armDir)

    def car_poscal_new(self, sta, dir):
        self.vision.poscali_enable_flag = sta
        self.stm32.Start_or_Stop_PosCali(sta, dir)

    # ==================== PID + 消息 ====================
    def Message_Update_Task(self):
        gMODEL.alpha0.set(self.arm.Alpha0)

    def PID_Task(self):
        if gMODEL.trackingEnabled:
            if self.PID_Task_target_update_flag:
                self.PID_Task_set_speed = {"x": 0.0, "y": 0.0, "total": 0.0}
                self.PID_Task_speed_clear_flag = True
                self.PID_Task_target_update_flag = False
            self.relX = self.vision.relative_x
            self.relY = self.vision.relative_y
            self.feedback_distance = self.vision.distance
            s = (self.pid2.compute(0, self.feedback_distance)
                 if self.feedback_distance < 20.0
                 else self.pid1.compute(0, self.feedback_distance))
            self.PID_Task_set_speed["total"] = s
            if self.feedback_distance:
                self.PID_Task_set_speed["x"] = s * self.relX / self.feedback_distance
                self.PID_Task_set_speed["y"] = s * self.relY / self.feedback_distance
            if not (self.feedback_distance <= 1.5):
                self.PID_Task_reached_flag = False
                self.arm.trigger_MoveL_Speed(
                    self.PID_Task_set_speed["x"],
                    self.PID_Task_set_speed["y"])
            elif not self.PID_Task_reached_flag:
                self.PID_Task_reached_flag = True
                self.arm.trigger_MoveL_Speed(0, 0)
                self.PRE.add_log("目标到达!")
        else:
            self.PID_Task_target_update_flag = True
            if self.PID_Task_speed_clear_flag:
                self.arm.trigger_MoveL_Speed(0, 0)
                self.pid1.reset()
                self.pid2.reset()
                self.PID_Task_speed_clear_flag = False

    # ==================== 线程管理 ====================
    def start_background_tasks(self):
        if self.running_bg_tasks:
            return
        self.running_bg_tasks = True
        self.exit_flag_bg_tasks = False
        self.thread_bg_tasks = threading.Thread(
            target=self.run_bg_tasks, daemon=True)
        self.thread_bg_tasks.start()

    def start_main_tasks(self):
        if self.running_main_task:
            return
        self.running_main_task = True
        self.exit_flag_main_task = False
        self.thread_main_task = threading.Thread(
            target=self.run_main_task, daemon=True)
        self.thread_main_task.start()

    def stop_background_tasks(self):
        self.running_bg_tasks = False
        self.exit_flag_bg_tasks = True
        if (self.thread_bg_tasks and self.thread_bg_tasks.is_alive()
                and threading.current_thread() != self.thread_bg_tasks):
            self.thread_bg_tasks.join(timeout=1.0)

    def stop_main_tasks(self):
        self.running_main_task = False
        self.exit_flag_main_task = True
        if (self.thread_main_task and self.thread_main_task.is_alive()
                and threading.current_thread() != self.thread_main_task):
            self.thread_main_task.join(timeout=1.0)
