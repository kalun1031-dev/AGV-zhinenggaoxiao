#!/usr/bin/env python3
"""
AGV 数字孪生 — Nano 数据桥接服务器
运行在 Jetson Nano 上，向前端网页提供实时数据 API
启动: python3 agv_bridge_server.py (端口 5000)
"""
import json, time, threading, base64, os, sys
from http.server import HTTPServer, BaseHTTPRequestHandler

# 全局状态 (由后台线程更新)
state = {
    "car_x": 500, "car_y": 3800, "car_angle": 0,
    "state": "IDLE", "step": 0,
    "done": [],
    "items": {"1": "肉类", "2": "蔬菜", "3": "水果", "4": "饮料"},
    "aruco_id": 0, "aruco_zone": "",
    "detected_item": "", "confidence": 0,
    "timer": "20:00", "fps": 0,
    "joints": [0, 0, 0, 0],
    "camera_jpg": None,  # base64 encoded JPEG
}

_lock = threading.Lock()

def set_state(key, value):
    with _lock:
        state[key] = value

def get_state():
    with _lock:
        return dict(state)


def bridge_thread():
    """后台线程: 从 AGV 进程采集数据"""
    sys.path.insert(0, os.path.expanduser("~/agv_上位机"))
    try:
        from model import GLOBAL_MODEL
        import ZDT
        import cv2, numpy as np
        print("[Bridge] 已连接 AGV 系统")
        while True:
            g = GLOBAL_MODEL
            set_state("state", g.competition_state)
            set_state("done", list(g.completed_items))
            set_state("aruco_id", g.current_aruco_id)
            set_state("aruco_zone", g.current_target_zone)
            set_state("detected_item", g.detected_item_id.get())
            set_state("confidence", g.detected_confidence.get())
            set_state("joints", list(ZDT.Motor_CLK) if hasattr(ZDT, 'Motor_CLK') else [0, 0, 0, 0])
            elapsed = g.match_elapsed
            remaining = max(0, 1200 - int(elapsed))
            m, s = divmod(remaining, 60)
            set_state("timer", f"{m:02d}:{s:02d}")
            time.sleep(0.3)
    except Exception as e:
        print(f"[Bridge] 无法连接 AGV: {e}")
        set_state("state", "OFFLINE")


def bridge_thread_sim():
    """Demo 模式: 循环更新模拟数据"""
    sim_path = [
        (500, 3800, "IDLE"), (800, 3500, "SEARCH"),
        (2200, 3300, "SEARCH"), (2300, 3250, "GRAB"),
        (3000, 2200, "READ_ARUCO"), (3900, 3400, "PLACE"),
        (2200, 3300, "SEARCH"), (3900, 600, "PLACE"),
        (700, 600, "PLACE"), (500, 3800, "DONE"),
    ]
    idx = 0
    while True:
        x, y, st = sim_path[idx % len(sim_path)]
        set_state("car_x", x)
        set_state("car_y", y)
        set_state("state", st)
        if st == "READ_ARUCO":
            set_state("aruco_id", 1 + (idx % 4))
            set_state("aruco_zone", ["A", "B", "C", "C"][idx % 4])
        if st == "PLACE":
            item = min(idx // 2 + 1, 4)
            done = list(range(1, item))
            set_state("done", done)
        idx += 1
        time.sleep(2)


class BridgeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/status":
            self._json(get_state())
        elif self.path == "/api/camera":
            jpg = get_state().get("camera_jpg")
            if jpg:
                import base64
                data = base64.b64decode(jpg)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)
            else:
                self._json({"error": "no camera"})
        elif self.path == "/api/log":
            self._json({"log": []})
        else:
            self._json({"api": "AGV Digital Twin Bridge", "endpoints": ["/api/status", "/api/camera"]})

    def _json(self, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass  # 静默


def main():
    port = int(os.environ.get("AGV_BRIDGE_PORT", "5000"))
    server = HTTPServer(("0.0.0.0", port), BridgeHandler)
    print(f"[Bridge] AGV 数字孪生桥接服务启动 http://0.0.0.0:{port}")
    # 自动判断: 能否导入 AGV 模块
    try:
        sys.path.insert(0, os.path.expanduser("~/agv_上位机"))
        from model import GLOBAL_MODEL
        t = threading.Thread(target=bridge_thread, daemon=True)
        print("[Bridge] 真实数据模式 (已连接 AGV)")
    except:
        t = threading.Thread(target=bridge_thread_sim, daemon=True)
        print("[Bridge] 仿真数据模式 (Demo)")
    t.start()
    server.serve_forever()


if __name__ == "__main__":
    main()
