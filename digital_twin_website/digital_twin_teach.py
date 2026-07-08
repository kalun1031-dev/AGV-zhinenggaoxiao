#!/usr/bin/env python3
"""Digital twin and teach pendant server for the AGV project.

The server runs fully offline in simulation mode and can optionally proxy
commands to nano_agent when AGV_NANO_API points to a live Jetson Nano agent.
"""

from __future__ import annotations

import json
import heapq
import ipaddress
import math
import os
import socket
import threading
import time
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
HTML_FILE = BASE_DIR / "digital_twin_teach.html"
PROGRAM_DIR = BASE_DIR / "teach_programs"
PROGRAM_DIR.mkdir(exist_ok=True)

DEFAULT_NANO_API = os.environ.get(
    "AGV_NANO_API",
    f"http://{os.environ.get('AGV_NANO_HOST', '192.168.9.196')}:{os.environ.get('AGV_NANO_PORT', '9090')}",
).rstrip("/")


def local_ipv4_addresses() -> list[str]:
    addresses: list[str] = []
    seen: set[str] = set()

    def add(ip_text: str) -> None:
        try:
            ip = ipaddress.ip_address(ip_text)
        except ValueError:
            return
        if ip.version != 4 or ip.is_loopback or ip.is_link_local:
            return
        value = str(ip)
        if value not in seen:
            seen.add(value)
            addresses.append(value)

    try:
        for ip_text in socket.gethostbyname_ex(socket.gethostname())[2]:
            add(ip_text)
    except OSError:
        pass

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            add(sock.getsockname()[0])
    except OSError:
        pass

    return addresses


def api_host(api_url: str) -> str:
    try:
        return urlparse(api_url).hostname or ""
    except ValueError:
        return ""


def network_snapshot(nano_api: str, mode: str, proxy_online: bool, proxy_error: str) -> dict[str, Any]:
    host = api_host(nano_api)
    local_ips = local_ipv4_addresses()
    usb_shared = host.startswith("192.168.137.")
    same_subnet = []
    for ip_text in local_ips:
        try:
            local_net = ipaddress.ip_network(f"{ip_text}/24", strict=False)
            remote_ip = ipaddress.ip_address(host)
            if remote_ip in local_net:
                same_subnet.append(str(local_net))
        except ValueError:
            continue
    if usb_shared:
        advice = "当前 Nano API 像是 USB/Windows 共享网段。请改成 Nano 在 HON WiFi 下的 IP。"
        level = "warn"
    elif mode == "real" and proxy_online:
        advice = "当前已通过非 USB 共享网段连接，可进行拔 USB 测试。"
        level = "ok"
    elif mode == "real":
        advice = "真实模式未连通。请确认 Nano 已连接 HON WiFi 并运行 nano_agent.py。"
        level = "bad"
    else:
        advice = "仿真模式。连接真实 Nano 前先让 Nano 加入 HON WiFi 并启动 9090 agent。"
        level = "ok"
    return {
        "local_ips": local_ips,
        "nano_api": nano_api,
        "nano_host": host,
        "mode": mode,
        "proxy_online": proxy_online,
        "proxy_error": proxy_error,
        "usb_shared": usb_shared,
        "same_subnet": same_subnet,
        "level": level,
        "advice": advice,
    }


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def wrap_deg(angle: float) -> float:
    return ((angle + 180.0) % 360.0) - 180.0


def now_ms() -> int:
    return int(time.time() * 1000)


class DigitalTwin:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.field = {"width": 5000, "height": 4000, "grid": 250}
        self.nav_points = {
            "Start": {"x": 500, "y": 3800},
            "Cross": {"x": 1200, "y": 2200},
            "E": {"x": 2200, "y": 3300},
            "D": {"x": 3000, "y": 2200},
            "A": {"x": 3900, "y": 3400},
            "B": {"x": 3900, "y": 600},
            "C": {"x": 700, "y": 600},
        }
        self.obstacles = [
            {"type": "rect", "x": 1700, "y": 1650, "w": 620, "h": 320, "name": "Worktable"},
            {"type": "rect", "x": 3380, "y": 2450, "w": 420, "h": 760, "name": "Shelf"},
            {"type": "circle", "x": 2550, "y": 720, "r": 180, "name": "Turn zone"},
        ]
        self.trace: deque[dict[str, float]] = deque(maxlen=800)
        self.events: deque[dict[str, Any]] = deque(maxlen=80)
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.car = {
                "x": 500.0,
                "y": 3800.0,
                "heading": 0.0,
                "vx": 0.0,
                "vy": 0.0,
                "omega": 0.0,
                "reached": True,
                "rotate_reached": True,
                "mode": "idle",
            }
            self.arm = {
                "joints": [0.0, 331.0, 4.0, 0.0],
                "xyz": [0.0, 175.0, 199.0],
            }
            self.servos = {"gripper": 215.0, "camera": 181.0, "tray3": 268.0, "tray4": 210.0}
            self.wheels = [0.0, 0.0, 0.0, 0.0]
            self.trace.clear()
            self.trace.append({"x": self.car["x"], "y": self.car["y"]})
            self.motion: dict[str, Any] | None = None
            self.manual_until = 0.0
            self.last_update = time.time()
            self.log("Twin reset")

    def log(self, message: str, level: str = "info") -> None:
        self.events.appendleft({"time": now_ms(), "level": level, "message": message})

    def update(self) -> None:
        with self.lock:
            t = time.time()
            dt = max(0.0, min(0.08, t - self.last_update))
            self.last_update = t

            if self.motion:
                self._update_motion(t)
            elif t < self.manual_until:
                h = math.radians(self.car["heading"])
                vx = self.car["vx"]
                vy = self.car["vy"]
                world_vx = vx * math.cos(h) - vy * math.sin(h)
                world_vy = vx * math.sin(h) + vy * math.cos(h)
                self.car["x"] = clamp(self.car["x"] + world_vx * dt, 0, self.field["width"])
                self.car["y"] = clamp(self.car["y"] + world_vy * dt, 0, self.field["height"])
                self.car["heading"] = wrap_deg(self.car["heading"] + self.car["omega"] * dt)
                self._advance_wheels(vx, vy, self.car["omega"], dt)
                self.car["mode"] = "manual"
                self.car["reached"] = False
                self.car["rotate_reached"] = False
            else:
                self.car["vx"] = 0.0
                self.car["vy"] = 0.0
                self.car["omega"] = 0.0
                self.car["mode"] = "idle"
                self.car["reached"] = True
                self.car["rotate_reached"] = True

            if not self.trace:
                self.trace.append({"x": self.car["x"], "y": self.car["y"]})
            else:
                last = self.trace[-1]
                if abs(last["x"] - self.car["x"]) > 10 or abs(last["y"] - self.car["y"]) > 10:
                    self.trace.append({"x": self.car["x"], "y": self.car["y"]})

    def _update_motion(self, t: float) -> None:
        motion = self.motion
        if not motion:
            return
        start = motion["start"]
        duration = max(0.05, motion["duration"])
        p = clamp((t - start) / duration, 0.0, 1.0)
        ease = p * p * (3.0 - 2.0 * p)

        if motion["type"] == "move":
            sx, sy = motion["from"]
            tx, ty = motion["to"]
            self.car["x"] = sx + (tx - sx) * ease
            self.car["y"] = sy + (ty - sy) * ease
            self.car["reached"] = p >= 1.0
            self.car["rotate_reached"] = True
            self.car["mode"] = "auto-move"
        elif motion["type"] == "rotate":
            sh = motion["from"]
            delta = motion["delta"]
            self.car["heading"] = wrap_deg(sh + delta * ease)
            self.car["rotate_reached"] = p >= 1.0
            self.car["reached"] = True
            self.car["mode"] = "auto-rotate"

        if p >= 1.0:
            if motion["type"] == "move":
                self.car["x"], self.car["y"] = motion["to"]
                self.log(f"Reached ({self.car['x']:.0f}, {self.car['y']:.0f})")
            else:
                self.log(f"Rotation reached {self.car['heading']:.1f} deg")
            self.motion = None

    def _advance_wheels(self, vx: float, vy: float, omega: float, dt: float) -> None:
        mix = [
            vx - vy + omega * 2.0,
            -vx - vy + omega * 2.0,
            -vx + vy + omega * 2.0,
            vx + vy + omega * 2.0,
        ]
        for i, value in enumerate(mix):
            self.wheels[i] += value * dt * 0.08

    def move(self, x: float, y: float, duration_ms: int = 1200, absolute: bool = False) -> None:
        with self.lock:
            if absolute:
                tx, ty = x, y
            else:
                h = math.radians(self.car["heading"])
                tx = self.car["x"] + x * math.cos(h) - y * math.sin(h)
                ty = self.car["y"] + x * math.sin(h) + y * math.cos(h)
            tx = clamp(tx, 0, self.field["width"])
            ty = clamp(ty, 0, self.field["height"])
            self.motion = {
                "type": "move",
                "start": time.time(),
                "duration": max(100, duration_ms) / 1000.0,
                "from": (self.car["x"], self.car["y"]),
                "to": (tx, ty),
            }
            self.car["reached"] = False
            self.log(f"Move to ({tx:.0f}, {ty:.0f})")

    def rotate(self, angle: float, speed: float = 45.0) -> None:
        with self.lock:
            speed = max(1.0, abs(speed))
            self.motion = {
                "type": "rotate",
                "start": time.time(),
                "duration": max(0.2, abs(angle) / speed),
                "from": self.car["heading"],
                "delta": angle,
            }
            self.car["rotate_reached"] = False
            self.log(f"Rotate {angle:.1f} deg")

    def jog(self, vx: float, vy: float, omega: float, duration_ms: int = 260) -> None:
        with self.lock:
            self.motion = None
            self.car["vx"] = clamp(vx, -900.0, 900.0)
            self.car["vy"] = clamp(vy, -900.0, 900.0)
            self.car["omega"] = clamp(omega, -120.0, 120.0)
            self.manual_until = time.time() + max(80, duration_ms) / 1000.0

    def stop(self) -> None:
        with self.lock:
            self.motion = None
            self.manual_until = 0.0
            self.car["vx"] = self.car["vy"] = self.car["omega"] = 0.0
            self.car["reached"] = True
            self.car["rotate_reached"] = True
            self.car["mode"] = "idle"
            self.log("Stop", "warn")

    def set_arm(self, joints: list[float]) -> None:
        with self.lock:
            current = list(self.arm["joints"])
            for i, value in enumerate(joints[:4]):
                current[i] = float(value)
            self.arm["joints"] = current
            j1, j2, j3, j4 = current
            self.arm["xyz"] = [
                round(math.sin(math.radians(j1 / 20.0)) * 120.0, 1),
                round(175.0 + j2 * 0.05, 1),
                round(199.0 + j3 * 0.05 - abs(j4) * 0.01, 1),
            ]
            self.log("Arm joints updated")

    def set_servo(self, addr: int, angle: float) -> None:
        names = ["gripper", "camera", "tray3", "tray4"]
        if 1 <= addr <= 4:
            with self.lock:
                self.servos[names[addr - 1]] = clamp(float(angle), 0.0, 300.0)
                self.log(f"Servo {addr} -> {angle:.1f}")

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "field": dict(self.field),
                "nav_points": self.nav_points,
                "obstacles": list(self.obstacles),
                "trace": list(self.trace),
                "car": dict(self.car),
                "arm": {"joints": list(self.arm["joints"]), "xyz": list(self.arm["xyz"])},
                "servos": dict(self.servos),
                "wheels": [round(v, 1) for v in self.wheels],
                "events": list(self.events),
            }

    def _blocked_cell(self, cx: int, cy: int, grid: int, margin: int) -> bool:
        x = cx * grid
        y = cy * grid
        if x < 0 or y < 0 or x > self.field["width"] or y > self.field["height"]:
            return True
        for obstacle in self.obstacles:
            if obstacle["type"] == "rect":
                ox = obstacle["x"] - margin
                oy = obstacle["y"] - margin
                ow = obstacle["w"] + margin * 2
                oh = obstacle["h"] + margin * 2
                if ox <= x <= ox + ow and oy <= y <= oy + oh:
                    return True
            elif obstacle["type"] == "circle":
                radius = obstacle["r"] + margin
                if math.hypot(x - obstacle["x"], y - obstacle["y"]) <= radius:
                    return True
        return False

    def _nearest_free_cell(self, cell: tuple[int, int], grid: int, margin: int) -> tuple[int, int]:
        if not self._blocked_cell(cell[0], cell[1], grid, margin):
            return cell
        for radius in range(1, 10):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    candidate = (cell[0] + dx, cell[1] + dy)
                    if not self._blocked_cell(candidate[0], candidate[1], grid, margin):
                        return candidate
        return cell

    def _distance_to_obstacles(self, x: float, y: float) -> float:
        nearest = float("inf")
        for obstacle in self.obstacles:
            if obstacle["type"] == "rect":
                ox = obstacle["x"]
                oy = obstacle["y"]
                ow = obstacle["w"]
                oh = obstacle["h"]
                dx = max(ox - x, 0.0, x - (ox + ow))
                dy = max(oy - y, 0.0, y - (oy + oh))
                nearest = min(nearest, math.hypot(dx, dy))
            elif obstacle["type"] == "circle":
                nearest = min(nearest, max(0.0, math.hypot(x - obstacle["x"], y - obstacle["y"]) - obstacle["r"]))
        return nearest if nearest != float("inf") else 9999.0

    def _route_risk(self, route: list[dict[str, int]], distance: float) -> dict[str, Any]:
        if not route:
            return {"level": "bad", "nearest": 0, "message": "路线为空", "advice": "重新选择目标点"}
        nearest = min(self._distance_to_obstacles(p["x"], p["y"]) for p in route)
        level = "ok"
        message = "路线安全余量正常"
        advice = "可先规划预演，再按现场安全情况执行"
        if nearest < 220:
            level = "bad"
            message = "路线过近障碍物"
            advice = "增大安全边距或重新选择目标点"
        elif nearest < 420:
            level = "warn"
            message = "路线贴近障碍物"
            advice = "低速执行，并观察车体与机械臂外廓"
        if distance > 6500 and level == "ok":
            level = "warn"
            message = "路线较长"
            advice = "建议分段示教，降低累计误差"
        return {"level": level, "nearest": round(nearest, 1), "message": message, "advice": advice}

    def plan_route(
        self,
        target_x: float,
        target_y: float,
        start_x: float | None = None,
        start_y: float | None = None,
        grid: int = 250,
        margin: int = 180,
    ) -> dict[str, Any]:
        with self.lock:
            sx = self.car["x"] if start_x is None else start_x
            sy = self.car["y"] if start_y is None else start_y
            field_w = int(self.field["width"] // grid)
            field_h = int(self.field["height"] // grid)

        start = self._nearest_free_cell((round(sx / grid), round(sy / grid)), grid, margin)
        goal = self._nearest_free_cell((round(target_x / grid), round(target_y / grid)), grid, margin)
        neighbors = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
                     (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414)]
        queue: list[tuple[float, tuple[int, int]]] = [(0.0, start)]
        came_from: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        cost_so_far: dict[tuple[int, int], float] = {start: 0.0}

        while queue:
            _, current = heapq.heappop(queue)
            if current == goal:
                break
            for dx, dy, step_cost in neighbors:
                nxt = (current[0] + dx, current[1] + dy)
                if nxt[0] < 0 or nxt[1] < 0 or nxt[0] > field_w or nxt[1] > field_h:
                    continue
                if self._blocked_cell(nxt[0], nxt[1], grid, margin):
                    continue
                new_cost = cost_so_far[current] + step_cost
                if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                    cost_so_far[nxt] = new_cost
                    priority = new_cost + math.hypot(goal[0] - nxt[0], goal[1] - nxt[1])
                    heapq.heappush(queue, (priority, nxt))
                    came_from[nxt] = current

        if goal not in came_from:
            self.log("Route planning failed", "warn")
            return {"ok": False, "error": "no route", "start": start, "goal": goal}

        cells: list[tuple[int, int]] = []
        cur: tuple[int, int] | None = goal
        while cur is not None:
            cells.append(cur)
            cur = came_from[cur]
        cells.reverse()

        points = [{"x": x * grid, "y": y * grid} for x, y in cells]
        smoothed: list[dict[str, int]] = []
        last_dir: tuple[int, int] | None = None
        for idx, cell in enumerate(cells):
            if idx == 0 or idx == len(cells) - 1:
                smoothed.append({"x": cell[0] * grid, "y": cell[1] * grid})
                continue
            prev = cells[idx - 1]
            nxt = cells[idx + 1]
            direction = (nxt[0] - prev[0], nxt[1] - prev[1])
            if direction != last_dir:
                smoothed.append({"x": cell[0] * grid, "y": cell[1] * grid})
                last_dir = direction

        distance = 0.0
        route = smoothed if len(smoothed) >= 2 else points
        for a, b in zip(route, route[1:]):
            distance += math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        eta = distance / 420.0 if distance else 0.0
        return {"ok": True, "route": route, "raw": points, "distance": round(distance, 1), "eta": round(eta, 1), "segments": max(0, len(route) - 1), "risk": self._route_risk(route, distance)}


class Controller:
    def __init__(self, twin: DigitalTwin) -> None:
        self.twin = twin
        self.lock = threading.RLock()
        self.mode = os.environ.get("AGV_MODE", "sim").lower()
        if self.mode not in {"sim", "real"}:
            self.mode = "sim"
        self.nano_api = DEFAULT_NANO_API
        self.last_proxy_error = ""
        self.proxy_online = False
        self.proxy_lock = threading.Lock()
        self.real_status_cache: dict[str, Any] = {}
        self.real_status_at = 0.0
        self.last_command: dict[str, Any] = {"ok": True}
        self.command_seq = 0
        self.jog_stop_timer: threading.Timer | None = None

    def proxy(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        timeout: float = 1.5,
        wait: bool = True,
    ) -> dict[str, Any]:
        if wait:
            acquired = self.proxy_lock.acquire(timeout=max(0.05, timeout))
        else:
            acquired = self.proxy_lock.acquire(blocking=False)
        if not acquired:
            return {"ok": False, "error": "proxy busy"}

        url = f"{self.nano_api}{path}"
        body = None
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
        try:
            req = request.Request(url, data=body, headers=headers, method=method)
            with request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.proxy_online = True
            self.last_proxy_error = ""
            return data
        except Exception as exc:
            self.proxy_online = False
            self.last_proxy_error = str(exc)
            return {"ok": False, "error": str(exc)}
        finally:
            self.proxy_lock.release()

    def status(self) -> dict[str, Any]:
        self.twin.update()
        data = self.twin.snapshot()
        if self.mode == "real":
            now = time.monotonic()
            result: dict[str, Any] = {}
            if self.real_status_cache and now - self.real_status_at < 0.45:
                result = self.real_status_cache
            elif self.proxy_lock.locked() and self.real_status_cache:
                result = self.real_status_cache
            else:
                fresh = self.proxy("GET", "/api/status", timeout=0.35, wait=False)
                if fresh and "car" in fresh:
                    self.real_status_cache = fresh
                    self.real_status_at = now
                    result = fresh
                elif self.real_status_cache:
                    result = self.real_status_cache
            if result and "car" in result:
                data.update({k: v for k, v in result.items() if k in {"car", "arm", "servos", "wheels", "voice"}})
            voice_fresh = self.proxy("GET", "/api/voice/status", timeout=0.25, wait=False)
            if isinstance(voice_fresh, dict) and "online" in voice_fresh:
                data["voice"] = voice_fresh
        data["system"] = {
            "mode": self.mode,
            "nano_api": self.nano_api,
            "proxy_online": self.proxy_online,
            "proxy_error": self.last_proxy_error,
            "last_command": self.last_command,
            "time": now_ms(),
        }
        return data

    def command_proxy(self, path: str, payload: dict[str, Any], timeout: float = 1.0, retries: int = 1) -> dict[str, Any]:
        result: dict[str, Any] = {"ok": False, "error": "not sent"}
        attempts = max(1, int(retries) + 1)
        for attempt in range(attempts):
            result = self.proxy("POST", path, payload, timeout=timeout, wait=True)
            if result.get("ok") is not False:
                break
            if attempt < attempts - 1:
                time.sleep(0.04 + 0.04 * attempt)
        self.real_status_at = 0.0
        self.command_seq += 1
        self.last_command = result if isinstance(result, dict) else {"ok": True}
        self.last_command["seq"] = self.command_seq
        self.last_command["path"] = path
        if result.get("ok") is False:
            self.twin.log(f"Command failed {path}: {result.get('error', 'unknown')}", "error")
            return result
        return {"ok": True, "proxy": result}

    def set_mode(self, mode: str, nano_api: str | None = None) -> dict[str, Any]:
        with self.lock:
            if mode not in {"sim", "real"}:
                return {"ok": False, "error": "invalid mode"}
            self.mode = mode
            if nano_api:
                self.nano_api = nano_api.rstrip("/")
            self.real_status_cache = {}
            self.real_status_at = 0.0
            self.twin.log(f"Mode -> {mode}")
            return {"ok": True, "mode": self.mode, "nano_api": self.nano_api}

    def _discovery_hosts(self, port: int, subnet: str | None) -> list[str]:
        hosts: list[str] = []
        seen: set[str] = set()

        def add(host: str) -> None:
            host = host.strip()
            if host and host not in seen:
                seen.add(host)
                hosts.append(host)

        add(api_host(self.nano_api))
        # USB shared networking is appended after WiFi/HON candidates.

        networks: list[ipaddress.IPv4Network] = []
        if subnet:
            try:
                network = ipaddress.ip_network(subnet, strict=False)
                if isinstance(network, ipaddress.IPv4Network):
                    networks.append(network)
            except ValueError:
                pass
        else:
            for ip_text in local_ipv4_addresses():
                try:
                    networks.append(ipaddress.ip_network(f"{ip_text}/24", strict=False))
                except ValueError:
                    continue

        for network in networks:
            if network.num_addresses > 512:
                continue
            for host in network.hosts():
                add(str(host))

        if "192.168.137.2" not in seen:
            hosts.append("192.168.137.2")
        return hosts[:768]

    def _probe_api(self, host: str, port: int, timeout: float) -> dict[str, Any] | None:
        base = f"http://{host}:{port}"
        url = f"{base}/api/status"
        started = time.perf_counter()
        try:
            req = request.Request(url, headers={"Accept": "application/json"}, method="GET")
            with request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None
        if not any(key in payload for key in ("car", "arm", "servos", "wheels", "system")):
            return None
        return {
            "host": host,
            "api": base,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
            "car": payload.get("car", {}),
            "system": payload.get("system", {}),
        }

    def discover(self, port: int = 9090, timeout: float = 0.35, subnet: str | None = None) -> dict[str, Any]:
        port = int(clamp(float(port), 1, 65535))
        timeout = clamp(float(timeout), 0.08, 1.5)
        hosts = self._discovery_hosts(port, subnet)
        found: list[dict[str, Any]] = []

        if hosts:
            workers = min(64, max(1, len(hosts)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                probes = {pool.submit(self._probe_api, host, port, timeout): host for host in hosts}
                for future in as_completed(probes):
                    result = future.result()
                    if result:
                        found.append(result)
                        if len(found) >= 8:
                            break

        if found:
            found.sort(key=lambda item: (
                str(item.get("host", "")).startswith("192.168.137."),
                item.get("latency_ms", 99999),
            ))
            with self.lock:
                self.nano_api = found[0]["api"]
                self.mode = "real"
                self.proxy_online = True
                self.last_proxy_error = ""
                self.real_status_cache = {}
                self.real_status_at = 0.0
            self.twin.log(f"WiFi found AGV at {self.nano_api}")
            return {"ok": True, "selected": self.nano_api, "found": found, "scanned": len(hosts)}

        self.proxy_online = False
        self.last_proxy_error = "No AGV controller found on this WiFi"
        return {"ok": False, "error": self.last_proxy_error, "found": [], "scanned": len(hosts)}

    def chassis_move(self, x: float, y: float, duration_ms: int, absolute: bool) -> dict[str, Any]:
        self.twin.move(x, y, duration_ms, absolute)
        if self.mode == "real":
            path = "/api/chassis/abs" if absolute else "/api/chassis/rel"
            return self.command_proxy(path, {"x": int(x), "y": int(y), "time": int(duration_ms)})
        return {"ok": True}

    def chassis_jog(self, vx: float, vy: float, omega: float, duration_ms: int) -> dict[str, Any]:
        self.twin.jog(vx, vy, omega, duration_ms)
        if self.mode == "real":
            return self._wheel_drive_jog(vx, vy, omega, duration_ms)
        return {"ok": True}

    def _cancel_jog_stop_timer(self) -> None:
        timer = self.jog_stop_timer
        if timer:
            timer.cancel()
        self.jog_stop_timer = None

    def _timed_wheel_stop(self) -> None:
        if self.mode == "real":
            self.command_proxy("/api/wheel/stop", {}, timeout=0.45, retries=2)

    def _schedule_wheel_stop(self, duration_ms: int) -> None:
        self._cancel_jog_stop_timer()
        delay = max(0.08, min(1.2, int(duration_ms) / 1000.0))
        timer = threading.Timer(delay, self._timed_wheel_stop)
        timer.daemon = True
        self.jog_stop_timer = timer
        timer.start()

    def _wheel_drive_jog(self, vx: float, vy: float, omega: float, duration_ms: int) -> dict[str, Any]:
        commands: list[tuple[int, int, int]] = []
        linear = int(clamp(max(abs(vx), abs(vy)), 80, 960))
        rotate = int(clamp(abs(omega) * 8.0, 80, 960))

        if abs(omega) > 1:
            direction = 1 if omega > 0 else -1
            commands = [(1, direction, rotate), (2, direction, rotate), (3, direction, rotate), (4, direction, rotate)]
        elif abs(vy) >= abs(vx) and abs(vy) > 1:
            direction = 1 if vy > 0 else -1
            commands = [(1, direction, linear), (2, -direction, linear)]
        elif abs(vx) > 1:
            direction = 1 if vx > 0 else -1
            commands = [(3, direction, linear), (4, -direction, linear)]
        else:
            return self.wheel_stop()

        self._cancel_jog_stop_timer()
        for motor, direction, speed in commands:
            result = self.command_proxy(
                "/api/wheel/jog",
                {"motor": motor, "direction": direction, "speed": speed},
                timeout=0.55,
                retries=2,
            )
            if result.get("ok") is False:
                self.wheel_stop()
                return result
        self._schedule_wheel_stop(duration_ms)
        return {"ok": True, "drive": "wheel-direct", "motors": [motor for motor, _, _ in commands]}

    def chassis_rotate(self, angle: float, speed: float) -> dict[str, Any]:
        self.twin.rotate(angle, speed)
        if self.mode == "real":
            return self.command_proxy("/api/chassis/rotate", {"angle": int(angle), "speed": max(20, min(120, int(speed)))})
        return {"ok": True}

    def wheel_jog(self, motor: int, direction: int, speed: int) -> dict[str, Any]:
        motor = int(clamp(float(motor), 1, 4))
        direction = 1 if int(direction) >= 0 else -1
        speed = int(clamp(float(speed), 40, 960))
        if self.mode == "real":
            return self.command_proxy(
                "/api/wheel/jog",
                {"motor": motor, "direction": direction, "speed": speed},
                timeout=0.55,
                retries=2,
            )
        with self.twin.lock:
            self.twin.wheels[motor - 1] += direction * speed / 10.0
        return {"ok": True}

    def wheel_stop(self) -> dict[str, Any]:
        self._cancel_jog_stop_timer()
        if self.mode == "real":
            return self.command_proxy("/api/wheel/stop", {}, timeout=0.55, retries=3)
        with self.twin.lock:
            self.twin.wheels = [0.0, 0.0, 0.0, 0.0]
        return {"ok": True}

    def stop(self) -> dict[str, Any]:
        self._cancel_jog_stop_timer()
        self.twin.stop()
        if self.mode == "real":
            wheel_result = self.command_proxy("/api/wheel/stop", {}, timeout=0.55, retries=2)
            chassis_result = self.command_proxy("/api/chassis/stop", {}, timeout=0.55, retries=3)
            if chassis_result.get("ok") is False:
                return chassis_result
            return {"ok": True, "wheel": wheel_result, "chassis": chassis_result}
        return {"ok": True}

    def arm_movej(self, joints: list[float]) -> dict[str, Any]:
        self.twin.set_arm(joints)
        if self.mode == "real":
            return self.command_proxy("/api/arm/movej", {
                "j1": int(joints[0]),
                "j2": int(joints[1]),
                "j3": int(joints[2]),
                "j4": int(joints[3]) if len(joints) > 3 else 0,
            })
        return {"ok": True}

    def arm_jog_rel(self, joint: int, direction: int, steps: int) -> dict[str, Any]:
        joint = int(clamp(float(joint), 1, 4))
        direction = 1 if int(direction) >= 0 else -1
        steps = int(clamp(float(steps), 10, 5000))
        with self.twin.lock:
            joints = list(self.twin.arm["joints"])
            while len(joints) < 4:
                joints.append(0.0)
            joints[joint - 1] += direction * steps
        self.twin.set_arm(joints)
        if self.mode == "real":
            return self.command_proxy("/api/arm/jog_rel", {"joint": joint, "direction": direction, "steps": steps})
        return {"ok": True}

    def servo(self, addr: int, angle: float) -> dict[str, Any]:
        self.twin.set_servo(addr, angle)
        if self.mode == "real":
            return self.command_proxy("/api/servo", {"addr": addr, "angle": angle})
        return {"ok": True}


class TeachEngine:
    def __init__(self, controller: Controller) -> None:
        self.controller = controller
        self.lock = threading.RLock()
        self.steps: list[dict[str, Any]] = []
        self.running = False
        self.paused = False
        self.current = -1
        self.stop_event = threading.Event()

    def capture_step(self, name: str | None = None, wait_ms: int = 200) -> dict[str, Any]:
        status = self.controller.status()
        step = {
            "id": uuid.uuid4().hex[:8],
            "name": name or f"Step {len(self.steps) + 1}",
            "wait_ms": wait_ms,
            "car": {
                "x": round(status["car"]["x"], 1),
                "y": round(status["car"]["y"], 1),
                "heading": round(status["car"]["heading"], 1),
            },
            "arm": {"joints": [round(v, 1) for v in status["arm"]["joints"]]},
            "servos": dict(status["servos"]),
        }
        with self.lock:
            self.steps.append(step)
        return step

    def state(self) -> dict[str, Any]:
        with self.lock:
            return {
                "steps": list(self.steps),
                "running": self.running,
                "paused": self.paused,
                "current": self.current,
            }

    def delete(self, index: int) -> bool:
        with self.lock:
            if 0 <= index < len(self.steps) and not self.running:
                self.steps.pop(index)
                return True
            return False

    def update(self, index: int, step: dict[str, Any]) -> bool:
        with self.lock:
            if 0 <= index < len(self.steps) and not self.running:
                self.steps[index].update(step)
                return True
            return False

    def clear(self) -> None:
        with self.lock:
            if not self.running:
                self.steps.clear()
                self.current = -1

    def start(self, loop: int = 1) -> dict[str, Any]:
        with self.lock:
            if self.running:
                return {"ok": False, "error": "already running"}
            if not self.steps:
                return {"ok": False, "error": "no steps"}
            self.running = True
            self.paused = False
            self.current = -1
            self.stop_event.clear()
            steps = list(self.steps)
        thread = threading.Thread(target=self._run, args=(steps, max(1, loop)), daemon=True)
        thread.start()
        return {"ok": True}

    def step_once(self, index: int | None = None) -> dict[str, Any]:
        with self.lock:
            if self.running:
                return {"ok": False, "error": "already running"}
            if not self.steps:
                return {"ok": False, "error": "no steps"}
            if index is None:
                target = self.current + 1
                if target < 0 or target >= len(self.steps):
                    target = 0
            else:
                target = int(clamp(float(index), 0, len(self.steps) - 1))
            self.running = True
            self.paused = False
            self.current = target
            self.stop_event.clear()
            step = dict(self.steps[target])
        thread = threading.Thread(target=self._run_single, args=(target, step), daemon=True)
        thread.start()
        return {"ok": True, "index": target}

    def stop(self) -> None:
        self.stop_event.set()
        with self.lock:
            self.running = False
            self.paused = False
            self.current = -1
        self.controller.stop()

    def pause(self) -> dict[str, Any]:
        with self.lock:
            if not self.running:
                return {"ok": False}
            self.paused = not self.paused
            return {"ok": True, "paused": self.paused}

    def _run(self, steps: list[dict[str, Any]], loop: int) -> None:
        try:
            for _ in range(loop):
                for i, step in enumerate(steps):
                    if self.stop_event.is_set():
                        return
                    while True:
                        with self.lock:
                            paused = self.paused
                        if not paused or self.stop_event.is_set():
                            break
                        time.sleep(0.1)
                    with self.lock:
                        self.current = i
                    self.execute_step(step)
                    wait_s = max(0, int(step.get("wait_ms", 200))) / 1000.0
                    end = time.time() + wait_s
                    while time.time() < end and not self.stop_event.is_set():
                        time.sleep(0.05)
        finally:
            with self.lock:
                self.running = False
                self.paused = False
                self.current = -1

    def _run_single(self, index: int, step: dict[str, Any]) -> None:
        try:
            self.execute_step(step)
            wait_s = max(0, int(step.get("wait_ms", 200))) / 1000.0
            end = time.time() + wait_s
            while time.time() < end and not self.stop_event.is_set():
                time.sleep(0.05)
        finally:
            with self.lock:
                self.running = False
                self.paused = False
                self.current = index

    def execute_step(self, step: dict[str, Any]) -> None:
        car = step.get("car", {})
        if "x" in car and "y" in car:
            self.controller.chassis_move(float(car["x"]), float(car["y"]), 1200, True)
            self._wait_arrive("move", 2.0)
        current = self.controller.status()["car"]["heading"]
        if "heading" in car:
            self.controller.chassis_rotate(wrap_deg(float(car["heading"]) - float(current)), 55)
            self._wait_arrive("rotate", 2.0)
        joints = step.get("arm", {}).get("joints")
        if joints:
            self.controller.arm_movej([float(v) for v in joints])
        for index, name in enumerate(("gripper", "camera", "tray3", "tray4"), start=1):
            servos = step.get("servos", {})
            if name in servos:
                self.controller.servo(index, float(servos[name]))

    def _wait_arrive(self, kind: str, timeout: float) -> None:
        end = time.time() + timeout
        while time.time() < end and not self.stop_event.is_set():
            status = self.controller.status()
            car = status.get("car", {})
            if kind == "move" and car.get("reached"):
                return
            if kind == "rotate" and car.get("rotate_reached"):
                return
            time.sleep(0.05)

    def save(self, name: str) -> dict[str, Any]:
        safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_ ").strip()
        if not safe:
            return {"ok": False, "error": "invalid name"}
        path = PROGRAM_DIR / f"{safe}.json"
        with self.lock:
            data = {"name": safe, "created": now_ms(), "steps": self.steps}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "name": safe}

    def load(self, name: str) -> dict[str, Any]:
        path = PROGRAM_DIR / f"{name}.json"
        if not path.exists():
            return {"ok": False, "error": "not found"}
        data = json.loads(path.read_text(encoding="utf-8"))
        with self.lock:
            self.steps = list(data.get("steps", []))
            self.current = -1
        return {"ok": True, "count": len(self.steps)}

    def programs(self) -> list[str]:
        return sorted(path.stem for path in PROGRAM_DIR.glob("*.json"))


twin = DigitalTwin()
controller = Controller(twin)
teach = TeachEngine(controller)


def twin_loop() -> None:
    while True:
        twin.update()
        time.sleep(0.02)


threading.Thread(target=twin_loop, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    server_version = "AGVDigitalTwin/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{time.strftime('%H:%M:%S')}] {fmt % args}")

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        suffix = path.suffix.lower()
        content_type = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".svg": "image/svg+xml",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
        }.get(suffix, "application/octet-stream")
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_OPTIONS(self) -> None:
        self._send_json({"ok": True}, 204)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in {"/", "/digital_twin_teach.html"}:
            body = HTML_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/assets/"):
            rel = path.removeprefix("/assets/")
            if ".." in rel or rel.startswith("/"):
                self.send_error(400)
                return
            asset_path = BASE_DIR / "assets" / rel
            self._send_file(asset_path)
            return
        if path == "/api/status":
            data = controller.status()
            data["teach"] = teach.state()
            self._send_json(data)
            return
        if path == "/api/system/network":
            self._send_json(network_snapshot(
                controller.nano_api,
                controller.mode,
                controller.proxy_online,
                controller.last_proxy_error,
            ))
            return
        if path == "/api/teach/steps":
            self._send_json(teach.state())
            return
        if path == "/api/teach/programs":
            self._send_json({"programs": teach.programs()})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json()
            result = self.route_post(path, body)
            self._send_json(result)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, 500)

    def route_post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        if path == "/api/system/mode":
            return controller.set_mode(str(body.get("mode", "sim")), body.get("nano_api"))
        if path == "/api/system/discover":
            return controller.discover(
                port=int(body.get("port", 9090)),
                timeout=float(body.get("timeout", 0.35)),
                subnet=body.get("subnet"),
            )
        if path == "/api/system/reset":
            twin.reset()
            return {"ok": True}
        if path == "/api/chassis/move":
            mode = str(body.get("mode", "relative"))
            return controller.chassis_move(
                float(body.get("x", 0)),
                float(body.get("y", 0)),
                int(body.get("time", 1200)),
                absolute=(mode == "absolute"),
            )
        if path == "/api/chassis/plan":
            car = twin.snapshot()["car"]
            return twin.plan_route(
                float(body.get("x", car["x"])),
                float(body.get("y", car["y"])),
                start_x=float(body.get("start_x", car["x"])),
                start_y=float(body.get("start_y", car["y"])),
                grid=int(body.get("grid", 250)),
                margin=int(body.get("margin", 180)),
            )
        if path == "/api/chassis/jog":
            return controller.chassis_jog(
                float(body.get("vx", 0)),
                float(body.get("vy", 0)),
                float(body.get("omega", 0)),
                int(body.get("duration", 260)),
            )
        if path == "/api/chassis/rotate":
            return controller.chassis_rotate(float(body.get("angle", 0)), float(body.get("speed", 55)))
        if path == "/api/wheel/jog":
            return controller.wheel_jog(
                int(body.get("motor", 1)),
                int(body.get("direction", 1)),
                int(body.get("speed", 240)),
            )
        if path == "/api/wheel/stop":
            return controller.wheel_stop()
        if path == "/api/chassis/stop":
            return controller.stop()
        if path == "/api/arm/movej":
            joints = body.get("joints")
            if not joints:
                joints = [body.get("j1", 0), body.get("j2", 331), body.get("j3", 4), body.get("j4", 0)]
            return controller.arm_movej([float(v) for v in joints[:4]])
        if path == "/api/arm/home":
            return controller.arm_movej([0, 331, 4, 0])
        if path == "/api/arm/jog_rel":
            return controller.arm_jog_rel(
                int(body.get("joint", 1)),
                int(body.get("direction", 1)),
                int(body.get("steps", 300)),
            )
        if path == "/api/servo":
            return controller.servo(int(body.get("addr", 1)), float(body.get("angle", 90)))
        if path == "/api/teach/record":
            step = teach.capture_step(body.get("name"), int(body.get("wait_ms", 200)))
            return {"ok": True, "step": step}
        if path == "/api/teach/delete":
            return {"ok": teach.delete(int(body.get("index", -1)))}
        if path == "/api/teach/update":
            return {"ok": teach.update(int(body.get("index", -1)), body.get("step", {}))}
        if path == "/api/teach/clear":
            teach.clear()
            return {"ok": True}
        if path == "/api/teach/run":
            return teach.start(int(body.get("loop", 1)))
        if path == "/api/teach/step":
            index = body.get("index")
            return teach.step_once(None if index is None else int(index))
        if path == "/api/teach/pause":
            return teach.pause()
        if path == "/api/teach/stop":
            teach.stop()
            return {"ok": True}
        if path == "/api/teach/save":
            return teach.save(str(body.get("name", "program")))
        if path == "/api/teach/load":
            return teach.load(str(body.get("name", "")))
        return {"ok": False, "error": "not found"}


def main() -> None:
    port = int(os.environ.get("PORT", "8181"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("=" * 58)
    print("AGV Digital Twin + Teach Pendant")
    print(f"URL: http://127.0.0.1:{port}")
    print(f"Mode: {controller.mode}")
    print(f"Nano API: {controller.nano_api}")
    print("=" * 58)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

