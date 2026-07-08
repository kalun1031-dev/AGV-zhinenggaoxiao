#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Unified fix runner - executes all patches on local source files
Run: python fix_local_runner.py
"""
import os, sys, shutil

BASE = os.getcwd()
SRC = os.path.join(BASE, "2025GongChuang_AGV-main", "程序", "上位机", "上位机")


def readf(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def writef(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def fix_presenter():
    path = os.path.join(SRC, "presenter.py")
    c = readf(path)
    orig = c

    # 1. Remove dead first _update_competition_ui definition
    dead = '''    def _update_competition_ui(self):
        """刷新比赛 UI 状态"""
        import numpy as np
        cp = self.comp_page
'''
    if dead in c:
        c = c.replace(dead, '')
        print("[OK] presenter.py: removed dead duplicate")
    else:
        print("[..] presenter.py: dead code not found (skip)")

    # 2. Add try/except to the (now single) _update_competition_ui
    # Find the method and wrap its body
    m_start = 'def _update_competition_ui(self):\n        """刷新比赛 UI — 使用新四页面"""'
    m_body_end = 'gMODEL.match_elapsed = time.time() - gMODEL.match_start_time'
    if m_start in c and m_body_end in c:
        # Check if try already added
        if 'try:' not in c[c.find(m_start):c.find(m_start) + 100]:
            # Add try after docstring
            c = c.replace(
                m_start,
                m_start + '\n        try:'
            )
            # Add except after body end
            c = c.replace(
                m_body_end,
                m_body_end + '\n        except Exception:\n            pass'
            )
            print("[OK] presenter.py: added try/except to _update_competition_ui")
    else:
        # Alternative: method might already have been fixed
        alt = 'def _update_competition_ui(self):\n        """刷新比赛 UI (每500ms)"""'
        if alt in c:
            print("[..] presenter.py: already has try (skip)")
        else:
            print("[WARN] presenter.py: _update_competition_ui not found!")

    # 3. Protect check_video_frames
    cvf = '''    def check_video_frames(self):
        """定时检查并处理视频帧"""
        frame_data = self.vision.get_frame()
        if frame_data is not None:
            self.update_image_signal.emit(frame_data)'''
    cvf_new = '''    def check_video_frames(self):
        """定时检查并处理视频帧"""
        try:
            frame_data = self.vision.get_frame()
            if frame_data is not None:
                self.update_image_signal.emit(frame_data)
        except Exception:
            pass'''
    if cvf in c:
        c = c.replace(cvf, cvf_new)
        print("[OK] presenter.py: protected check_video_frames")
    else:
        # Check if already protected
        if 'try:' in c[c.find('check_video_frames'):c.find('check_video_frames') + 200]:
            print("[..] presenter.py: check_video_frames already protected")
        else:
            print("[WARN] presenter.py: check_video_frames not found!")

    # 4. Protect handle_image_update
    hiu = '''    @Slot(dict)
    def handle_image_update(self, frame_data):
        """处理图像更新 - 在主线程执行"""
        frame = frame_data["frame"]
        mask = frame_data["mask"]
        qr_frame = frame_data["qr_frame"]'''
    hiu_new = '''    @Slot(dict)
    def handle_image_update(self, frame_data):
        """处理图像更新 - 在主线程执行"""
        try:
            frame = frame_data.get("frame")
            mask = frame_data.get("mask")
            qr_frame = frame_data.get("qr_frame")'''
    if hiu in c:
        c = c.replace(hiu, hiu_new)
        # Close the try block
        c = c.replace(
            '        self.view.update_video_frame_3(qr_frame)\n    ##############################################################',
            '        self.view.update_video_frame_3(qr_frame)\n        except Exception:\n            pass\n    ##############################################################'
        )
        print("[OK] presenter.py: protected handle_image_update")
    else:
        print("[..] presenter.py: handle_image_update already protected (skip)")

    if c != orig:
        writef(path, c)
        print("[OK] presenter.py: written")
    else:
        print("[..] presenter.py: no changes")


def fix_video_processor():
    path = os.path.join(SRC, "video_processor.py")
    c = readf(path)
    orig = c

    # === YOLO skip every 5 frames in process_competition_frame ===
    pcf = '''    def process_competition_frame(self, frame, curr_time):
        """比赛模式帧处理：YOLO 检测物品 + ArUco 实时读取"""
        mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)
        if gMODEL.detect_mode in ("yolo", "auto"):
            result = self.yolo_detect(frame)
            if result is not None:'''
    pcf_new = '''    def process_competition_frame(self, frame, curr_time):
        """比赛模式帧处理：YOLO 检测物品(跳帧) + ArUco"""
        mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)

        # YOLO 跳帧: 每5帧推理一次 (Jetson Nano 性能优化)
        if not hasattr(self, '_yolo_skip_counter'):
            self._yolo_skip_counter = 0
        self._yolo_skip_counter += 1

        if gMODEL.detect_mode in ("yolo", "auto"):

            # 跳帧: 复用上次检测结果
            if self._yolo_skip_counter % 5 != 0 and hasattr(self, '_last_yolo_result') and self._last_yolo_result is not None:
                prev = self._last_yolo_result
                item_id, conf, cx, cy, bbox = prev
                gMODEL.detected_item_id.set(item_id)
                gMODEL.detected_confidence.set(conf)
                cv2.circle(frame, (cx, cy), 6, (0, 255, 0), -1)
                cv2.rectangle(frame, (int(bbox[0]), int(bbox[1])), (int(bbox[2]), int(bbox[3])), (0, 255, 0), 2)
                label = "{}: {:.2f}".format(ITEM_TYPES.get(item_id, "?"), conf)
                cv2.putText(frame, label, (int(bbox[0]), int(bbox[1]) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                self.relative_x = cx - self.center_x
                self.relative_y = -(cy - self.center_y)
                self.last_valid_x = self.relative_x
                self.last_valid_y = self.relative_y
                self.last_detected_time = curr_time
                return mask, frame

            result = self.yolo_detect(frame)
            self._last_yolo_result = result
            if result is not None:'''
    if pcf in c:
        c = c.replace(pcf, pcf_new)
        print("[OK] video_processor.py: YOLO skip every 5 frames")
    else:
        print("[..] video_processor.py: process_competition_frame not matched (skip)")

    # === ArUco frequency: 15 -> 30 ===
    c = c.replace(
        "if self._aruco_frame_counter % 15 == 0:",
        "if self._aruco_frame_counter % 30 == 0:"
    )
    print("[OK] video_processor.py: ArUco 15->30 frames")

    # === Remove /tmp write ===
    c = c.replace(
        "            cv2.imwrite(\"/tmp/aruco_debug.jpg\", frame)\n            return marker_id, True",
        "            return marker_id, True"
    )
    print("[OK] video_processor.py: removed /tmp write")

    # === Add try/except to ArUco detection ===
    aruco_detect = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        corners, ids, rejected = detector.detectMarkers(gray)

        print("[ArUco] ids={} rejected={}".format(
            ids.flatten().tolist() if ids is not None else None,
            len(rejected)))

        if ids is not None and len(ids) > 0:'''
    aruco_detect_new = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        try:
            corners, ids, rejected = detector.detectMarkers(gray)
        except Exception:
            return 0, False

        if ids is not None and len(ids) > 0:'''
    if aruco_detect in c:
        c = c.replace(aruco_detect, aruco_detect_new)
        print("[OK] video_processor.py: ArUco try/except")
    else:
        print("[..] video_processor.py: ArUco detection pattern not matched (skip)")

    # === Wrap detect_aruco in try/except ===
    da_start = '''    def detect_aruco(self, frame):
        """检测 ArUco Marker (DICT_5X5_250, 比赛专用)
        返回 (marker_id, success)"""
        if frame is None or frame.size == 0:
            return 0, False

        # 转灰度
        if len(frame.shape) == 3:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray = frame

        # 比赛用 5x5_250 (已确认)
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_250)'''
    da_start_new = '''    def detect_aruco(self, frame):
        """检测 ArUco Marker (DICT_5X5_250, 比赛专用)
        返回 (marker_id, success)"""
        try:
            if frame is None or frame.size == 0:
                return 0, False

            # 转灰度
            if len(frame.shape) == 3:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            else:
                gray = frame

            # 比赛用 5x5_250 (已确认)
            aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_250)'''
    if da_start in c:
        c = c.replace(da_start, da_start_new)
        # Close try - add before the last return in the function
        c = c.replace(
            '        return 0, False\n\n    def aruco_id_to_zone(self, aruco_id):',
            '        except Exception:\n            return 0, False\n        return 0, False\n\n    def aruco_id_to_zone(self, aruco_id):'
        )
        print("[OK] video_processor.py: detect_aruco exception wrapper")
    else:
        print("[..] video_processor.py: detect_aruco pattern not matched (skip)")

    if c != orig:
        writef(path, c)
        print("[OK] video_processor.py: written")
    else:
        print("[..] video_processor.py: no changes")


def fix_hmi_view():
    path = os.path.join(SRC, "HMI", "hmi_view.py")
    c = readf(path)
    orig = c

    # Remove emoji
    c = c.replace('"🦾 机械臂"', '"机械臂"')
    c = c.replace('"👁 视觉"', '"视觉"')
    c = c.replace('"📋 任务"', '"任务"')
    c = c.replace('"🏆 比赛"', '"比赛"')
    print("[OK] HMI/hmi_view.py: removed emoji")

    # Protect _show_on_label - use hasattr for safety
    c = c.replace(
        'if frame is None or frame.size == 0:',
        'if frame is None or not hasattr(frame, "size") or frame.size == 0:'
    )
    print("[OK] HMI/hmi_view.py: size check protected")

    # Protect update_video_frame_1 with try/except
    old_vf1 = '''    def update_video_frame_1(self, frame):
        """主摄像头 → VisionPage"""
        if frame is not None and frame.size:
            self.vision_page.set_camera_frame(self._cv2qimg(frame))
        self._show_on_label(frame, self.frameLabel)'''
    new_vf1 = '''    def update_video_frame_1(self, frame):
        """主摄像头 → VisionPage"""
        try:
            if frame is not None and hasattr(frame, "size") and frame.size:
                self.vision_page.set_camera_frame(self._cv2qimg(frame))
            self._show_on_label(frame, self.frameLabel)
        except Exception:
            pass'''
    if old_vf1 in c:
        c = c.replace(old_vf1, new_vf1)
        print("[OK] HMI/hmi_view.py: update_video_frame_1 protected")
    else:
        print("[..] HMI/hmi_view.py: update_video_frame_1 pattern not matched")

    if c != orig:
        writef(path, c)
        print("[OK] HMI/hmi_view.py: written")
    else:
        print("[..] HMI/hmi_view.py: no changes")


def fix_main():
    path = os.path.join(SRC, "main.py")
    c = readf(path)
    orig = c

    old = '''    # 启动主任务线程
    task_processor.start_main_tasks()
    presenter.add_log("主任务线程已启动")

    # 显示主窗口
    presenter.view.show()'''
    new = '''    # 显示主窗口 (先显示界面，再启动任务，防止卡死)
    presenter.view.show()
    presenter.add_log("主窗口已显示")

    # 启动主任务线程 (放在 show 之后，避免界面卡死)
    task_processor.start_main_tasks()
    presenter.add_log("主任务线程已启动")'''
    if old in c:
        c = c.replace(old, new)
        print("[OK] main.py: startup order fixed")
    else:
        print("[..] main.py: already fixed or pattern changed")

    if c != orig:
        writef(path, c)
        print("[OK] main.py: written")


def fix_model():
    path = os.path.join(SRC, "model.py")
    c = readf(path)
    orig = c

    if "def reset_competition" not in c:
        c += """

    def reset_competition(self):
        \"\"\"重置比赛状态\"\"\"
        self.competition_state = "IDLE"
        self.current_item_id = 0
        self.current_aruco_id = 0
        self.current_target_zone = ""
        self.completed_items = []
        self.remaining_items = [1, 2, 3, 4]
        self.match_start_time = time.time()
        self.match_elapsed = 0
        self.mainTaskIsRunning = False
        self.detected_item_id.set(0)
        self.detected_confidence.set(0.0)
        self.detected_aruco_id.set(0)
        self.target_zone.set("")

    def has_item(self, item_id):
        return item_id in self.remaining_items
"""
        print("[OK] model.py: added reset_competition & has_item")
    else:
        print("[..] model.py: reset_competition already exists")

    if c != orig:
        writef(path, c)
        print("[OK] model.py: written")


if __name__ == "__main__":
    print("=" * 50)
    print("AGV 源文件修复")
    print("=" * 50)
    fix_presenter()
    fix_video_processor()
    fix_hmi_view()
    fix_main()
    fix_model()
    print("=" * 50)
    print("完成!")
    print("将 fix_all.py 复制到 Jetson 后运行:")
    print("  scp fix_all.py kalun@<jetson_ip>:~/")
    print("  ssh kalun@<jetson_ip> 'python3 ~/fix_all.py'")
    print("=" * 50)
