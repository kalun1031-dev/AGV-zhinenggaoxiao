#!/usr/bin/env python3
"""
视觉处理模块 — 摄像头采集 + YOLO (TRT TCP) + ArUco 检测
"""
import time
import threading
import glob
import os
import json
import tempfile
import cv2
import numpy as np
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = ImageDraw = ImageFont = None

# ── YOLO 物品 → 区域映射 ──────────────────────────────────────
# Robocom v2 9 类: 与 VM detect.py 的标签补偿顺序保持一致。
ROBOCOM_CLASS_CN = {
    0: "电视机", 1: "苹果", 2: "衣服",
    3: "牙刷", 4: "卫生纸", 5: "香蕉",
    6: "空调", 7: "橘子", 8: "冰箱",
}
ROBOCOM_CLASS_GROUP = {
    0: "家电", 1: "水果", 2: "日用品",
    3: "日用品", 4: "日用品", 5: "水果",
    6: "家电", 7: "水果", 8: "家电",
}
GROUP_TO_ZONE = {"家电": "A", "日用品": "B", "水果": "C"}
GROUP_TO_ZONE_NAME = {"家电": "A区", "日用品": "B区", "水果": "C区"}

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]


def _load_cn_font(size=22):
    if ImageFont is None:
        return None
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return None


CN_FONT = _load_cn_font(22)

DETECTION_CACHE_PATH = os.environ.get("AGV_DETECTION_FILE", "/tmp/agv_yolo_latest.json")
DETECTION_STATUS_PATH = os.environ.get("AGV_DETECTION_STATUS", "/tmp/agv_yolo_cache_status.json")


def _atomic_json(path, data):
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=os.path.basename(path) + ".", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except Exception:
            pass


def _normalize_cache_detection(det, width, height):
    box = det.get("b") or det.get("bbox") or []
    if isinstance(box, list) and len(box) >= 4:
        x1, y1, x2, y2 = [int(round(float(v))) for v in box[:4]]
        x1, x2 = max(0, min(width - 1, x1)), max(0, min(width - 1, x2))
        y1, y2 = max(0, min(height - 1, y1)), max(0, min(height - 1, y2))
        box = [x1, y1, x2, y2]
        cx = int(round((x1 + x2) / 2))
        cy = int(round((y1 + y2) / 2))
    else:
        box = []
        cx = int(det.get("x", width // 2))
        cy = int(det.get("y", height // 2))

    try:
        item_id = int(det.get("i", det.get("item_id", -1)))
    except Exception:
        item_id = -1
    name = str(det.get("n") or det.get("name") or det.get("label") or det.get("cn") or "")
    cn = str(det.get("cn") or ROBOCOM_CLASS_CN.get(item_id, name))
    group = str(det.get("g") or det.get("group") or ROBOCOM_CLASS_GROUP.get(item_id, ""))
    return {
        "i": item_id,
        "n": name,
        "name": name,
        "cn": cn,
        "g": group,
        "c": float(det.get("c", det.get("conf", 0.0)) or 0.0),
        "b": box,
        "bbox": box,
        "x": int(det.get("x", cx)),
        "y": int(det.get("y", cy)),
    }


def write_yolo_cache(frame, dets, status="ok", error=""):
    try:
        h, w = frame.shape[:2]
        items = [_normalize_cache_detection(det, w, h) for det in (dets or [])]
        items = sorted(items, key=lambda item: item.get("c", 0.0), reverse=True)
        now_ms = int(time.time() * 1000)
        packet = {
            "ok": not error,
            "ts_ms": now_ms,
            "ts": now_ms / 1000.0,
            "source": "vision.py",
            "status": status,
            "width": w,
            "height": h,
            "count": len(items),
            "detections": items,
            "error": error,
        }
        _atomic_json(DETECTION_CACHE_PATH, packet)
        _atomic_json(DETECTION_STATUS_PATH, packet)
    except Exception:
        pass


def draw_cn_label(frame, text, org, color=(0, 255, 0)):
    if Image is None or ImageDraw is None or CN_FONT is None:
        cv2.putText(frame, text.encode("ascii", "ignore").decode("ascii") or "YOLO",
                    org, cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        return frame

    x, y = org
    x = max(0, int(x))
    y = max(0, int(y))
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = Image.fromarray(rgb)
    draw = ImageDraw.Draw(image)
    bbox = draw.textbbox((x, y), text, font=CN_FONT)
    pad = 4
    bg = (0, 32, 18)
    fg = (color[2], color[1], color[0])
    draw.rectangle((bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad), fill=bg)
    draw.text((x, y), text, font=CN_FONT, fill=fg)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

# ── ArUco 映射 ─────────────────────────────────────────────────
# ArUco ID → 区域 (比赛确认: DICT_5X5_250)
ARUCO_DICT = cv2.aruco.DICT_5X5_250
ARUCO_ID_TO_ZONE = {1: "A", 2: "B", 3: "C", 4: "C"}
ARUCO_ID_TO_NAME = {1: "肉类", 2: "蔬菜", 3: "水果", 4: "饮料"}


class TRTClient:
    """TCP TensorRT YOLO 客户端包装 (基于 trt_client.py)"""

    def __init__(self, host="127.0.0.1", port=9999):
        self.host = host
        self.port = port
        self._sock = None
        self.available = False

    def connect(self):
        import socket
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.settimeout(10)
            self._sock.connect((self.host, self.port))
            self._sock.settimeout(3)
            self.available = True
            return True
        except Exception:
            self.available = False
            return False

    def close(self):
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        self.available = False

    def detect(self, frame):
        """发送帧到 TRT 服务，返回检测结果列表"""
        import struct
        import json

        if not self.available or not self._sock:
            return []

        h, w = frame.shape[:2]
        r = 640.0 / max(h, w)
        nw, nh = int(w * r), int(h * r)
        resized = cv2.resize(frame, (nw, nh))
        dw, dh = (640 - nw) // 2, (640 - nh) // 2
        padded = np.full((640, 640, 3), 114, dtype=np.uint8)
        if dh >= 0 and dw >= 0:
            padded[dh:dh + nh, dw:dw + nw] = resized
        blob = padded.astype(np.float32)[:, :, ::-1] / 255.0
        blob = np.transpose(blob, (2, 0, 1))
        blob = np.expand_dims(blob, axis=0)
        bd = np.ascontiguousarray(blob, dtype=np.float32).tobytes()

        try:
            self._sock.sendall(struct.pack(">III", len(bd), 640, 640) + bd)
            raw = b""
            while len(raw) < 4:
                chunk = self._sock.recv(4 - len(raw))
                if not chunk:
                    return []
                raw += chunk
            dl = struct.unpack(">I", raw)[0]
            data = b""
            while len(data) < dl:
                chunk = self._sock.recv(dl - len(data))
                if not chunk:
                    return []
                data += chunk
            detections = json.loads(data.decode("utf-8"))
            for det in detections:
                box = det.get("b", [])
                if len(box) == 4:
                    x1, y1, x2, y2 = box
                    x1 = (x1 - dw) / r
                    x2 = (x2 - dw) / r
                    y1 = (y1 - dh) / r
                    y2 = (y2 - dh) / r
                    det["b"] = [
                        max(0.0, min(float(w - 1), x1)),
                        max(0.0, min(float(h - 1), y1)),
                        max(0.0, min(float(w - 1), x2)),
                        max(0.0, min(float(h - 1), y2)),
                    ]
            return detections
        except Exception:
            self.available = False
            return []


class VisionProcessor:
    """视觉处理主类: 摄像头 + YOLO + ArUco"""

    def __init__(self, cam_id=0, trt_host="127.0.0.1", trt_port=9999):
        self.cam_id = cam_id
        self.cap = None

        # YOLO
        self.trt = TRTClient(trt_host, trt_port)

        # ArUco
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
        self.aruco_params = cv2.aruco.DetectorParameters()
        self.aruco_detector = cv2.aruco.ArucoDetector(
            self.aruco_dict, self.aruco_params
        )

        # 共享状态 (线程安全)
        self._lock = threading.Lock()
        self._frame = None          # 当前原始帧
        self._yolo_result = None    # best item + "detections": all visible YOLO categories
        self._aruco_result = None   # {"id": int, "zone": str, "name": str}
        self._fps = 0
        self._status = "初始化中..."
        self._running = False
        self._thread = None

    # ── 属性读取 (线程安全) ─────────────────────────────────────

    @property
    def frame(self):
        with self._lock:
            # 返回副本避免竞态
            return self._frame.copy() if self._frame is not None else None

    @property
    def yolo_result(self):
        with self._lock:
            return self._yolo_result

    @property
    def aruco_result(self):
        with self._lock:
            return self._aruco_result

    @property
    def fps(self):
        with self._lock:
            return self._fps

    @property
    def status(self):
        with self._lock:
            return self._status

    # ── 生命周期 ───────────────────────────────────────────────

    def _open_camera(self):
        candidates = []
        for dev in sorted(glob.glob("/dev/video*")):
            candidates.append(dev)
        if isinstance(self.cam_id, int):
            candidates.append(self.cam_id)
        elif self.cam_id not in candidates:
            candidates.append(self.cam_id)

        for cam in candidates:
            cap = cv2.VideoCapture(cam, cv2.CAP_V4L2)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            time.sleep(0.2)
            if cap.isOpened():
                ok, _ = cap.read()
                if ok:
                    self.cam_id = cam
                    return cap
            cap.release()
        return None

    def start(self):
        """启动摄像头和检测线程"""
        # 打开摄像头
        self.cap = self._open_camera()

        if not self.cap or not self.cap.isOpened():
            self._set_status("摄像头打开失败")
            return False

        # 连接 YOLO TRT 服务
        if self.trt.connect():
            self._set_status("YOLO TRT 已连接")
        else:
            self._set_status("摄像头就绪 (YOLO 离线)")

        # 启动处理线程
        self._running = True
        self._thread = threading.Thread(target=self._process_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        self.trt.close()
        if self.cap:
            self.cap.release()

    # ── 内部方法 ───────────────────────────────────────────────

    def _set_status(self, text):
        with self._lock:
            self._status = text

    def _process_loop(self):
        """主循环: 采集 → YOLO → ArUco"""
        fc = 0
        fps_count = 0
        fps_timer = time.time()
        last_trt_retry = 0

        while self._running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.01)
                continue

            fc += 1
            fps_count += 1

            # FPS 统计 (每秒)
            now = time.time()
            if now - fps_timer >= 1.0:
                with self._lock:
                    self._fps = int(fps_count / (now - fps_timer))
                fps_count = 0
                fps_timer = now

            # 保存当前帧
            with self._lock:
                self._frame = frame.copy()

            # ── YOLO 检测 (每 5 帧) ────────────────────────────
            if fc % 5 == 0:
                dets = self.trt.detect(frame)
                if self.trt.available:
                    write_yolo_cache(frame, dets, "ok")
                else:
                    write_yolo_cache(frame, [], "trt_offline", "TRT offline")
                if dets:
                    by_class = {}
                    for det in sorted(dets, key=lambda d: d.get("c", 0), reverse=True):
                        try:
                            item_id = int(det.get("i", -1))
                        except Exception:
                            item_id = -1
                        if item_id < 0 or item_id in by_class:
                            continue
                        conf = float(det.get("c", 0))
                        item_name = det.get("cn") or ROBOCOM_CLASS_CN.get(item_id, "?")
                        group = det.get("g") or ROBOCOM_CLASS_GROUP.get(item_id, "?")
                        by_class[item_id] = {
                            "item_id": item_id,
                            "item_name": item_name,
                            "raw_name": det.get("n", ""),
                            "group": group,
                            "zone": GROUP_TO_ZONE.get(group, "?"),
                            "zone_name": GROUP_TO_ZONE_NAME.get(group, "?"),
                            "conf": conf,
                            "bbox": det.get("b", []),
                        }

                    detections = list(by_class.values())
                    if detections:
                        best = detections[0]
                        with self._lock:
                            self._yolo_result = dict(best, detections=detections)
                elif self.trt.available:
                    with self._lock:
                        self._yolo_result = None

            # ── TRT 重连 (每 10 秒) ────────────────────────────
            if not self.trt.available and now - last_trt_retry > 10:
                if self.trt.connect():
                    self._set_status("YOLO TRT 已重连")
                last_trt_retry = now

            # ── ArUco 检测 (每 10 帧) ──────────────────────────
            if fc % 10 == 0:
                try:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    corners, ids, _ = self.aruco_detector.detectMarkers(gray)
                    if ids is not None and len(ids) > 0:
                        mid = int(ids[0][0])
                        with self._lock:
                            self._aruco_result = {
                                "id": mid,
                                "zone": ARUCO_ID_TO_ZONE.get(mid, "?"),
                                "name": ARUCO_ID_TO_NAME.get(mid, "?"),
                            }
                except Exception:
                    pass

    def draw_debug_frame(self):
        """在帧上绘制检测结果 (用于 GUI 显示)"""
        frame = self.frame
        if frame is None:
            return None

        result = frame.copy()

        # YOLO 结果
        yolo = self.yolo_result
        if yolo:
            detections = yolo.get("detections") or [yolo]
            palette = [
                (0, 255, 0), (255, 160, 0), (0, 220, 255), (255, 80, 180),
                (120, 220, 80), (255, 255, 0), (120, 120, 255), (0, 180, 180),
            ]
            for idx, det in enumerate(detections):
                bbox = det.get("bbox", [])
                if len(bbox) == 4:
                    x1, y1, x2, y2 = [int(v) for v in bbox]
                    color = palette[idx % len(palette)]
                    cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
                    label = f"{det['item_name']} id={det.get('item_id', '?')} {det['conf']:.0%}"
                    result = draw_cn_label(result, label, (x1, max(6, y1 - 30)), color)

        # ArUco 结果
        aruco = self.aruco_result
        if aruco:
            text = f"ArUco ID{aruco['id']}: {aruco['name']} -> {aruco['zone']}区"
            result = draw_cn_label(result, text, (10, 52), (0, 255, 255))

        # FPS
        cv2.putText(result, f"FPS: {self.fps}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        result = draw_cn_label(result, self.status, (10, result.shape[0] - 34), (200, 200, 200))

        return result
