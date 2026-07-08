#!/usr/bin/env python3
import ipaddress
import json
import os
import socket
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from typing import Any
from urllib import error, request
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
HTML_FILE = BASE_DIR / "arm_preset_tool.html"
DEFAULT_NANO_API = os.environ.get(
    "AGV_NANO_API",
    f"http://{os.environ.get('AGV_NANO_HOST', '192.168.137.2')}:{os.environ.get('AGV_NANO_PORT', '9090')}",
).rstrip("/")
HOME_JOINTS = [2900, -1169, -2796, 2100]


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


class NanoProxy:
    def __init__(self) -> None:
        self.nano_api = DEFAULT_NANO_API
        self.last_error = ""
        self.online = False
        self.mode = "real"
        self.lock = RLock()
        self.status_cache: dict[str, Any] = {}
        self.status_at = 0.0

    def _probe_api(self, host: str, port: int, timeout: float) -> dict[str, Any] | None:
        base = f"http://{host}:{port}"
        started = time.perf_counter()
        try:
            payload = self.request_json("GET", f"{base}/api/status", None, timeout)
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
            "status": payload,
        }

    def _discovery_hosts(self, port: int, subnet: str | None) -> list[str]:
        hosts: list[str] = []
        seen: set[str] = set()

        def add(host: str) -> None:
            host = host.strip()
            if host and host not in seen:
                seen.add(host)
                hosts.append(host)

        add(api_host(self.nano_api))
        add("192.168.137.2")
        add("10.33.245.196")
        add("10.122.35.196")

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

        return hosts[:768]

    def discover(self, port: int = 9090, timeout: float = 0.35, subnet: str | None = None) -> dict[str, Any]:
        port = max(1, min(65535, int(port)))
        timeout = max(0.08, min(1.5, float(timeout)))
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
            self.nano_api = found[0]["api"]
            self.online = True
            self.last_error = ""
            return {"ok": True, "selected": self.nano_api, "found": found, "scanned": len(hosts)}

        self.online = False
        self.last_error = "未找到 9090 Nano API。请确认 Nano 已连接同一 WiFi 且 nano_agent.py 正在运行。"
        return {"ok": False, "error": self.last_error, "found": [], "scanned": len(hosts)}

    def request_json(self, method: str, url: str, body: Any, timeout: float = 3.0) -> Any:
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url, data=data, headers=headers, method=method)
        with request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}

    def proxy(self, method: str, path: str, body: Any = None, timeout: float = 4.0) -> tuple[int, Any]:
        url = f"{self.nano_api}{path}"
        with self.lock:
            try:
                payload = self.request_json(method, url, body, timeout)
                self.online = True
                self.last_error = ""
                if method == "GET" and path == "/api/status" and isinstance(payload, dict):
                    self.status_cache = payload
                    self.status_at = time.monotonic()
                if method == "POST":
                    self.status_at = 0.0
                return 200, payload
            except error.HTTPError as e:
                try:
                    payload = json.loads(e.read().decode("utf-8", errors="replace"))
                except Exception:
                    payload = {"ok": False, "error": str(e)}
                self.last_error = str(e)
                return e.code, payload
            except Exception as e:
                self.online = False
                self.last_error = str(e)
                return 502, {"ok": False, "error": str(e), "nano_api": self.nano_api}

    def command_proxy(self, path: str, payload: dict[str, Any], timeout: float = 4.0) -> dict[str, Any]:
        code, result = self.proxy("POST", path, payload, timeout=timeout)
        if code != 200:
            return {
                "ok": False,
                "error": result.get("error", f"http_{code}") if isinstance(result, dict) else f"http_{code}",
                "nano_api": self.nano_api,
            }
        if isinstance(result, dict) and result.get("ok") is False:
            return result
        return {"ok": True, "proxy": result}

    def status(self) -> dict[str, Any]:
        now = time.monotonic()
        if self.status_cache and now - self.status_at < 0.45:
            payload = self.status_cache
            code = 200
        else:
            code, payload = self.proxy("GET", "/api/status", timeout=1.2)
        return {
            "ok": code == 200,
            "nano_api": self.nano_api,
            "online": code == 200,
            "mode": self.mode,
            "error": "" if code == 200 else self.last_error,
            "local_ips": local_ipv4_addresses(),
            "nano_status": payload if code == 200 else None,
        }

    def set_mode(self, mode: str, nano_api: str | None = None) -> dict[str, Any]:
        if mode not in {"sim", "real"}:
            return {"ok": False, "error": "invalid mode"}
        self.mode = mode
        if nano_api:
            self.nano_api = nano_api.rstrip("/")
        self.status_cache = {}
        self.status_at = 0.0
        return {"ok": True, "mode": self.mode, "nano_api": self.nano_api}

    def arm_movej(self, body: dict[str, Any]) -> dict[str, Any]:
        joints = body.get("joints")
        if not joints:
            joints = [body.get("j1", 0), body.get("j2", 331), body.get("j3", 4), body.get("j4", 0)]
        joints = [float(v) for v in joints[:4]]
        return self.command_proxy("/api/arm/movej", {
            "j1": int(joints[0]),
            "j2": int(joints[1]),
            "j3": int(joints[2]),
            "j4": int(joints[3]) if len(joints) > 3 else 0,
        })

    def arm_home(self) -> dict[str, Any]:
        return self.arm_movej({"joints": HOME_JOINTS})

    def arm_set_zero(self, body: dict[str, Any]) -> dict[str, Any]:
        global HOME_JOINTS
        result = self.command_proxy("/api/arm/set_zero", body or {"set_home": True})
        if result.get("ok") and body.get("set_home", True):
            joints = result.get("proxy", {}).get("joints") if isinstance(result.get("proxy"), dict) else None
            if not isinstance(joints, list):
                joints = [0, 0, 0, 0]
            HOME_JOINTS[:] = [int(v) for v in (joints + [0, 0, 0, 0])[:4]]
        return result

    def arm_jog_rel(self, body: dict[str, Any]) -> dict[str, Any]:
        joint = max(1, min(4, int(body.get("joint", 1))))
        direction = 1 if int(body.get("direction", 1)) >= 0 else -1
        steps = max(10, min(5000, int(body.get("steps", 300))))
        return self.command_proxy("/api/arm/jog_rel", {"joint": joint, "direction": direction, "steps": steps})

    def servo(self, body: dict[str, Any]) -> dict[str, Any]:
        addr = max(1, min(4, int(body.get("addr", 1))))
        angle = max(0.0, min(180.0, float(body.get("angle", 90))))
        return self.command_proxy("/api/servo", {"addr": addr, "angle": angle})


proxy = NanoProxy()


class Handler(BaseHTTPRequestHandler):
    server_version = "ArmPresetServer/1.0"

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/arm_preset_tool.html"):
            self._send_file(HTML_FILE, "text/html; charset=utf-8")
            return
        if path == "/api/local/status":
            self._json(200, proxy.status())
            return
        if path == "/api/status":
            self._proxy("GET", "/api/status")
            return
        if path == "/api/poses":
            self._proxy("GET", "/api/poses")
            return
        self._json(404, {"ok": False, "error": "not_found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._read_json()
        if path == "/api/system/discover":
            result = proxy.discover(
                port=int(body.get("port", 9090)),
                timeout=float(body.get("timeout", 0.35)),
                subnet=body.get("subnet") or None,
            )
            self._json(200, result)
            return
        if path == "/api/system/mode":
            self._json(200, proxy.set_mode(str(body.get("mode", "real")), body.get("nano_api")))
            return
        if path == "/api/system/set_nano":
            nano_api = str(body.get("nano_api", "")).strip().rstrip("/")
            if not nano_api.startswith(("http://", "https://")):
                self._json(400, {"ok": False, "error": "nano_api 必须以 http:// 或 https:// 开头"})
                return
            proxy.nano_api = nano_api
            proxy.online = False
            proxy.last_error = ""
            self._json(200, {"ok": True, "nano_api": proxy.nano_api})
            return

        if path == "/api/chassis/stop":
            self._json(200, proxy.command_proxy("/api/chassis/stop", {}))
            return
        if path == "/api/wheel/stop":
            self._json(200, proxy.command_proxy("/api/wheel/stop", {}))
            return
        if path == "/api/arm/movej":
            self._json(200, proxy.arm_movej(body))
            return
        if path == "/api/arm/home":
            self._json(200, proxy.arm_home())
            return
        if path == "/api/arm/set_zero":
            self._json(200, proxy.arm_set_zero(body))
            return
        if path == "/api/arm/jog_rel":
            self._json(200, proxy.arm_jog_rel(body))
            return
        if path == "/api/servo":
            self._json(200, proxy.servo(body))
            return
        if path in {"/api/arm/movetoxyz", "/api/arm/pose"}:
            self._json(200, proxy.command_proxy(path, body))
            return
        self._json(404, {"ok": False, "error": "not_found"})

    def _proxy(self, method: str, path: str, body: Any = None) -> None:
        code, payload = proxy.proxy(method, path, body)
        self._json(code, payload)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self._json(404, {"ok": False, "error": f"missing file: {path.name}"})
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code: int, payload: Any) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{time.strftime('%H:%M:%S')}] {self.address_string()} {fmt % args}")


def main() -> None:
    host = os.environ.get("ARM_PRESET_HOST", "127.0.0.1")
    port = int(os.environ.get("ARM_PRESET_PORT", "8091"))
    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print("=" * 58)
    print("AGV 机械臂预设辅助工具")
    print(f"页面: {url}")
    print(f"Nano API: {proxy.nano_api}")
    print("按 Ctrl+C 退出")
    print("=" * 58)
    try:
        webbrowser.open(url)
    except Exception:
        pass
    server.serve_forever()


if __name__ == "__main__":
    main()
