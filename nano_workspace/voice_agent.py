#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Voice module bridge for the AGV Jetson Nano.

The CI1302 voice module is a USB serial device at 115200 baud. This process
listens for AA 55 frames from the module and translates known command IDs into
the existing nano_agent HTTP wheel-control API.
"""

from __future__ import annotations

import glob
import json
import os
import threading
import time
from pathlib import Path
from typing import Any
from urllib import request


NANO_API = os.environ.get("AGV_NANO_API", "http://127.0.0.1:9090").rstrip("/")
VOICE_PORT = os.environ.get("AGV_VOICE_PORT", "")
VOICE_BAUD = int(os.environ.get("AGV_VOICE_BAUD", "115200"))
STM32_PORT = os.environ.get("AGV_SERIAL", os.environ.get("AGV_STM32_PORT", ""))
STATUS_PATH = Path(os.environ.get("AGV_VOICE_STATUS", "/tmp/agv_voice_status.json"))
DEFAULT_POSE_DIR = next(
    (path / "poses" for path in Path.home().glob("agv_*") if (path / "poses").exists()),
    Path.home() / "agv_poses_missing",
)
POSE_DIR = Path(os.environ.get("AGV_POSE_DIR", str(DEFAULT_POSE_DIR)))
DETECTION_FILES = [
    Path(os.environ.get("AGV_DETECTION_FILE", "/tmp/agv_yolo_latest.json")),
    Path("/tmp/yolo_latest.json"),
    Path("/tmp/agv_detect_latest.json"),
]

INIT_FRAME = bytes([0xAA, 0x55, 0xFF, 0x67, 0xFB])

# CI1302 table:
#   AA 55 00 04 FB = forward, AA 55 00 05 FB = back,
#   AA 55 00 06/07 FB = turn left/right,
#   AA 55 00 08/09 FB = spin left/right.
VOICE_COMMANDS: dict[int, tuple[str, str]] = {
    1: ("car_stop", "stop"),
    2: ("parking_stop", "stop"),
    3: ("car_sleep", "stop"),
    4: ("forward", "forward"),
    5: ("back", "back"),
    6: ("turn_left", "rotate_left"),
    7: ("turn_right", "rotate_right"),
    8: ("spin_left", "rotate_left"),
    9: ("spin_right", "rotate_right"),
    0x0A: ("light_off", "light_off"),
    0x0B: ("red_light", "red_light"),
    0x0C: ("green_light", "green_light"),
    0x0D: ("blue_light", "blue_light"),
    0x0E: ("yellow_light", "yellow_light"),
    0x20: ("arm_home", "arm_home"),
    0x21: ("return_home", "arm_home"),
    0x27: ("arm_up", "arm_up"),
    0x28: ("arm_down", "arm_down"),
    0x29: ("arm_left", "arm_left"),
    0x2A: ("arm_right", "arm_right"),
    0x2B: ("grip_close", "grip_close"),
    0x2C: ("grip_open", "grip_open"),
    0x3A: ("strafe_left", "left"),
    0x3B: ("strafe_right", "right"),
    0x1B: ("follow_start", "follow_start"),
    0x1C: ("standby", "standby"),
    0x40: ("take_to_me", "run_pose:zhuqu.json"),
    0x41: ("grab_sequence", "run_pose:zhuaqu.json"),
    0x43: ("teach_start", "teach_start"),
    0x44: ("teach_record", "teach_record"),
    0x45: ("teach_save", "teach_save"),
    0x46: ("teach_run", "teach_run"),
    0x47: ("teach_pause", "teach_pause"),
    0x48: ("teach_continue", "teach_continue"),
    0x49: ("teach_next", "teach_next"),
    0x4A: ("teach_delete", "teach_delete"),
    0x4B: ("recognition_on", "recognition_on"),
    0x4C: ("recognition_off", "recognition_off"),
    0x4D: ("detect_report", "detect_report"),
    0x55: ("look_around", "look_around"),
}

WHEEL_SPEED = int(os.environ.get("AGV_VOICE_WHEEL_SPEED", "360"))
ROTATE_SPEED = int(os.environ.get("AGV_VOICE_ROTATE_SPEED", "520"))
MOVE_MS = int(os.environ.get("AGV_VOICE_MOVE_MS", "650"))
ROTATE_MS = int(os.environ.get("AGV_VOICE_ROTATE_MS", "850"))
DETECTION_MAX_AGE_MS = int(os.environ.get("AGV_DETECTION_MAX_AGE_MS", "1800"))
FOLLOW_LOST_STOP_MS = int(os.environ.get("AGV_FOLLOW_LOST_STOP_MS", "1200"))
PERSON_NAMES = {"person", "\u4eba"}
FOLLOW_CENTER_X = float(os.environ.get("AGV_FOLLOW_CENTER_X", "320"))
FOLLOW_DEADBAND_X = float(os.environ.get("AGV_FOLLOW_DEADBAND_X", "35"))
FOLLOW_J4_MIN_STEP = int(os.environ.get("AGV_FOLLOW_J4_MIN_STEP", "180"))
FOLLOW_J4_MAX_STEP = int(os.environ.get("AGV_FOLLOW_J4_MAX_STEP", "820"))
FOLLOW_J4_KP = float(os.environ.get("AGV_FOLLOW_J4_KP", "2.25"))
FOLLOW_LOOP_SLEEP = float(os.environ.get("AGV_FOLLOW_LOOP_SLEEP", "0.16"))
FOLLOW_DISTANCE_PAN_LIMIT = float(os.environ.get("AGV_FOLLOW_DISTANCE_PAN_LIMIT", "55"))
FOLLOW_LOST_SWEEP_STEP = int(os.environ.get("AGV_FOLLOW_LOST_SWEEP_STEP", "260"))
FOLLOW_LOST_SWEEP_MS = int(os.environ.get("AGV_FOLLOW_LOST_SWEEP_MS", "850"))
FOLLOW_PAN_SIGN = -1 if int(os.environ.get("AGV_FOLLOW_PAN_SIGN", "-1")) < 0 else 1
FOLLOW_FAR_BBOX_H = float(os.environ.get("AGV_FOLLOW_FAR_BBOX_H", "155"))
FOLLOW_NEAR_BBOX_H = float(os.environ.get("AGV_FOLLOW_NEAR_BBOX_H", "225"))
BROADCAST_MODE = int(os.environ.get("AGV_OBJECT_BROADCAST_MODE", "FF"), 16)
NO_OBJECT_BROADCAST_ID = int(os.environ.get("AGV_NO_OBJECT_BROADCAST_ID", "80"), 16)
MAX_OBJECT_BROADCASTS = int(os.environ.get("AGV_MAX_OBJECT_BROADCASTS", "5"))
RECOGNITION_LOOP_SLEEP = float(os.environ.get("AGV_RECOGNITION_LOOP_SLEEP", "0.5"))
RECOGNITION_BROADCAST_COOLDOWN_MS = int(os.environ.get("AGV_RECOGNITION_BROADCAST_COOLDOWN_MS", "3500"))
RECOGNITION_EMPTY_COOLDOWN_MS = int(os.environ.get("AGV_RECOGNITION_EMPTY_COOLDOWN_MS", "6000"))
OBJECT_NAME_TO_ID = {
    "bicycle": 1, "car": 2, "motorcycle": 3, "airplane": 4, "bus": 5,
    "train": 6, "truck": 7, "boat": 8, "traffic light": 9, "fire hydrant": 10,
    "stop sign": 11, "parking meter": 12, "bench": 13, "bird": 14, "cat": 15,
    "dog": 16, "horse": 17, "sheep": 18, "cow": 19, "elephant": 20,
    "bear": 21, "zebra": 22, "giraffe": 23, "backpack": 24, "umbrella": 25,
    "handbag": 26, "tie": 27, "suitcase": 28, "frisbee": 29, "skis": 30,
    "snowboard": 31, "sports ball": 32, "kite": 33, "baseball bat": 34,
    "baseball glove": 35, "skateboard": 36, "surfboard": 37, "tennis racket": 38,
    "bottle": 39, "wine glass": 40, "cup": 41, "fork": 42, "knife": 43,
    "spoon": 44, "bowl": 45, "banana": 46, "apple": 47, "sandwich": 48,
    "orange": 49, "broccoli": 50, "carrot": 51, "hot dog": 52, "pizza": 53,
    "donut": 54, "cake": 55, "chair": 56, "couch": 57, "potted plant": 58,
    "bed": 59, "dining table": 60, "toilet": 61, "tv": 62, "laptop": 63,
    "mouse": 64, "remote": 65, "keyboard": 66, "cell phone": 67, "microwave": 68,
    "oven": 69, "toaster": 70, "sink": 71, "refrigerator": 72, "book": 73,
    "clock": 74, "vase": 75, "scissors": 76, "teddy bear": 77, "hair drier": 78,
    "toothbrush": 79,
}


class VoiceAgent:
    def __init__(self) -> None:
        self.ser = None
        self.port = ""
        self.error = ""
        self.buffer = bytearray()
        self.heard = 0
        self.last_id: int | None = None
        self.last_name = ""
        self.last_action = ""
        self.last_result: dict[str, Any] = {"ok": True}
        self.last_at = 0
        self.raw_frames = 0
        self.last_raw = ""
        self.motion_lock = threading.Lock()
        self.follow_enabled = False
        self.recognition_enabled = False
        self.recognition_thread: threading.Thread | None = None
        self.recognition_lock = threading.Lock()
        self.last_recognition_broadcast_at = 0
        self.last_recognition_signature = ""
        self.last_recognition_note = ""
        self.broadcast_count = 0
        self.last_broadcast_frame = ""
        self.last_broadcast_at = 0
        self.teach_steps: list[dict[str, Any]] = []
        self.teach_running = False
        self.teach_paused = False
        self.teach_index = 0
        self.follow_thread: threading.Thread | None = None
        self.last_detection_count = 0
        self.last_seen_person_at = 0
        self.last_follow_note = ""
        self.follow_pan_sign = FOLLOW_PAN_SIGN
        self.last_pan_error = 0.0
        self.last_pan_command = 0
        self.last_pan_direction = 0
        self.lost_sweep_dir = 1
        self.last_lost_sweep_at = 0
        self.last_person_x = 0.0
        self.last_person_h = 0.0

    def status(self, online: bool | None = None) -> dict[str, Any]:
        return {
            "online": bool(self.ser and getattr(self.ser, "is_open", False)) if online is None else online,
            "port": self.port,
            "baud": VOICE_BAUD,
            "enabled": True,
            "heard": self.heard,
            "last_id": self.last_id,
            "last_name": self.last_name,
            "last_action": self.last_action,
            "last_action_at": self.last_at,
            "raw_frames": self.raw_frames,
            "last_raw": self.last_raw,
            "last_result": self.last_result,
            "follow_enabled": self.follow_enabled,
            "recognition_enabled": self.recognition_enabled,
            "recognition_loop_alive": bool(self.recognition_thread and self.recognition_thread.is_alive()),
            "last_recognition_broadcast_at": self.last_recognition_broadcast_at,
            "last_recognition_signature": self.last_recognition_signature,
            "last_recognition_note": self.last_recognition_note,
            "recognition_broadcast_mode": f"{BROADCAST_MODE:02X}",
            "broadcast_count": self.broadcast_count,
            "last_broadcast_frame": self.last_broadcast_frame,
            "last_broadcast_at": self.last_broadcast_at,
            "recognition_loop_sleep": RECOGNITION_LOOP_SLEEP,
            "recognition_broadcast_cooldown_ms": RECOGNITION_BROADCAST_COOLDOWN_MS,
            "teach_steps": len(self.teach_steps),
            "teach_running": self.teach_running,
            "teach_paused": self.teach_paused,
            "teach_index": self.teach_index,
            "last_detection_count": self.last_detection_count,
            "last_seen_person_at": self.last_seen_person_at,
            "last_follow_note": self.last_follow_note,
            "follow_pan_sign": self.follow_pan_sign,
            "last_pan_error": self.last_pan_error,
            "last_pan_command": self.last_pan_command,
            "last_pan_direction": self.last_pan_direction,
            "lost_sweep_dir": self.lost_sweep_dir,
            "last_person_x": self.last_person_x,
            "last_person_h": self.last_person_h,
            "follow_deadband_x": FOLLOW_DEADBAND_X,
            "follow_j4_min_step": FOLLOW_J4_MIN_STEP,
            "follow_j4_max_step": FOLLOW_J4_MAX_STEP,
            "follow_j4_kp": FOLLOW_J4_KP,
            "follow_loop_sleep": FOLLOW_LOOP_SLEEP,
            "follow_distance_pan_limit": FOLLOW_DISTANCE_PAN_LIMIT,
            "follow_lost_sweep_step": FOLLOW_LOST_SWEEP_STEP,
            "follow_lost_sweep_ms": FOLLOW_LOST_SWEEP_MS,
            "error": self.error,
            "api": NANO_API,
        }

    def write_status(self, online: bool | None = None) -> None:
        try:
            STATUS_PATH.write_text(json.dumps(self.status(online), ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def candidate_ports(self) -> list[str]:
        if VOICE_PORT:
            return [VOICE_PORT]
        ports: list[str] = []
        for pattern in ("/dev/serial/by-id/*", "/dev/ttyACM*", "/dev/ttyUSB*"):
            ports.extend(glob.glob(pattern))
        clean: list[str] = []
        seen: set[str] = set()
        for port in ports:
            resolved = str(Path(port).resolve()) if port.startswith("/dev/serial/by-id/") else port
            if STM32_PORT and (port == STM32_PORT or resolved == STM32_PORT):
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            clean.append(port)
        return clean

    def connect(self) -> bool:
        try:
            import serial  # type: ignore
        except Exception as exc:
            self.error = f"pyserial not installed: {exc}"
            self.write_status(False)
            return False

        for port in self.candidate_ports():
            try:
                ser = serial.Serial(port, VOICE_BAUD, timeout=0.08)
                ser.dtr = True
                ser.rts = True
                time.sleep(0.2)
                ser.write(INIT_FRAME)
                ser.flush()
                self.ser = ser
                self.port = port
                self.error = ""
                self.write_status(True)
                return True
            except Exception as exc:
                self.error = f"{port}: {exc}"
        if not self.error:
            self.error = "no voice serial port found; set AGV_VOICE_PORT=/dev/ttyUSBx"
        self.write_status(False)
        return False

    def api_post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{NANO_API}{path}",
            data=data,
            headers={"Content-Type": "application/json", "Connection": "close"},
            method="POST",
        )
        with request.urlopen(req, timeout=0.8) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))

    def api_get(self, path: str, timeout: float = 0.8) -> dict[str, Any]:
        req = request.Request(
            f"{NANO_API}{path}",
            headers={"Accept": "application/json", "Connection": "close"},
            method="GET",
        )
        with request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))

    def broadcast(self, cmd_id: int) -> None:
        self.broadcast_frame(0xFF, cmd_id)

    def broadcast_frame(self, mode: int, cmd_id: int) -> None:
        frame = bytes([0xAA, 0x55, mode & 0xFF, cmd_id & 0xFF, 0xFB])
        self.last_broadcast_frame = frame.hex(" ")
        self.last_broadcast_at = int(time.time() * 1000)
        if not self.ser or not getattr(self.ser, "is_open", False):
            return
        try:
            self.ser.write(frame)
            self.ser.flush()
            self.broadcast_count += 1
        except Exception:
            pass

    def wheel(self, motor: int, direction: int, speed: int) -> dict[str, Any]:
        return self.api_post("/api/wheel/jog", {"motor": motor, "direction": direction, "speed": speed})

    def stop(self) -> dict[str, Any]:
        return self.api_post("/api/wheel/stop", {})

    def arm_home(self) -> dict[str, Any]:
        return self.api_post("/api/arm/home", {})

    def light(self, state: int) -> dict[str, Any]:
        return self.api_post("/api/light", {"state": int(state)})

    def arm_jog(self, axis: str, delta: int) -> dict[str, Any]:
        joint_map = {"j1": 1, "j2": 2, "j3": 3, "j4": 4}
        joint = joint_map.get(axis, 1)
        return self.api_post("/api/arm/jog_rel", {"joint": joint, "direction": 1 if delta >= 0 else -1, "steps": abs(int(delta))})

    def servo(self, addr: int, angle: int) -> dict[str, Any]:
        return self.api_post("/api/servo", {"addr": addr, "angle": angle})

    def run_pose_file(self, filename: str) -> dict[str, Any]:
        path = POSE_DIR / filename
        if not path.exists() and filename == "zhuaqu.json":
            path = POSE_DIR / "zhuqu.json"
        if not path.exists():
            return {"ok": False, "error": f"pose file not found: {filename}"}
        steps = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(steps, dict):
            steps = steps.get("steps", [])
        if not isinstance(steps, list):
            return {"ok": False, "error": f"invalid pose file: {filename}"}
        results = []
        for step in steps:
            if not isinstance(step, dict):
                continue
            command_type = str(step.get("commandType", "joints"))
            if command_type == "xyz" and isinstance(step.get("xyz"), dict):
                xyz = step["xyz"]
                results.append(self.api_post("/api/arm/movetoxyz", {
                    "x": xyz.get("x", 0),
                    "y": xyz.get("y", 175),
                    "z": xyz.get("z", 199),
                }))
            elif isinstance(step.get("joints"), list):
                results.append(self.api_post("/api/arm/movej", {"joints": step["joints"]}))
            servo = step.get("servo")
            if isinstance(servo, dict):
                for key, angle in servo.items():
                    try:
                        results.append(self.servo(int(key), int(float(angle))))
                    except Exception as exc:
                        results.append({"ok": False, "error": str(exc), "servo": key})
            elif step.get("gripper") is not None:
                results.append(self.servo(1, int(float(step["gripper"]))))
            time.sleep(max(0, int(step.get("wait_ms", 250))) / 1000.0)
        return {"ok": True, "file": str(path), "steps": len(steps), "results": results[-6:]}

    def current_joints(self) -> list[int]:
        status = self.api_get("/api/status", timeout=1.0)
        arm = status.get("arm", {}) if isinstance(status, dict) else {}
        joints = arm.get("joints", [])
        if not isinstance(joints, list) or len(joints) < 4:
            raise RuntimeError("无法读取当前机械臂关节")
        return [int(float(v)) for v in joints[:4]]

    def teach_program_path(self) -> Path:
        return POSE_DIR / "voice_teach_program.json"

    def teach_start(self) -> dict[str, Any]:
        self.teach_steps = []
        self.teach_running = False
        self.teach_paused = False
        self.teach_index = 0
        return {"ok": True, "teach": "started", "steps": 0}

    def teach_record(self) -> dict[str, Any]:
        joints = self.current_joints()
        self.teach_steps.append({"joints": joints, "wait_ms": 500})
        return {"ok": True, "teach": "recorded", "steps": len(self.teach_steps), "joints": joints}

    def teach_save(self) -> dict[str, Any]:
        path = self.teach_program_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.teach_steps, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "teach": "saved", "steps": len(self.teach_steps), "file": str(path)}

    def load_teach_steps(self) -> list[dict[str, Any]]:
        if self.teach_steps:
            return self.teach_steps
        path = self.teach_program_path()
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data = data.get("steps", [])
            if isinstance(data, list):
                self.teach_steps = [x for x in data if isinstance(x, dict)]
        return self.teach_steps

    def run_teach_steps(self, *, single_step: bool = False) -> dict[str, Any]:
        steps = self.load_teach_steps()
        if not steps:
            return {"ok": False, "error": "no teach steps"}
        self.teach_running = True
        self.teach_paused = False
        start = min(max(self.teach_index, 0), len(steps) - 1)
        end = min(start + 1, len(steps)) if single_step else len(steps)
        results = []
        for idx in range(start, end):
            if self.teach_paused:
                break
            step = steps[idx]
            if isinstance(step.get("joints"), list):
                results.append(self.api_post("/api/arm/movej", {"joints": step["joints"]}))
            time.sleep(max(0, int(step.get("wait_ms", 500))) / 1000.0)
            self.teach_index = idx + 1
        if self.teach_index >= len(steps):
            self.teach_running = False
            self.teach_index = 0
        return {"ok": True, "teach": "ran", "single_step": single_step, "index": self.teach_index, "steps": len(steps), "results": results[-4:]}

    def teach_pause(self) -> dict[str, Any]:
        self.teach_paused = True
        return {"ok": True, "teach": "paused", "index": self.teach_index}

    def teach_continue(self) -> dict[str, Any]:
        return self.run_teach_steps(single_step=False)

    def teach_delete(self) -> dict[str, Any]:
        if self.teach_steps:
            removed = self.teach_steps.pop()
            self.teach_index = min(self.teach_index, len(self.teach_steps))
            return {"ok": True, "teach": "deleted", "steps": len(self.teach_steps), "removed": removed}
        return {"ok": False, "error": "no teach steps"}

    def latest_detections(self) -> list[dict[str, Any]]:
        now_ms = int(time.time() * 1000)
        for path in DETECTION_FILES:
            if not path.exists():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(data, dict):
                ts_ms = int(data.get("ts_ms") or 0)
                if not ts_ms and data.get("ts") is not None:
                    try:
                        ts = float(data.get("ts"))
                        ts_ms = int(ts * 1000 if ts < 10000000000 else ts)
                    except Exception:
                        ts_ms = 0
                if ts_ms and now_ms - ts_ms > DETECTION_MAX_AGE_MS:
                    continue
                data = data.get("detections", data.get("objects", data.get("items", [])))
            if isinstance(data, list):
                items = [x for x in data if isinstance(x, dict)]
                self.last_detection_count = len(items)
                return items
        self.last_detection_count = 0
        return []

    def collect_detected_objects(self) -> list[dict[str, Any]]:
        objects = []
        seen_ids = set()
        for item in self.latest_detections():
            name = str(item.get("cn") or item.get("name") or item.get("label") or "")
            if not name or name in PERSON_NAMES:
                continue
            raw_name = str(item.get("name") or item.get("n") or item.get("label") or "")
            try:
                object_id = int(item.get("i", -1))
            except Exception:
                object_id = -1
            if object_id <= 0:
                object_id = OBJECT_NAME_TO_ID.get(raw_name, -1)
            if object_id <= 0 or object_id > 79 or object_id in seen_ids:
                continue
            seen_ids.add(object_id)
            objects.append({"id": object_id, "name": raw_name, "cn": name})
        return objects

    def broadcast_objects(self, objects: list[dict[str, Any]], *, include_empty: bool = True) -> dict[str, Any]:
        if objects:
            limited = objects[:MAX_OBJECT_BROADCASTS]
            for obj in limited:
                self.broadcast_frame(BROADCAST_MODE, int(obj["id"]))
                time.sleep(0.18)
            text = "识别到" + "，".join(str(obj["cn"]) for obj in limited)
            result = {
                "ok": True,
                "objects": limited,
                "message": text,
                "broadcast_mode": f"{BROADCAST_MODE:02X}",
            }
        else:
            result = {"ok": False, "objects": [], "message": "暂未检测到物品"}
            if include_empty:
                self.broadcast_frame(BROADCAST_MODE, NO_OBJECT_BROADCAST_ID)
        return result

    def detect_report(self) -> dict[str, Any]:
        result = self.broadcast_objects(self.collect_detected_objects(), include_empty=True)
        result["recognition_enabled"] = self.recognition_enabled
        return result

    def recognition_loop(self) -> None:
        while self.recognition_enabled:
            try:
                objects = self.collect_detected_objects()
                now_ms = int(time.time() * 1000)
                if objects:
                    limited = objects[:MAX_OBJECT_BROADCASTS]
                    signature = ",".join(str(obj["id"]) for obj in limited)
                    due = (
                        signature != self.last_recognition_signature
                        or now_ms - self.last_recognition_broadcast_at >= RECOGNITION_BROADCAST_COOLDOWN_MS
                    )
                    if due:
                        result = self.broadcast_objects(limited, include_empty=False)
                        self.last_recognition_signature = signature
                        self.last_recognition_broadcast_at = now_ms
                        self.last_recognition_note = result.get("message", "")
                        self.last_result = result
                else:
                    signature = "empty"
                    due = (
                        signature != self.last_recognition_signature
                        or now_ms - self.last_recognition_broadcast_at >= RECOGNITION_EMPTY_COOLDOWN_MS
                    )
                    if due:
                        self.broadcast_frame(BROADCAST_MODE, NO_OBJECT_BROADCAST_ID)
                        self.last_recognition_signature = signature
                        self.last_recognition_broadcast_at = now_ms
                        self.last_recognition_note = "暂未检测到物品"
                self.write_status()
            except Exception as exc:
                self.error = f"recognition_loop: {exc}"
                self.write_status()
            time.sleep(RECOGNITION_LOOP_SLEEP)

    def ensure_recognition_thread(self) -> None:
        if not self.recognition_thread or not self.recognition_thread.is_alive():
            self.recognition_thread = threading.Thread(target=self.recognition_loop, daemon=True)
            self.recognition_thread.start()

    def recognition_on(self) -> dict[str, Any]:
        self.recognition_enabled = True
        self.last_recognition_signature = ""
        self.last_recognition_broadcast_at = 0
        self.last_recognition_note = "视觉识别已开启"
        self.ensure_recognition_thread()
        return {"ok": True, "recognition_enabled": True, "auto_broadcast": True}

    def recognition_off(self) -> dict[str, Any]:
        self.recognition_enabled = False
        self.last_recognition_note = "视觉识别已关闭"
        return {"ok": True, "recognition_enabled": False, "auto_broadcast": False}

    @staticmethod
    def bbox_height(item: dict[str, Any]) -> float:
        box = item.get("b") or item.get("bbox") or []
        if isinstance(box, list) and len(box) >= 4:
            return abs(float(box[3]) - float(box[1]))
        return 0.0

    def choose_person(self, detections: list[dict[str, Any]]) -> dict[str, Any] | None:
        people = []
        for item in detections:
            name = str(item.get("name") or item.get("label") or item.get("cn") or "")
            if name in PERSON_NAMES:
                people.append(item)
        if not people:
            return None
        return min(
            people,
            key=lambda item: (
                abs(float(item.get("x", FOLLOW_CENTER_X)) - FOLLOW_CENTER_X),
                -float(item.get("c", 0.0) or 0.0),
                -self.bbox_height(item),
            ),
        )

    def follow_loop(self) -> None:
        stopped_for_lost = False
        while self.follow_enabled:
            detections = self.latest_detections()
            person = self.choose_person(detections)
            if person:
                now_ms = int(time.time() * 1000)
                self.last_seen_person_at = now_ms
                stopped_for_lost = False
                notes = []
                x = float(person.get("x", FOLLOW_CENTER_X))
                pan_error = x - FOLLOW_CENTER_X
                self.last_person_x = x

                if abs(pan_error) > FOLLOW_DEADBAND_X:
                    error = abs(pan_error)
                    step = int(max(FOLLOW_J4_MIN_STEP, min(FOLLOW_J4_MAX_STEP, round(error * FOLLOW_J4_KP))))
                    delta = int((1 if pan_error > 0 else -1) * step * self.follow_pan_sign)
                    self.arm_jog("j4", delta)
                    self.last_pan_command = delta
                    self.last_pan_direction = 1 if delta > 0 else -1
                    notes.append(f"coord pan x={int(x)} err={int(pan_error)} delta={delta}")
                else:
                    self.last_pan_command = 0
                    notes.append(f"coord centered x={int(x)} err={int(pan_error)}")
                self.last_pan_error = pan_error

                h = self.bbox_height(person)
                self.last_person_h = h
                if h and abs(pan_error) <= FOLLOW_DISTANCE_PAN_LIMIT:
                    if h < FOLLOW_FAR_BBOX_H:
                        notes.append(f"far h={int(h)}")
                        self.run_motion("forward")
                    elif h > FOLLOW_NEAR_BBOX_H:
                        notes.append(f"near h={int(h)}")
                        self.run_motion("back")
                    else:
                        notes.append(f"distance ok h={int(h)}")
                elif h:
                    notes.append(f"distance hold h={int(h)}")
                self.last_follow_note = " | ".join(notes)
                self.write_status()
            else:
                now_ms = int(time.time() * 1000)
                lost_ms = now_ms - int(self.last_seen_person_at or 0)
                if now_ms - self.last_lost_sweep_at >= FOLLOW_LOST_SWEEP_MS:
                    delta = self.lost_sweep_dir * FOLLOW_LOST_SWEEP_STEP * self.follow_pan_sign
                    self.arm_jog("j4", delta)
                    self.last_pan_command = delta
                    self.last_pan_direction = 1 if delta > 0 else -1
                    self.lost_sweep_dir *= -1
                    self.last_lost_sweep_at = now_ms
                    self.last_follow_note = f"person_lost_sweep {lost_ms}ms delta={delta}"
                else:
                    self.last_follow_note = f"person_lost_wait {lost_ms}ms"
                if self.last_seen_person_at and lost_ms > FOLLOW_LOST_STOP_MS and not stopped_for_lost:
                    try:
                        self.stop()
                    except Exception:
                        pass
                    stopped_for_lost = True
                self.write_status()
            time.sleep(FOLLOW_LOOP_SLEEP)

    def start_follow(self) -> dict[str, Any]:
        self.run_pose_file("gensui.json")
        self.follow_enabled = True
        self.follow_pan_sign = FOLLOW_PAN_SIGN
        self.last_pan_error = 0.0
        self.last_pan_command = 0
        self.last_pan_direction = 0
        self.lost_sweep_dir = 1
        self.last_lost_sweep_at = 0
        self.last_person_x = 0.0
        self.last_person_h = 0.0
        if not self.follow_thread or not self.follow_thread.is_alive():
            self.follow_thread = threading.Thread(target=self.follow_loop, daemon=True)
            self.follow_thread.start()
        return {"ok": True, "follow": True, "pose": "gensui.json"}

    def stop_follow(self) -> dict[str, Any]:
        self.follow_enabled = False
        try:
            self.stop()
        except Exception:
            pass
        pose = self.run_pose_file("daiji.json")
        return {"ok": True, "follow": False, "pose": pose}

    def look_around(self) -> dict[str, Any]:
        pose = self.run_pose_file("gensui.json")
        left = [self.wheel(1, -1, ROTATE_SPEED), self.wheel(2, -1, ROTATE_SPEED), self.wheel(3, -1, ROTATE_SPEED), self.wheel(4, -1, ROTATE_SPEED)]
        time.sleep(1.0)
        self.stop()
        time.sleep(0.2)
        right = [self.wheel(1, 1, ROTATE_SPEED), self.wheel(2, 1, ROTATE_SPEED), self.wheel(3, 1, ROTATE_SPEED), self.wheel(4, 1, ROTATE_SPEED)]
        time.sleep(2.0)
        self.stop()
        time.sleep(0.2)
        back = [self.wheel(1, -1, ROTATE_SPEED), self.wheel(2, -1, ROTATE_SPEED), self.wheel(3, -1, ROTATE_SPEED), self.wheel(4, -1, ROTATE_SPEED)]
        time.sleep(1.0)
        stop = self.stop()
        return {"ok": True, "pose": pose, "left": left, "right": right, "back": back, "stop": stop}

    def run_motion(self, action: str) -> None:
        with self.motion_lock:
            try:
                self.stop()
                if action == "stop":
                    result = {"ok": True, "stopped": True}
                elif action == "light_off":
                    result = self.light(0)
                elif action == "red_light":
                    result = self.light(1)
                elif action == "green_light":
                    result = self.light(2)
                elif action == "blue_light":
                    result = self.light(3)
                elif action == "yellow_light":
                    result = self.light(4)
                elif action == "arm_home":
                    result = self.arm_home()
                elif action == "arm_up":
                    result = self.arm_jog("j2", 120)
                elif action == "arm_down":
                    result = self.arm_jog("j2", -120)
                elif action == "arm_left":
                    result = self.arm_jog("j1", -120)
                elif action == "arm_right":
                    result = self.arm_jog("j1", 120)
                elif action == "grip_close":
                    result = self.servo(1, 80)
                elif action == "grip_open":
                    result = self.servo(1, 215)
                elif action == "follow_start":
                    result = self.start_follow()
                elif action == "standby":
                    result = self.stop_follow()
                elif action == "recognition_on":
                    result = self.recognition_on()
                elif action == "recognition_off":
                    result = self.recognition_off()
                elif action == "detect_report":
                    result = self.detect_report()
                elif action == "look_around":
                    result = self.look_around()
                elif action == "teach_start":
                    result = self.teach_start()
                elif action == "teach_record":
                    result = self.teach_record()
                elif action == "teach_save":
                    result = self.teach_save()
                elif action == "teach_run":
                    result = self.run_teach_steps(single_step=False)
                elif action == "teach_pause":
                    result = self.teach_pause()
                elif action == "teach_continue":
                    result = self.teach_continue()
                elif action == "teach_next":
                    result = self.run_teach_steps(single_step=True)
                elif action == "teach_delete":
                    result = self.teach_delete()
                elif action.startswith("run_pose:"):
                    result = self.run_pose_file(action.split(":", 1)[1])
                else:
                    if action == "forward":
                        cmds = [(1, 1, WHEEL_SPEED), (2, -1, WHEEL_SPEED)]
                        duration = MOVE_MS
                    elif action == "back":
                        cmds = [(1, -1, WHEEL_SPEED), (2, 1, WHEEL_SPEED)]
                        duration = MOVE_MS
                    elif action == "left":
                        cmds = [(3, -1, WHEEL_SPEED), (4, 1, WHEEL_SPEED)]
                        duration = MOVE_MS
                    elif action == "right":
                        cmds = [(3, 1, WHEEL_SPEED), (4, -1, WHEEL_SPEED)]
                        duration = MOVE_MS
                    elif action == "rotate_left":
                        cmds = [(1, -1, ROTATE_SPEED), (2, -1, ROTATE_SPEED), (3, -1, ROTATE_SPEED), (4, -1, ROTATE_SPEED)]
                        duration = ROTATE_MS
                    elif action == "rotate_right":
                        cmds = [(1, 1, ROTATE_SPEED), (2, 1, ROTATE_SPEED), (3, 1, ROTATE_SPEED), (4, 1, ROTATE_SPEED)]
                        duration = ROTATE_MS
                    else:
                        result = {"ok": False, "error": f"unknown action {action}"}
                        self.last_result = result
                        self.write_status()
                        return
                    results = [self.wheel(*cmd) for cmd in cmds]
                    time.sleep(max(0.05, duration / 1000.0))
                    stop_result = self.stop()
                    result = {"ok": True, "commands": results, "stop": stop_result}
                self.last_result = result
                self.error = "" if result.get("ok") else str(result)
            except Exception as exc:
                self.error = str(exc)
                self.last_result = {"ok": False, "error": str(exc)}
            finally:
                self.write_status()

    def handle_id(self, cmd_id: int) -> None:
        name, action = VOICE_COMMANDS.get(cmd_id, (f"unknown_{cmd_id}", ""))
        self.heard += 1
        self.last_id = cmd_id
        self.last_name = name
        self.last_action = action
        self.last_at = int(time.time() * 1000)
        self.write_status()
        if action:
            threading.Thread(target=self.run_motion, args=(action,), daemon=True).start()

    def parse_frames(self, chunk: bytes) -> None:
        self.last_raw = chunk.hex(" ")
        self.raw_frames += 1
        self.buffer.extend(chunk)
        while True:
            try:
                idx = self.buffer.index(0xAA)
            except ValueError:
                self.buffer.clear()
                return
            if idx:
                del self.buffer[:idx]
            if len(self.buffer) < 4:
                return
            if self.buffer[1] != 0x55:
                del self.buffer[0]
                continue
            if len(self.buffer) >= 5 and self.buffer[4] == 0xFB:
                first = int(self.buffer[2])
                second = int(self.buffer[3])
                cmd_id = second if first == 0 else (0x100 + first)
                del self.buffer[:5]
            elif len(self.buffer) >= 4 and self.buffer[3] == 0xFB:
                cmd_id = int(self.buffer[2])
                del self.buffer[:4]
            else:
                del self.buffer[0]
                continue
            self.handle_id(cmd_id)

    def run(self) -> None:
        while True:
            if not self.ser or not getattr(self.ser, "is_open", False):
                if not self.connect():
                    time.sleep(1.5)
                    continue
            try:
                waiting = int(getattr(self.ser, "in_waiting", 0) or 0)
                chunk = self.ser.read(waiting or 1)
                if chunk:
                    self.parse_frames(chunk)
            except Exception as exc:
                self.error = str(exc)
                self.write_status(False)
                try:
                    self.ser.close()
                except Exception:
                    pass
                self.ser = None
                time.sleep(0.8)


if __name__ == "__main__":
    VoiceAgent().run()
