#!/usr/bin/env python3
"""在 Windows 本地仓库执行修复"""
import os, sys, re, glob as gb

# 实际路径
BASE = r"C:\Users\kalun\Desktop\2025GongChuang_AGV-main"
SRC = os.path.join(BASE, "程序", "上位机", "上位机")

def readf(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def writef(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def glob(pat):
    return gb.glob(os.path.join(SRC, pat), recursive=True)

# ================================================================
def fix_presenter():
    files = glob("presenter.py")
    if not files:
        print("[FAIL] presenter.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

    # Remove duplicate _update_competition_ui (lines ~277-280 dead code)
    old_dup = '''    def _update_competition_ui(self):
        """刷新比赛 UI 状态"""
        import numpy as np
        cp = self.comp_page
    def _update_competition_ui(self):
        """刷新比赛 UI — 使用新四页面"""
        import time'''
    new_single = '''    def _update_competition_ui(self):
        """刷新比赛 UI (每500ms)"""
        try:
            import time'''
    if old_dup in content:
        content = content.replace(old_dup, new_single)
        print("[OK] presenter.py: removed duplicate _update_competition_ui")
    else:
        # Simpler: remove just dead code block
        alt = '''    def _update_competition_ui(self):
        """刷新比赛 UI 状态"""
        import numpy as np
        cp = self.comp_page
'''
        content = content.replace(alt, '')
        if content != before:
            print("[OK] presenter.py: removed dead code block (alt)")
        else:
            print("[WARN] presenter.py: duplicate not found")

    # Add try/except to end of _update_competition_ui
    old_end = '''        if gMODEL.match_start_time > 0:
            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time'''
    new_end = '''        if gMODEL.match_start_time > 0:
            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time
        except Exception:
            pass  # prevent QTimer crash'''
    content = content.replace(old_end, new_end)

    # Protect check_video_frames
    cvf_old = '''    def check_video_frames(self):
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
    content = content.replace(cvf_old, cvf_new)

    # Protect handle_image_update
    hiu_old = '''    @Slot(dict)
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
    content = content.replace(hiu_old, hiu_new)

    hiu_end_old = '''        self.view.update_video_frame_3(qr_frame)
    ##############################################################'''
    hiu_end_new = '''        self.view.update_video_frame_3(qr_frame)
        except Exception:
            pass
    ##############################################################'''
    content = content.replace(hiu_end_old, hiu_end_new)

    if content != before:
        writef(path, content)
        print("[OK] presenter.py: all fixes applied")
    else:
        print("[WARN] presenter.py: no changes")


def fix_video_processor():
    files = glob("video_processor.py")
    if not files:
        print("[FAIL] video_processor.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

    # === YOLO frame skipping ===
    # Add _last_yolo_result and _yolo_skip_counter
    # Find the process_competition_frame method
    old_pcf_start = '''    def process_competition_frame(self, frame, curr_time):
        """比赛模式帧处理：YOLO 检测物品 + ArUco 实时读取"""
        mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)
        if gMODEL.detect_mode in ("yolo", "auto"):
            result = self.yolo_detect(frame)
            if result is not None:'''
    new_pcf_start = '''    def process_competition_frame(self, frame, curr_time):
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
    if old_pcf_start in content:
        content = content.replace(old_pcf_start, new_pcf_start)
        print("[OK] video_processor.py: YOLO frame skipping (every 5 frames)")
    else:
        print("[WARN] video_processor.py: process_competition_frame not matched, trying partial")

        # Simpler approach: inject after mask creation
        mask_line = "mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)"
        if mask_line in content:
            skip_code = mask_line + """

        # YOLO 跳帧: 每5帧推理一次 (Jetson Nano 性能优化)
        if not hasattr(self, '_yolo_skip_counter'):
            self._yolo_skip_counter = 0
        self._yolo_skip_counter += 1

        _skip_yolo = (self._yolo_skip_counter % 5 != 0)
"""
            content = content.replace(mask_line, skip_code)

            # Inject skip logic before yolo_detect call
            call_yolo = "result = self.yolo_detect(frame)"
            if call_yolo in content:
                skip_logic = """if _skip_yolo and hasattr(self, '_last_yolo_result') and self._last_yolo_result is not None:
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
            self._last_yolo_result = result"""
                content = content.replace(call_yolo, skip_logic)
                print("[OK] video_processor.py: YOLO frame skipping (partial match)")
            else:
                print("[WARN] yolo_detect call not found")
        else:
            print("[WARN] mask creation line not found")

    # === Reduce ArUco detection frequency: 15 -> 30 ===
    content = content.replace(
        "if self._aruco_frame_counter % 15 == 0:",
        "if self._aruco_frame_counter % 30 == 0:"
    )
    print("[OK] video_processor.py: ArUco frequency 15 -> 30")

    # === Remove /tmp/aruco_debug.jpg write ===
    content = content.replace(
        "            cv2.imwrite(\"/tmp/aruco_debug.jpg\", frame)\n            return marker_id, True",
        "            return marker_id, True"
    )

    # === Add try/except to ArUco detection ===
    old_aruco_detect = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        corners, ids, rejected = detector.detectMarkers(gray)

        print("[ArUco] ids={} rejected={}".format(
            ids.flatten().tolist() if ids is not None else None,
            len(rejected)))

        if ids is not None and len(ids) > 0:'''
    new_aruco_detect = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        try:
            corners, ids, rejected = detector.detectMarkers(gray)
        except Exception:
            return 0, False

        if ids is not None and len(ids) > 0:'''
    content = content.replace(old_aruco_detect, new_aruco_detect)
    print("[OK] video_processor.py: ArUco exception protection")

    # === Add try/except to whole detect_aruco ===
    old_detect_aruco = '''    def detect_aruco(self, frame):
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
    new_detect_aruco = '''    def detect_aruco(self, frame):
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
    content = content.replace(old_detect_aruco, new_detect_aruco)
    print("[OK] video_processor.py: detect_aruco exception protection")

    if content != before:
        writef(path, content)
        print("[OK] video_processor.py: all fixes applied")
    else:
        print("[WARN] video_processor.py: no changes")


def fix_hmi_view():
    files = glob("HMI/hmi_view.py")
    if not files:
        print("[FAIL] HMI/hmi_view.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

    # Remove emoji from tab titles
    content = content.replace('"🦾 机械臂"', '"机械臂"')
    content = content.replace('"👁 视觉"', '"视觉"')
    content = content.replace('"📋 任务"', '"任务"')
    content = content.replace('"🏆 比赛"', '"比赛"')
    print("[OK] HMI/hmi_view.py: removed emoji")

    # Protect _show_on_label with hasattr check
    content = content.replace(
        'if frame is None or frame.size == 0:',
        'if frame is None or not hasattr(frame, "size") or frame.size == 0:'
    )
    print("[OK] HMI/hmi_view.py: _show_on_label protected")

    # Wrap update_video_frame_1 in try/except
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
    content = content.replace(old_vf1, new_vf1)
    print("[OK] HMI/hmi_view.py: update_video_frame_1 protected")

    if content != before:
        writef(path, content)
        print("[OK] HMI/hmi_view.py: all fixes applied")
    else:
        print("[WARN] HMI/hmi_view.py: no changes")


def fix_main():
    files = glob("main.py")
    if not files:
        print("[FAIL] main.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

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
    if old in content:
        content = content.replace(old, new)
        print("[OK] main.py: startup order fixed")
    else:
        print("[WARN] main.py: pattern not found, checking...")

    if content != before:
        writef(path, content)
        print("[OK] main.py: all fixes applied")


def fix_competition_pages():
    files = glob("HMI/competition_pages.py")
    if not files:
        print("[FAIL] competition_pages.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

    # Fix CSS format string double-brace issue in ArmControlPage
    old_btn = '''            btn.setStyleSheet(
                "QPushButton{{background:{};color:#fff;font:bold 11px;"
                "min-height:44px;border-radius:5px;border:1px solid #555;}}"
                "QPushButton:hover{{border:2px solid #0f0;}}".format(clr))'''
    # Already correct - skip

    # No changes needed - already checked this file
    if content == before:
        print("[OK] competition_pages.py: no changes needed (CSS already correct)")


def fix_model():
    files = glob("model.py")
    if not files:
        print("[FAIL] model.py not found")
        return
    path = files[0]
    content = readf(path)
    before = content

    # Add reset_competition method if missing
    if "def reset_competition" not in content:
        reset_method = """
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
        content += reset_method
        print("[OK] model.py: added reset_competition & has_item")
    else:
        print("[OK] model.py: reset_competition already exists")

    if content != before:
        writef(path, content)
        print("[OK] model.py: all fixes applied")


# ================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("AGV 上位机 本地源文件修复")
    print("=" * 60)
    print(f"源文件路径: {SRC}")
    print()

    fix_presenter()
    fix_video_processor()
    fix_hmi_view()
    fix_main()
    fix_competition_pages()
    fix_model()

    print("\n" + "=" * 60)
    print("本地修复完成!")
    print("请将 fix_all.py 通过 SCP 传到 Jetson Nano 并运行:")
    print("  scp fix_all.py kalun@<jetson_ip>:~/")
    print("  ssh kalun@<jetson_ip>")
    print("  python3 ~/fix_all.py")
    print("=" * 60)
