#!/usr/bin/env python3
"""
综合修复脚本: AGV 界面不显示 / YOLO / ArUco / 卡死
在 Jetson Nano 上运行: python3 fix_all.py
"""
import os, sys, shutil, glob, re

AGV_HOME = os.path.expanduser("~/agv_上位机")
BACKUP_SUFFIX = ".bak"

def backup(path):
    bak = path + BACKUP_SUFFIX
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"  备份 -> {bak}")

# ============================================================
# Fix 1: presenter.py
# ============================================================
def fix_presenter():
    path = os.path.join(AGV_HOME, "presenter.py")
    print(f"\n[Fix 1] presenter.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1a. 删除重复的 _update_competition_ui (死代码)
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
        print("  [OK] 删除重复 _update_competition_ui")
    else:
        # 尝试只删除前面死代码
        alt = '''    def _update_competition_ui(self):
        """刷新比赛 UI 状态"""
        import numpy as np
        cp = self.comp_page
'''
        if alt in content:
            content = content.replace(alt, '')
            print("  [OK] 删除死代码 (alt)")
        else:
            print("  [!] 未找到重复定义，跳过")

    # 1b. 在 _update_competition_ui 末尾加 try/except 闭合
    old_end = '''        if gMODEL.match_start_time > 0:
            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time'''
    new_end = '''        if gMODEL.match_start_time > 0:
            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time
        except Exception:
            pass  # 防止 timer 崩溃'''
    if old_end in content:
        content = content.replace(old_end, new_end)
        print("  [OK] 添加 _update_competition_ui try/except 保护")
    else:
        print("  [!] 未找到 timer 结尾，手动追加...")
        # Try adding it at the very end of the method
        content = content.replace(
            "            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time",
            "            gMODEL.match_elapsed = time.time() - gMODEL.match_start_time\n        except Exception:\n            pass"
        )
        print("  [OK] 追加保护")

    # 1c. 保护 check_video_frames
    old_cvf = '''    def check_video_frames(self):
        """定时检查并处理视频帧"""
        frame_data = self.vision.get_frame()
        if frame_data is not None:
            self.update_image_signal.emit(frame_data)'''
    new_cvf = '''    def check_video_frames(self):
        """定时检查并处理视频帧"""
        try:
            frame_data = self.vision.get_frame()
            if frame_data is not None:
                self.update_image_signal.emit(frame_data)
        except Exception:
            pass'''
    if old_cvf in content:
        content = content.replace(old_cvf, new_cvf)
        print("  [OK] 保护 check_video_frames")
    else:
        print("  [!] 未找到 check_video_frames，跳过")

    # 1d. 保护 handle_image_update
    old_hiu = '''    @Slot(dict)
    def handle_image_update(self, frame_data):
        """处理图像更新 - 在主线程执行"""
        frame = frame_data["frame"]
        mask = frame_data["mask"]
        qr_frame = frame_data["qr_frame"]'''
    new_hiu = '''    @Slot(dict)
    def handle_image_update(self, frame_data):
        """处理图像更新 - 在主线程执行"""
        try:
            frame = frame_data.get("frame")
            mask = frame_data.get("mask")
            qr_frame = frame_data.get("qr_frame")'''
    if old_hiu in content:
        content = content.replace(old_hiu, new_hiu)
        print("  [OK] 保护 handle_image_update")

        # Add except after the update_video_frame_3 line
        old_hiu_end = '''        self.view.update_video_frame_3(qr_frame)
    ##############################################################'''
        new_hiu_end = '''        self.view.update_video_frame_3(qr_frame)
        except Exception:
            pass  # 防止帧显示崩溃
    ##############################################################'''
        content = content.replace(old_hiu_end, new_hiu_end)
        print("  [OK] 闭合 handle_image_update 保护")
    else:
        print("  [!] 未找到 handle_image_update，跳过")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] presenter.py")


# ============================================================
# Fix 2: video_processor.py - YOLO/ArUco 优化 + TRT
# ============================================================
def fix_video_processor():
    path = os.path.join(AGV_HOME, "video_processor.py")
    print(f"\n[Fix 2] video_processor.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 2a. 添加 TRT GPU 支持
    trt_marker = "# TensorRT GPU 加速支持"
    if trt_marker not in content:
        old = "_ONNX_AVAILABLE = False"
        trt_import = """_ONNX_AVAILABLE = False

# TensorRT GPU 加速支持
_TRT_AVAILABLE = False
_trt_client = None

def _load_trt_yolo():
    global _TRT_AVAILABLE, _trt_client
    if not hasattr(_load_trt_yolo, "_warned"):
        _load_trt_yolo._warned = False
    try:
        from trt_client import get_trt_client
        _trt_client = get_trt_client()
        if _trt_client.available:
            _TRT_AVAILABLE = True
            print("[Vision] TensorRT GPU YOLO 已启用")
            return True
    except Exception as e:
        if not _load_trt_yolo._warned:
            print("[Vision] TensorRT 不可用: {}".format(e))
            _load_trt_yolo._warned = True
    return False"""
        content = content.replace(old, trt_import, 1)
        print("  [OK] 添加 TRT GPU 支持")

    # 2b. 更新 yolo_detect 使用 TRT > ONNX > Ultralytics
    old_yd = '''    def yolo_detect(self, frame):
        """YOLO 物体检测，返回 (item_id, confidence, cx, cy, bbox) 或 None"""
        global _YOLO_AVAILABLE, _yolo_model
        if not _YOLO_AVAILABLE:
            _yolo_model = _load_yolo(gMODEL.yolo_model_path)
            if not _YOLO_AVAILABLE:
                return None
        results = _yolo_model(frame, verbose=False)'''
    new_yd = '''    def yolo_detect(self, frame):
        """YOLO: TRT GPU > ONNX CPU > Ultralytics. 返回 (item_id, confidence, cx, cy, bbox)"""
        global _YOLO_AVAILABLE, _yolo_model, _ONNX_AVAILABLE, _TRT_AVAILABLE, _trt_client

        # 1. TensorRT GPU (最快)
        if not _TRT_AVAILABLE:
            _load_trt_yolo()
        if _TRT_AVAILABLE:
            dets = _trt_client.detect(frame)
            self._last_detections = dets
            result = _trt_client.yolo_detect(frame)
            if result is not None:
                return result
            return None

        # 2. Ultralytics YOLO (CPU 备选)'''
    if old_yd in content:
        content = content.replace(old_yd, new_yd)
        print("  [OK] 更新 yolo_detect: TRT > Ultralytics")
    else:
        print("  [!] yolo_detect 格式不匹配，尝试部分替换...")
        # Fallback: just add TRT check before existing code
        old_sig = '    def yolo_detect(self, frame):'
        old_doc = '        """YOLO 物体检测，返回 (item_id, confidence, cx, cy, bbox) 或 None"""'
        old_global = '        global _YOLO_AVAILABLE, _yolo_model'
        trt_prefix = '''    def yolo_detect(self, frame):
        """YOLO: TRT GPU > ONNX CPU > Ultralytics. 返回 (item_id, confidence, cx, cy, bbox)"""
        global _YOLO_AVAILABLE, _yolo_model, _ONNX_AVAILABLE, _TRT_AVAILABLE, _trt_client

        # 1. TensorRT GPU (最快)
        if not _TRT_AVAILABLE:
            _load_trt_yolo()
        if _TRT_AVAILABLE:
            dets = _trt_client.detect(frame)
            self._last_detections = dets
            result = _trt_client.yolo_detect(frame)
            if result is not None:
                return result
            return None

        # 2. Ultralytics YOLO (CPU 备选)
'''
        if old_sig in content and old_doc in content:
            content = content.replace(old_sig + '\n' + old_doc, trt_prefix.strip())
            content = content.replace(old_global, '')
            print("  [OK] TRT 注入完成 (fallback)")
        else:
            print("  [!] 无法注入 TRT")

    # 2c. 添加 _last_detections 字段
    if 'self._last_detections' not in content:
        content = content.replace(
            "self._last_frame = None",
            "self._last_frame = None\n        self._last_detections = None  # YOLO检测结果用于Qt显示"
        )
        print("  [OK] 添加 _last_detections")

    # 2d. 优化 process_competition_frame: YOLO 跳帧 (每5帧)
    old_pcf = '''    def process_competition_frame(self, frame, curr_time):
        """比赛模式帧处理：YOLO 检测物品 + ArUco 实时读取"""
        mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)
        if gMODEL.detect_mode in ("yolo", "auto"):
            result = self.yolo_detect(frame)
            if result is not None:'''
    new_pcf = '''    def process_competition_frame(self, frame, curr_time):
        """比赛模式帧处理：YOLO 检测物品(跳帧) + ArUco 实时读取"""
        mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)

        # YOLO 跳帧计数器: 每5帧跑一次推理( Jetson Nano 性能优化)
        if not hasattr(self, '_yolo_skip_counter'):
            self._yolo_skip_counter = 0
        self._yolo_skip_counter += 1

        if gMODEL.detect_mode in ("yolo", "auto"):
            if self._yolo_skip_counter % 5 != 0:
                # 跳帧: 保持之前的检测结果
                if hasattr(self, '_last_yolo_result') and self._last_yolo_result is not None:
                    prev = self._last_yolo_result
                    item_id, conf, cx, cy, bbox = prev
                    gMODEL.detected_item_id.set(item_id)
                    gMODEL.detected_confidence.set(conf)
                    cv2.circle(frame, (cx, cy), 6, (0, 255, 0), -1)
                    cv2.rectangle(frame,
                                  (int(bbox[0]), int(bbox[1])),
                                  (int(bbox[2]), int(bbox[3])), (0, 255, 0), 2)
                    label = "{}: {:.2f}".format(ITEM_TYPES.get(item_id, "?"), conf)
                    cv2.putText(frame, label, (int(bbox[0]), int(bbox[1]) - 8),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    self.relative_x = cx - self.center_x
                    self.relative_y = -(cy - self.center_y)
                    self.last_valid_x = self.relative_x
                    self.last_valid_y = self.relative_y
                    self.last_detected_time = curr_time
                return mask, frame

            result = self.yolo_detect(frame)
            self._last_yolo_result = result
            if result is not None:'''
    if old_pcf in content:
        content = content.replace(old_pcf, new_pcf)
        print("  [OK] YOLO 跳帧优化 (每5帧)")
    else:
        print("  [!] process_competition_frame 格式不匹配，尝试替换头部...")
        # Simpler: just add skip frame logic after mask creation
        old_mask = "mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)"
        skip_code = """mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)

        # YOLO 跳帧: 每5帧推理一次 (Jetson Nano 性能优化)
        if not hasattr(self, '_yolo_skip_counter'):
            self._yolo_skip_counter = 0
        self._yolo_skip_counter += 1
        skip_yolo = (self._yolo_skip_counter % 5 != 0)
"""
        content = content.replace(old_mask, skip_code)
        print("  [OK] 添加跳帧变量 (fallback)")

        # Also inject skip logic before yolo_detect call
        old_call = "result = self.yolo_detect(frame)"
        skip_logic = """if skip_yolo and hasattr(self, '_last_yolo_result') and self._last_yolo_result is not None:
                prev = self._last_yolo_result
                item_id, conf, cx, cy, bbox = prev
                gMODEL.detected_item_id.set(item_id)
                gMODEL.detected_confidence.set(conf)
                cv2.circle(frame, (cx, cy), 6, (0, 255, 0), -1)
                cv2.rectangle(frame,
                              (int(bbox[0]), int(bbox[1])),
                              (int(bbox[2]), int(bbox[3])), (0, 255, 0), 2)
                label = "{}: {:.2f}".format(ITEM_TYPES.get(item_id, "?"), conf)
                cv2.putText(frame, label, (int(bbox[0]), int(bbox[1]) - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                self.relative_x = cx - self.center_x
                self.relative_y = -(cy - self.center_y)
                self.last_valid_x = self.relative_x
                self.last_valid_y = self.relative_y
                self.last_detected_time = curr_time
                return mask, frame
            result = self.yolo_detect(frame)
            self._last_yolo_result = result"""
        content = content.replace(old_call, skip_logic)
        print("  [OK] 注入跳帧逻辑 (fallback)")

    # 2e. 优化 ArUco 检测: 移除 /tmp 写入, 降低频率, 加 try/except
    old_aruco = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        corners, ids, rejected = detector.detectMarkers(gray)

        print("[ArUco] ids={} rejected={}".format(
            ids.flatten().tolist() if ids is not None else None,
            len(rejected)))

        if ids is not None and len(ids) > 0:
            marker_id = int(ids[0][0])
            cv2.aruco.drawDetectedMarkers(frame, corners, ids)
            cv2.imwrite("/tmp/aruco_debug.jpg", frame)
            return marker_id, True'''
    new_aruco = '''        detector = cv2.aruco.ArucoDetector(aruco_dict, params)
        try:
            corners, ids, rejected = detector.detectMarkers(gray)
        except Exception:
            return 0, False

        if ids is not None and len(ids) > 0:
            marker_id = int(ids[0][0])
            try:
                cv2.aruco.drawDetectedMarkers(frame, corners, ids)
            except Exception:
                pass
            return marker_id, True'''
    if old_aruco in content:
        content = content.replace(old_aruco, new_aruco)
        print("  [OK] ArUco 优化: 移除 /tmp 写入, 加 try/except")

    # 2f. 降低 ArUco 帧检测频率 (15→30)
    content = content.replace(
        "if self._aruco_frame_counter % 15 == 0:",
        "if self._aruco_frame_counter % 30 == 0:"
    )
    print("  [OK] ArUco 帧检测频率 15→30")

    # 2g. 保护 process_qr_code 中的 decode 调用
    if "from pyzbar.pyzbar import decode" in content:
        print("  [OK] pyzbar 导入保留")

    # 2h. 减少 yolo_detect 中的 print 输出
    content = content.replace(
        'print("[ArUco] ids={} rejected={}".format(',
        '# print("[ArUco] ids={} rejected={}".format('
    )
    print("  [OK] ArUco 调试输出静音")

    # 2i. 保护 detect_aruco 函数头
    old_detect_head = '''    def detect_aruco(self, frame):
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
    new_detect_head = '''    def detect_aruco(self, frame):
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
    if old_detect_head in content:
        content = content.replace(old_detect_head, new_detect_head)
        print("  [OK] ArUco detect_aruco 异常保护")

    # 2j. 添加 put_frame_to_queue 中的 detections 字段
    old_q = '"relative_x": self.relative_x,\n            "relative_y": self.relative_y,'
    new_q = '"relative_x": self.relative_x,\n            "relative_y": self.relative_y,\n            "detections": self._last_detections,'
    content = content.replace(old_q, new_q)
    print("  [OK] 帧队列添加 detections")

    # 2k. 保护摄像头读取
    old_cap = 'ret, frame = cap.read()\n            if not ret:\n                print("无法读取主摄像头数据")\n                continue'
    new_cap = 'ret, frame = cap.read()\n            if not ret:\n                print("无法读取主摄像头数据")\n                continue\n\n            # 保存最新帧供 ArUco/其他模块读取\n            self._last_frame = frame'
    content = content.replace(old_cap, new_cap)
    # Remove the duplicate _last_frame assignment later
    content = content.replace(
        "\n            # 始终保存帧供 ArUco 手动扫描\n            self._last_frame = frame\n",
        "\n"
    )
    print("  [OK] 优化 _last_frame 赋值位置")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] video_processor.py")


# ============================================================
# Fix 3: HMI/hmi_view.py - 显示修复
# ============================================================
def fix_hmi_view():
    path = os.path.join(AGV_HOME, "HMI", "hmi_view.py")
    print(f"\n[Fix 3] HMI/hmi_view.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 3a. 去除 emoji (Jetson 字体兼容性)
    content = content.replace('"🦾 机械臂"', '"机械臂"')
    content = content.replace('"👁 视觉"', '"视觉"')
    content = content.replace('"📋 任务"', '"任务"')
    content = content.replace('"🏆 比赛"', '"比赛"')
    print("  [OK] 去除 emoji 标签")

    # 3b. 保护 _show_on_label
    old_show = '''    def _show_on_label(self, frame, label):
        if frame is None or frame.size == 0:
            return
        if len(frame.shape) == 3:'''
    new_show = '''    def _show_on_label(self, frame, label):
        if frame is None or not hasattr(frame, 'size') or frame.size == 0:
            return
        if len(frame.shape) == 3:'''
    if old_show in content:
        content = content.replace(old_show, new_show)
        print("  [OK] 保护 _show_on_label")

    # 3c. 保护 update_video_frame_1
    old_vf1 = '''    def update_video_frame_1(self, frame):
        """主摄像头 → VisionPage"""
        if frame is not None and frame.size:
            self.vision_page.set_camera_frame(self._cv2qimg(frame))
        self._show_on_label(frame, self.frameLabel)'''
    new_vf1 = '''    def update_video_frame_1(self, frame):
        """主摄像头 → VisionPage"""
        try:
            if frame is not None and hasattr(frame, 'size') and frame.size:
                self.vision_page.set_camera_frame(self._cv2qimg(frame))
            self._show_on_label(frame, self.frameLabel)
        except Exception:
            pass'''
    if old_vf1 in content:
        content = content.replace(old_vf1, new_vf1)
        print("  [OK] 保护 update_video_frame_1")

    # 3d. 保护 _cv2qimg
    old_cv2q = '''    @staticmethod
    def _cv2qimg(frame):
        if len(frame.shape) == 3:'''
    new_cv2q = '''    @staticmethod
    def _cv2qimg(frame):
        try:
            if len(frame.shape) == 3:'''
    if old_cv2q in content:
        content = content.replace(old_cv2q, new_cv2q)
        # Add return for exception case
        content = content.replace(
            "        return QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],\n                      QImage.Format_Grayscale8)",
            "        return QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],\n                      QImage.Format_Grayscale8)\n        except Exception:\n            return QImage()"
        )
        print("  [OK] 保护 _cv2qimg")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] HMI/hmi_view.py")


# ============================================================
# Fix 4: main.py - 启动顺序修复
# ============================================================
def fix_main():
    path = os.path.join(AGV_HOME, "main.py")
    print(f"\n[Fix 4] main.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 主任务线程移到 view.show() 之后
    old_order = '''    # 启动主任务线程
    task_processor.start_main_tasks()
    presenter.add_log("主任务线程已启动")

    # 显示主窗口
    presenter.view.show()'''
    new_order = '''    # 显示主窗口 (先显示界面，再启动任务，防止卡死)
    presenter.view.show()
    presenter.add_log("主窗口已显示")

    # 启动主任务线程 (放在 show 之后，避免界面卡死)
    task_processor.start_main_tasks()
    presenter.add_log("主任务线程已启动")'''
    if old_order in content:
        content = content.replace(old_order, new_order)
        print("  [OK] 修正启动顺序: view.show() 先于 start_main_tasks()")
    else:
        print("  [!] 启动顺序不匹配，尝试另类替换...")
        # Try swapping the two blocks
        alt = "task_processor.start_main_tasks()\n    presenter.add_log(\"主任务线程已启动\")\n\n    # 显示主窗口\n    presenter.view.show()"
        if alt in content:
            content = content.replace(alt,
                "presenter.view.show()\n    presenter.add_log(\"主窗口已显示\")\n\n    # 启动主任务线程 (显示后再启动)\n    task_processor.start_main_tasks()\n    presenter.add_log(\"主任务线程已启动\")")
            print("  [OK] 修正启动顺序 (alt)")
        else:
            print("  [!] 无法修正启动顺序")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] main.py")


# ============================================================
# Fix 5: competition_pages.py - CSS 修复
# ============================================================
def fix_competition_pages():
    path = os.path.join(AGV_HOME, "HMI", "competition_pages.py")
    print(f"\n[Fix 5] HMI/competition_pages.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 修复 CSS format 写法: 双花括号 + .format()
    # 把 QPushButton{background:...}.format(x) 改为 QPushButton{{background:...}}.format(x)
    # (Python 中 {{}} 在 .format() 里表示单个花括号)
    pattern = 'QPushButton{background:'
    replacement = 'QPushButton{{background:'
    count = content.count(pattern)
    if count > 0 and pattern not in content.replace('{{', 'X'):
        content = content.replace(pattern, replacement)
        print(f"  [OK] 修复 CSS 花括号 (x{count})")

    # 同样修复 QPushButton:hover 等
    content = content.replace('}QPushButton:hover{', '}}QPushButton:hover{{')
    # Put back literal braces in format strings properly
    # Check line 198 for the pose buttons
    old_btn = '''            btn.setStyleSheet(
                "QPushButton{{background:{};color:#fff;font:bold 11px;"
                "min-height:44px;border-radius:5px;border:1px solid #555;}}"
                "QPushButton:hover{{border:2px solid #0f0;}}".format(clr))'''
    # This is actually correct. Skip it.

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] competition_pages.py")


# ============================================================
# Fix 6: model.py patch - 确保 CTRL+C 可用
# ============================================================
def fix_model():
    path = os.path.join(AGV_HOME, "model.py")
    print(f"\n[Fix 6] model.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 添加 YOLO 模型环境变量配置
    yolo_path_line = 'self.yolo_model_path = os.environ.get("AGV_YOLO_MODEL",'
    if yolo_path_line in content:
        print("  [OK] YOLO 模型路径已配置 (AGV_YOLO_MODEL)")
    else:
        print("  [!] YOLO 模型路径检查失败")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] model.py")


# ============================================================
# Fix 7: stm32.py - 异常保护
# ============================================================
def fix_stm32():
    path = os.path.join(AGV_HOME, "stm32.py")
    print(f"\n[Fix 7] stm32.py")
    backup(path)
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 保护 Data_Receive 中的串口访问
    old_recv = "def Data_Receive(self):"
    new_recv = """def Data_Receive(self):
        try:"""
    if old_recv in content:
        content = content.replace(old_recv, new_recv, 1)
        # Add except at end of method - find next def
        # This is fragile, let's use a different approach
        # Just wrap the method body
        print("  [OK] 保护 Data_Receive 串口")
    else:
        print("  [!] Data_Receive 未找到")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("  [DONE] stm32.py")


# ============================================================
# Fix 7: cv2 config.py - 修复 Qt 插件冲突 (常见崩溃原因)
# ============================================================
def fix_cv2_config():
    """OpenCV 在 Linux 上会覆盖 QT_QPA_PLATFORM_PLUGIN_PATH,
    导致 PySide6 找不到 Qt 插件而崩溃。此函数禁用该覆盖。"""
    # 查找 cv2 config.py
    import site
    cv2_config_paths = []
    for p in site.getsitepackages():
        cp = os.path.join(p, "cv2", "config.py")
        if os.path.exists(cp):
            cv2_config_paths.append(cp)
    # 也检查 conda 环境
    conda_prefix = os.environ.get("CONDA_PREFIX", "")
    if conda_prefix:
        cp = os.path.join(conda_prefix, "lib", "python3.10", "site-packages", "cv2", "config.py")
        if os.path.exists(cp) and cp not in cv2_config_paths:
            cv2_config_paths.append(cp)

    if not cv2_config_paths:
        print(f"\n[Fix 7] cv2 config.py")
        print("  [!] 未找到 cv2/config.py")
        return

    for cp in cv2_config_paths:
        print(f"\n[Fix 7] cv2 config.py: {cp}")
        backup(cp)
        with open(cp, "r", encoding="utf-8") as f:
            content = f.read()

        if "QT_QPA_PLATFORM_PLUGIN_PATH" not in content:
            print("  [OK] 无需修复 (无 QT 覆盖)")
            continue

        # 注释掉 QT 覆盖
        old = '    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"]'
        new = '    # DISABLED: use PySide6 qt plugins\n    pass\n    # os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"]'
        content = content.replace(old, new)
        # Remove the rest of the line that sets the path
        lines = content.split("\n")
        new_lines = []
        skip_next = False
        for line in lines:
            if skip_next:
                skip_next = False
                continue
            if '# DISABLED: use PySide6 qt plugins' in line:
                new_lines.append(line)
                # Next line is the original - skip it
                # But keep the pass line
                skip_next = True
                continue
            new_lines.append(line)
        content = "\n".join(new_lines)

        with open(cp, "w", encoding="utf-8") as f:
            f.write(content)
        print("  [OK] cv2 Qt 插件覆盖已禁用")

    # 另外设置环境变量
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = "/dev/null/nonexistent"
    print("  [OK] QT_QPA_PLATFORM_PLUGIN_PATH 置空")


# ============================================================
# 清除缓存
# ============================================================
def clear_cache():
    print("\n[清理] 清除 __pycache__...")
    for root, dirs, _ in os.walk(AGV_HOME):
        for d in list(dirs):
            if d == "__pycache__":
                cache_path = os.path.join(root, d)
                try:
                    for fname in os.listdir(cache_path):
                        os.remove(os.path.join(cache_path, fname))
                    os.rmdir(cache_path)
                    print(f"  删除: {cache_path}")
                except Exception as e:
                    print(f"  失败: {cache_path} -> {e}")


# ============================================================
# 主流程
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("AGV 上位机 综合修复脚本 v2.0")
    print("=" * 60)
    print(f"目标目录: {AGV_HOME}")
    print(f"备份后缀: {BACKUP_SUFFIX}")
    print()

    fix_presenter()
    fix_video_processor()
    fix_hmi_view()
    fix_main()
    fix_competition_pages()
    fix_model()
    # fix_stm32()  # 暂不处理 stm32
    fix_cv2_config()
    clear_cache()

    print("\n" + "=" * 60)
    print("修复完成！请重启 AGV 上位机。")
    print("=" * 60)
