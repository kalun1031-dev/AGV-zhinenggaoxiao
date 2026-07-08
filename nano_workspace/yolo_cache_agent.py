#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Write the latest TensorRT YOLO detections to a small JSON cache.

The voice bridge and follow mode read this cache instead of opening their own
camera or asking the web UI for state. It keeps every visible detection returned
by the TRT server, so lower-confidence objects are not hidden by the best item.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


AGV_DIR = Path(os.environ.get("AGV_DIR", str(Path.home() / "agv_\u4e0a\u4f4d\u673a")))
UPPER_DIR = AGV_DIR / "\u4e0a\u4f4d\u673a"
sys.path.insert(0, str(AGV_DIR))
sys.path.insert(0, str(UPPER_DIR))

import cv2  # type: ignore  # noqa: E402
from vision import TRTClient  # type: ignore  # noqa: E402


CACHE_PATH = Path(os.environ.get("AGV_DETECTION_FILE", "/tmp/agv_yolo_latest.json"))
STATUS_PATH = Path(os.environ.get("AGV_DETECTION_STATUS", "/tmp/agv_yolo_cache_status.json"))
TRT_HOST = os.environ.get("YOLO_TRT_HOST", "127.0.0.1")
TRT_PORT = int(os.environ.get("YOLO_TRT_PORT", "9999"))
DETECT_EVERY = max(1, int(os.environ.get("AGV_DETECT_EVERY", "5")))
REOPEN_CAMERA_AFTER = int(os.environ.get("AGV_CAMERA_REOPEN_FRAMES", "25"))


def _atomic_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, str(path))
    finally:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except Exception:
            pass


def _camera_candidates() -> list[Any]:
    configured = os.environ.get("AGV_CAMERA", "")
    candidates: list[Any] = []
    if configured:
        candidates.append(int(configured) if configured.isdigit() else configured)
    for dev in sorted(Path("/dev").glob("video*")):
        candidates.append(str(dev))
    candidates.append(0)

    deduped: list[Any] = []
    seen: set[str] = set()
    for item in candidates:
        key = str(item)
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped


def _open_camera():
    for cam in _camera_candidates():
        cap = cv2.VideoCapture(cam, cv2.CAP_V4L2)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        time.sleep(0.2)
        ok, frame = cap.read() if cap.isOpened() else (False, None)
        if ok and frame is not None:
            return cap, cam
        cap.release()
    return None, None


def _normalize_detection(det: dict[str, Any], width: int, height: int) -> dict[str, Any]:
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

    name = str(det.get("n") or det.get("name") or det.get("label") or det.get("cn") or "")
    cn = str(det.get("cn") or name)
    return {
        "i": int(det.get("i", det.get("item_id", -1)) or -1),
        "n": name,
        "name": name,
        "cn": cn,
        "g": str(det.get("g") or det.get("group") or ""),
        "c": float(det.get("c", det.get("conf", 0.0)) or 0.0),
        "b": box,
        "bbox": box,
        "x": int(det.get("x", cx)),
        "y": int(det.get("y", cy)),
    }


def _write_packet(status: str, camera: Any, width: int = 0, height: int = 0,
                  detections: list[dict[str, Any]] | None = None,
                  error: str = "") -> None:
    now_ms = int(time.time() * 1000)
    items = sorted(detections or [], key=lambda item: item.get("c", 0.0), reverse=True)
    packet = {
        "ok": not error,
        "ts_ms": now_ms,
        "ts": now_ms / 1000.0,
        "source": "trt_yolo_server",
        "status": status,
        "camera": str(camera or ""),
        "width": width,
        "height": height,
        "count": len(items),
        "detections": items,
        "error": error,
    }
    _atomic_json(CACHE_PATH, packet)
    _atomic_json(STATUS_PATH, packet)


def main() -> int:
    trt = TRTClient(TRT_HOST, TRT_PORT)
    cap = None
    camera = None
    frame_id = 0
    bad_reads = 0

    while True:
        if cap is None:
            cap, camera = _open_camera()
            if cap is None:
                _write_packet("camera_offline", camera, error="camera open failed")
                time.sleep(1.5)
                continue
            _write_packet("camera_online", camera)

        if not trt.available and not trt.connect():
            _write_packet("trt_offline", camera, error="TRT TCP server not connected")
            time.sleep(1.0)
            continue

        ok, frame = cap.read()
        if not ok or frame is None:
            bad_reads += 1
            if bad_reads >= REOPEN_CAMERA_AFTER:
                try:
                    cap.release()
                except Exception:
                    pass
                cap = None
                bad_reads = 0
            time.sleep(0.05)
            continue
        bad_reads = 0
        frame_id += 1
        if frame_id % DETECT_EVERY:
            continue

        height, width = frame.shape[:2]
        detections = []
        try:
            raw = trt.detect(frame)
            detections = [_normalize_detection(item, width, height) for item in raw]
            _write_packet("ok", camera, width, height, detections)
        except Exception as exc:
            trt.close()
            _write_packet("detect_error", camera, width, height, detections, str(exc))
            time.sleep(0.5)


if __name__ == "__main__":
    raise SystemExit(main())
