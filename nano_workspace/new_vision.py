#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vision pipeline for the AGV console.

Responsibilities:
  - Find and open the first usable V4L2 camera.
  - Keep the latest camera frame available for the UI.
  - Run YOLO through the local TensorRT TCP service.
  - Run ArUco detection on the same frame stream.
"""
import glob
import json
import socket
import struct
import threading
import time

import cv2
import numpy as np


ROBOCOM_CLASSES = [
    "tv", "ac", "fridge", "tissue", "clothes",
    "toothbrush", "banana", "apple", "orange",
]
ROBOCOM_CLASS_CN = {
    0: "电视机", 1: "空调", 2: "冰箱",
    3: "卫生纸", 4: "衣服", 5: "牙刷",
    6: "香蕉", 7: "苹果", 8: "橘子",
}
ROBOCOM_CLASS_GROUP = {
    0: "家电", 1: "家电", 2: "家电",
    3: "日用品", 4: "日用品", 5: "日用品",
    6: "水果", 7: "水果", 8: "水果",
}
ROBOCOM_GROUP_TO_ZONE = {"家电": "A", "日用品": "B", "水果": "C"}

ARUCO_DICT = cv2.aruco.DICT_5X5_250
ARUCO_ID_TO_ZONE = {1: "A", 2: "B", 3: "C", 4: "C"}
ARUCO_ID_TO_NAME = {1: "家电", 2: "日用品", 3: "水果", 4: "水果"}


class TRTClient:
    """Single-connection client for trt_yolo_server.py."""

    def __init__(self, host="127.0.0.1", port=9999):
        self.host = host
        self.port = port
        self._sock = None
        self._lock = threading.Lock()
        self.available = False

    def connect(self):
        with self._lock:
            self.close()
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(8)
                sock.connect((self.host, self.port))
                sock.settimeout(5)
                self._sock = sock
                self.available = True
                return True
            except Exception:
                self._sock = None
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

    @staticmethod
    def _make_blob(frame):
        h, w = frame.shape[:2]
        scale = 640.0 / max(h, w)
        nw, nh = int(w * scale), int(h * scale)
        resized = cv2.resize(frame, (nw, nh))
        dw, dh = (640 - nw) // 2, (640 - nh) // 2
        padded = np.full((640, 640, 3), 114, dtype=np.uint8)
        padded[dh:dh + nh, dw:dw + nw] = resized
        blob = padded.astype(np.float32)[:, :, ::-1] / 255.0
        blob = np.transpose(blob, (2, 0, 1))[None]
        return np.ascontiguousarray(blob, dtype=np.float32).tobytes(), w, h

    def detect(self, frame):
        if frame is None:
            return []
        with self._lock:
            if not self.available or not self._sock:
                return []
            try:
                blob, w, h = self._make_blob(frame)
                self._sock.sendall(struct.pack(">III", len(blob), w, h) + blob)
                raw = b""
                while len(raw) < 4:
                    chunk = self._sock.recv(4 - len(raw))
                    if not chunk:
                        self.available = False
                        return []
                    raw += chunk
                size = struct.unpack(">I", raw)[0]
                data = b""
                while len(data) < size:
                    chunk = self._sock.recv(size - len(data))
                    if not chunk:
                        self.available = False
                        return []
                    data += chunk
                return json.loads(data.decode("utf-8"))
            except Exception:
                self.available = False
                try:
                    self._sock.close()
                except Exception:
                    pass
                self._sock = None
                return []


class VisionProcessor:
    """Camera, YOLO and ArUco worker used by the PySide UI."""

    def __init__(self, cam_id=0, trt_host="127.0.0.1", trt_port=9999):
        self.cam_id = cam_id
        self.cap = None
        self.trt = TRTClient(trt_host, trt_port)

        self.aruco_dict = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
        self.aruco_params = cv2.aruco.DetectorParameters()
        self.aruco_detector = cv2.aruco.ArucoDetector(
            self.aruco_dict, self.aruco_params
        )

        self._lock = threading.Lock()
        self._frame = None
        self._yolo_result = None
        self._detections = []
        self._aruco_result = None
        self._fps = 0
        self._status = "初始化中"
        self._running = False
        self._thread = None

    @property
    def frame(self):
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    @property
    def yolo_result(self):
        with self._lock:
            return dict(self._yolo_result) if self._yolo_result else None

    @property
    def detections(self):
        with self._lock:
            return [dict(d) for d in self._detections]

    @property
    def aruco_result(self):
        with self._lock:
            return dict(self._aruco_result) if self._aruco_result else None

    @property
    def fps(self):
        with self._lock:
            return self._fps

    @property
    def status(self):
        with self._lock:
            return self._status

    def _set_status(self, text):
        with self._lock:
            self._status = text

    def _camera_candidates(self):
        candidates = []

        def add(value):
            if value not in candidates:
                candidates.append(value)

        add(self.cam_id)
        for path in sorted(glob.glob("/dev/video*")):
            add(path)
        for idx in range(6):
            add(idx)
        return candidates

    def _open_camera(self):
        for cam in self._camera_candidates():
            cap = cv2.VideoCapture(cam, cv2.CAP_V4L2)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            time.sleep(0.2)
            if not cap.isOpened():
                cap.release()
                continue
            for _ in range(8):
                ok, frame = cap.read()
                if ok and frame is not None:
                    self.cam_id = cam
                    return cap
                time.sleep(0.08)
            cap.release()
        return None

    def start(self):
        if self._running:
            return True

        self.cap = self._open_camera()
        if self.cap is None:
            self._set_status("摄像头打开失败: 未找到可读 /dev/video*")
            return False

        if self.trt.connect():
            self._set_status("摄像头 {} / YOLO TRT 已连接".format(self.cam_id))
        else:
            self._set_status("摄像头 {} / YOLO TRT 离线".format(self.cam_id))

        self._running = True
        self._thread = threading.Thread(target=self._process_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None
        self.trt.close()
        if self.cap:
            self.cap.release()
            self.cap = None

    def detect_current_frame(self):
        frame = self.frame
        if frame is None:
            return []
        if not self.trt.available and not self.trt.connect():
            return []
        detections = self.trt.detect(frame)
        self._apply_detections(detections)
        return detections

    def _normalize_detection(self, det):
        cid = int(det.get("i", -1))
        conf = float(det.get("c", 0.0))
        group = det.get("g") or ROBOCOM_CLASS_GROUP.get(cid, "")
        zone = ROBOCOM_GROUP_TO_ZONE.get(group, "?")
        return {
            "item_id": cid,
            "item_name": det.get("cn") or ROBOCOM_CLASS_CN.get(cid, det.get("n", "?")),
            "class_name": det.get("n") or (ROBOCOM_CLASSES[cid] if 0 <= cid < len(ROBOCOM_CLASSES) else "?"),
            "zone": zone,
            "zone_name": group or "?",
            "conf": conf,
            "bbox": det.get("b", []),
            "x": det.get("x", 0),
            "y": det.get("y", 0),
        }

    def _apply_detections(self, detections):
        detections = detections or []
        best = None
        if detections:
            best_raw = max(detections, key=lambda d: d.get("c", 0))
            best = self._normalize_detection(best_raw)
        with self._lock:
            self._detections = detections
            self._yolo_result = best

    def _process_loop(self):
        frame_count = 0
        fps_count = 0
        fps_timer = time.time()
        last_trt_retry = 0

        while self._running and self.cap:
            ok, frame = self.cap.read()
            if not ok or frame is None:
                time.sleep(0.02)
                continue

            frame_count += 1
            fps_count += 1
            now = time.time()

            if now - fps_timer >= 1.0:
                with self._lock:
                    self._fps = int(fps_count / (now - fps_timer))
                fps_count = 0
                fps_timer = now

            with self._lock:
                self._frame = frame.copy()

            if frame_count % 5 == 0:
                if not self.trt.available and now - last_trt_retry > 5:
                    if self.trt.connect():
                        self._set_status("摄像头 {} / YOLO TRT 已重连".format(self.cam_id))
                    last_trt_retry = now
                if self.trt.available:
                    self._apply_detections(self.trt.detect(frame))

            if frame_count % 10 == 0:
                self._detect_aruco(frame)

    def _detect_aruco(self, frame):
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            corners, ids, _ = self.aruco_detector.detectMarkers(gray)
            if ids is None or len(ids) == 0:
                return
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
        frame = self.frame
        if frame is None:
            return None

        result = frame.copy()
        yolo = self.yolo_result
        if yolo:
            bbox = yolo.get("bbox", [])
            if len(bbox) == 4:
                x1, y1, x2, y2 = [int(v) for v in bbox]
                cv2.rectangle(result, (x1, y1), (x2, y2), (0, 220, 80), 2)
                label = "{} {:.0%}".format(yolo["item_name"], yolo["conf"])
                cv2.putText(result, label, (max(x1, 4), max(y1 - 8, 18)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 80), 2)

        aruco = self.aruco_result
        if aruco:
            text = "ArUco ID{} -> {} zone".format(aruco["id"], aruco["zone"])
            cv2.putText(result, text, (10, 58),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 220, 255), 2)

        cv2.putText(result, "FPS: {}".format(self.fps), (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        return result
