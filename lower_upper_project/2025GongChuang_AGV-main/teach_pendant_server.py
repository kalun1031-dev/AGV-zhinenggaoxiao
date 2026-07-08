#!/usr/bin/env python3
"""
AGV Web 示教系统服务器 v2.0 — SSH 直连版
==========================================
通过 SSH 连接 Jetson Nano，上传并启动 nano_agent.py 代理服务，
将所有硬件控制命令通过 HTTP 转发到 Nano 执行。

用法: python3 teach_pendant_server.py [端口]
默认端口: 8080

SSH 配置 (环境变量):
  AGV_SSH_HOST     — Nano IP (默认: 10.33.245.196)
  AGV_SSH_USER     — SSH 用户名 (默认: kalun)
  AGV_SSH_PASSWORD — SSH 密码，无默认值，需自行设置
  AGV_NANO_PORT    — Nano 代理端口 (默认: 9090)
"""

import json
import os
import sys
import time
import threading
import datetime
import urllib.request
import urllib.error

# ── Flask ─────────────────────────────────────────────────────────────────
from flask import Flask, request, jsonify, send_file

try:
    from flask_cors import CORS
    CORS_AVAILABLE = True
except ImportError:
    CORS_AVAILABLE = False

app = Flask(__name__, static_folder=None)
if CORS_AVAILABLE:
    CORS(app)

# ── Nano 代理配置 ─────────────────────────────────────────────────────
# 直连 Jetson USB IP，不需 SSH 隧道
NANO_HOST = os.environ.get("AGV_NANO_HOST", "192.168.137.2")
NANO_PORT = int(os.environ.get("AGV_NANO_PORT", 9090))
NANO_API = f"http://{NANO_HOST}:{NANO_PORT}"

# SSH 配置（仅用于自动启动 nano_agent，不用做通信）
SSH_HOST = os.environ.get("AGV_SSH_HOST", "192.168.137.2")
SSH_USER = os.environ.get("AGV_SSH_USER", "kalun")
SSH_PASSWORD = os.environ.get("AGV_SSH_PASSWORD", "")

# ── paramiko SSH ──────────────────────────────────────────────────────────
try:
    import paramiko
    PARAMIKO_AVAILABLE = True
except ImportError:
    PARAMIKO_AVAILABLE = False

# ===========================================================================
# SSH 管理器
# ===========================================================================
class SSHManager:
    """管理 Jetson Nano 的 SSH 连接和 nano_agent 生命周期"""

    def __init__(self):
        self.client = None
        self.sftp = None
        self.is_connected = False
        self.agent_running = False
        self._lock = threading.Lock()

    def connect(self):
        """建立 SSH 连接"""
        if not PARAMIKO_AVAILABLE:
            print("[SSH] paramiko 未安装，请执行: pip install paramiko")
            return False

        with self._lock:
            try:
                if self.client:
                    self.client.close()
                self.client = paramiko.SSHClient()
                self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                self.client.connect(
                    SSH_HOST, username=SSH_USER, password=SSH_PASSWORD,
                    timeout=10, allow_agent=False, look_for_keys=False
                )
                self.is_connected = True
                print(f"[SSH] 已连接到 {SSH_USER}@{SSH_HOST}")
                return True
            except Exception as e:
                self.is_connected = False
                print(f"[SSH] 连接失败: {e}")
                return False

    def disconnect(self):
        """断开 SSH 连接"""
        with self._lock:
            try:
                if self.client:
                    self.client.close()
            except:
                pass
            self.is_connected = False
            self.agent_running = False

    def upload_file(self, local_path, remote_path):
        """通过 SFTP 上传文件"""
        with self._lock:
            try:
                if not self.sftp:
                    self.sftp = self.client.open_sftp()
                self.sftp.put(local_path, remote_path)
                print(f"[SSH] 已上传 {local_path} → {remote_path}")
                return True
            except Exception as e:
                print(f"[SSH] 上传失败: {e}")
                return False

    def exec(self, command, timeout=30):
        """执行 SSH 命令"""
        with self._lock:
            try:
                stdin, stdout, stderr = self.client.exec_command(
                    command, timeout=timeout
                )
                out = stdout.read().decode().strip()
                err = stderr.read().decode().strip()
                return out, err
            except Exception as e:
                return "", str(e)

    def ensure_agent(self):
        """确保 nano_agent 在 Nano 上运行"""
        # 1. 检查 agent 进程
        out, err = self.exec("pgrep -f nano_agent.py")
        if out.strip():
            pid = out.strip().split('\n')[0]
            print(f"[Agent] nano_agent 已在运行 PID={pid}")
            self.agent_running = True
            return True

        # 2. 上传 nano_agent.py
        local_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "nano_agent.py"
        )
        if not os.path.isfile(local_path):
            print("[Agent] 本地 nano_agent.py 不存在")
            return False

        remote_path = f"/home/{SSH_USER}/nano_agent.py"
        self.upload_file(local_path, remote_path)
        self.exec(f"chmod +x {remote_path}")

        # 3. 启动 agent（后台）
        cmd = (
            f"cd /home/{SSH_USER} && "
            f"nohup python3 nano_agent.py {NANO_PORT} "
            f"> nano_agent.log 2>&1 &"
        )
        out, err = self.exec(cmd)
        time.sleep(2)

        # 4. 验证启动
        out, err = self.exec("pgrep -f nano_agent.py")
        if out.strip():
            self.agent_running = True
            print(f"[Agent] nano_agent 已启动 PID={out.strip().split(chr(10))[0]}")
            return True
        else:
            print(f"[Agent] 启动失败 (stderr: {err})")
            return False

    def restart_agent(self):
        """强制重启 nano_agent"""
        with self._lock:
            self.agent_running = False
            self.exec("pkill -9 -f nano_agent.py", timeout=5)
            time.sleep(2)
            try:
                if not self.sftp:
                    self.sftp = self.client.open_sftp()
            except:
                self.client.close()
                self.client = paramiko.SSHClient()
                self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                self.client.connect(SSH_HOST, username=SSH_USER, password=SSH_PASSWORD, timeout=10, allow_agent=False, look_for_keys=False)
                self.sftp = self.client.open_sftp()
            local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nano_agent.py")
            if os.path.isfile(local_path):
                try:
                    self.sftp.put(local_path, f"/home/{SSH_USER}/nano_agent.py")
                except:
                    pass
            self.exec(f"cd /home/{SSH_USER} && nohup python3 nano_agent.py {NANO_PORT} > nano_agent.log 2>&1 &", timeout=10)
            time.sleep(3)
            out, _ = self.exec("pgrep -f nano_agent.py")
            if out.strip():
                self.agent_running = True
                self.is_connected = True
                print(f"[Agent] 重启成功")
                return True
            print("[Agent] 重启失败")
            return False


# ===========================================================================
# Nano HTTP 代理
# ===========================================================================
class NanoProxy:
    """通过 HTTP 代理到 Nano 的 nano_agent"""

    def __init__(self):
        self._cache = {
            "car": {"x": 500, "y": 3800, "heading": 0, "reached": True, "rotate_reached": True},
            "arm": {"joints": [0, 0, 0, 0], "xyz": [0, 175, 199], "direction": 1},
            "servos": {"gripper": 215, "camera": 181, "tray3": 268, "tray4": 210},
        }
        self._cache_lock = threading.Lock()
        self._last_seq = 0

    def _request(self, method, path, data=None):
        """发送 HTTP 请求到 Nano agent"""
        url = f"{NANO_API}{path}"
        try:
            if method == "GET":
                req = urllib.request.Request(url)
            else:
                body = json.dumps(data).encode('utf-8') if data else b'{}'
                req = urllib.request.Request(url, data=body, method=method)
                req.add_header('Content-Type', 'application/json')

            with urllib.request.urlopen(req, timeout=8) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.URLError as e:
            return {"ok": False, "error": f"连接 Nano 失败: {e.reason}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def get(self, path):
        return self._request("GET", path)

    def post(self, path, data=None):
        return self._request("POST", path, data or {})

    # ── 状态缓存 ─────────────────────────────────────────────────
    def update_cache(self):
        """从 Nano 拉取最新状态，失败时保持旧缓存"""
        try:
            result = self.get("/api/status")
            if result and "car" in result:
                with self._cache_lock:
                    self._cache.update(result)
                return True
        except:
            pass
        return False

    def get_cached_status(self):
        """获取缓存的状态（供 Flask 路由使用）"""
        with self._cache_lock:
            return dict(self._cache)


# ===========================================================================
# 全局对象
# ===========================================================================
ssh = SSHManager()
nano = NanoProxy()

# ── 状态（与前端兼容） ──────────────────────────────────────────────────
class AppState:
    def __init__(self):
        self.teach_running = False
        self.teach_paused = False
        self.teach_step_index = -1
        self.state = "idle"
        self.fps = 0

state = AppState()


# ===========================================================================
# 示教程序引擎
# ===========================================================================
class TeachEngine:
    """示教程序录制与回放引擎"""

    def __init__(self):
        self.lock = threading.Lock()
        self.steps = []
        self.programs = {}
        self.current_index = -1
        self.running = False
        self.paused = False
        self.stop_request = threading.Event()
        self.pause_cond = threading.Condition()
        self._playback_thread = None
        self.programs_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "teach_programs"
        )
        os.makedirs(self.programs_dir, exist_ok=True)
        self._load_program_list()

    def _get_current_pose(self):
        """获取当前完整姿态作为步骤"""
        s = nano.get_cached_status()
        return {
            "type": "pose",
            "time": time.time(),
            "comment": f"步骤 {len(self.steps) + 1}",
            "chassis": {
                "x": s.get("car", {}).get("x", 500),
                "y": s.get("car", {}).get("y", 3800),
                "heading": s.get("car", {}).get("heading", 0),
            },
            "arm": {
                "joints": s.get("arm", {}).get("joints", [0, 0, 0, 0]),
                "xyz": s.get("arm", {}).get("xyz", [0, 175, 199]),
            },
            "servos": {
                "gripper": s.get("servos", {}).get("gripper", 215),
                "camera": s.get("servos", {}).get("camera", 181),
                "tray3": s.get("servos", {}).get("tray3", 268),
                "tray4": s.get("servos", {}).get("tray4", 210),
            },
            "speed_pct": 100,
        }

    def record_step(self, comment=None):
        step = self._get_current_pose()
        if comment:
            step["comment"] = comment
        with self.lock:
            self.steps.append(step)
            idx = len(self.steps) - 1
        return idx

    def update_step(self, index, data):
        with self.lock:
            if 0 <= index < len(self.steps):
                self.steps[index].update(data)
                return True
        return False

    def delete_step(self, index):
        with self.lock:
            if 0 <= index < len(self.steps):
                self.steps.pop(index)
                return True
        return False

    def clear_steps(self):
        with self.lock:
            self.steps.clear()
            self.current_index = -1

    def reorder_step(self, index, direction):
        """移动步骤：direction=1 下移, -1 上移"""
        with self.lock:
            target = index + direction
            if 0 <= index < len(self.steps) and 0 <= target < len(self.steps):
                self.steps[index], self.steps[target] = self.steps[target], self.steps[index]
                return True
        return False

    def goto_step(self, index):
        """移动到指定步骤的姿态"""
        with self.lock:
            if not (0 <= index < len(self.steps)):
                return False, "无效步骤"
            step = self.steps[index]
        if self.running:
            return False, "正在运行中"

        threading.Thread(target=self._execute_step, args=(step,), daemon=True).start()
        return True, "已发送"

    def get_steps(self):
        with self.lock:
            return list(self.steps)

    def get_step_count(self):
        with self.lock:
            return len(self.steps)

    # ── 播放控制 ──────────────────────────────────────────────────────
    def start_playback(self, loop=1):
        with self.lock:
            if not self.steps:
                return False, "没有可执行的步骤"
            if self.running:
                return False, "正在运行中"
            self.running = True
            self.paused = False
            self.current_index = -1
            self.stop_request.clear()

        self._playback_thread = threading.Thread(
            target=self._playback_loop, args=(loop,), daemon=True
        )
        self._playback_thread.start()
        return True, "开始运行"

    def stop_playback(self):
        self.stop_request.set()
        with self.pause_cond:
            self.paused = False
            self.pause_cond.notify_all()
        with self.lock:
            self.running = False
            self.paused = False
            self.current_index = -1
        state.teach_running = False
        state.teach_paused = False
        state.teach_step_index = -1
        state.state = "idle"
        # 发送停止到 Nano
        nano.post("/api/chassis/stop")
        return True

    def toggle_pause(self):
        with self.lock:
            if not self.running:
                return False
            self.paused = not self.paused
            state.teach_paused = self.paused
            if not self.paused:
                with self.pause_cond:
                    self.pause_cond.notify_all()
            state.state = "paused" if self.paused else "running"
        return True

    def _playback_loop(self, loop):
        with self.lock:
            steps = list(self.steps)
        total = len(steps)

        state.teach_running = True
        state.state = "running"

        for cycle in range(loop):
            for idx, step in enumerate(steps):
                if self.stop_request.is_set():
                    return

                with self.pause_cond:
                    while self.paused:
                        self.pause_cond.wait(0.5)
                        if self.stop_request.is_set():
                            return

                with self.lock:
                    self.current_index = idx
                state.teach_step_index = idx

                try:
                    self._execute_step(step)
                except Exception as e:
                    print(f"[ERR] 步骤 {idx+1} 失败: {e}")
                    state.state = "error"
                    time.sleep(1)
                    continue

                if idx < total - 1 and not self.stop_request.is_set():
                    time.sleep(0.3)

        with self.lock:
            self.running = False
            self.current_index = -1
        state.teach_running = False
        state.teach_paused = False
        state.teach_step_index = -1
        state.state = "idle"
        print("[OK] 示教回放完成")

    def _execute_step(self, step):
        """通过 Nano 代理执行一步"""
        # 底盘移动
        if "chassis" in step:
            ch = step["chassis"]
            if "heading" in ch and ch["heading"] is not None:
                nano.post("/api/chassis/rotate", {"angle": ch["heading"], "speed": 3})
                self._wait_arrive("rotate", 15)
            if "x" in ch and "y" in ch:
                nano.post("/api/chassis/abs", {"x": int(ch["x"]), "y": int(ch["y"]), "time": 2000})
                self._wait_arrive("car", 30)

        # 机械臂
        if "arm" in step:
            arm_data = step["arm"]
            if "joints" in arm_data and all(v is not None for v in arm_data["joints"][:3]):
                j = arm_data["joints"]
                nano.post("/api/arm/movej", {"j1": j[0], "j2": j[1], "j3": j[2]})
                time.sleep(0.5)
            elif "xyz" in arm_data and all(v is not None for v in arm_data["xyz"]):
                xyz = arm_data["xyz"]
                nano.post("/api/arm/movetoxyz", {"x": xyz[0], "y": xyz[1], "z": xyz[2]})
                time.sleep(0.5)

        # 舵机
        if "servos" in step:
            sv = step["servos"]
            if sv.get("gripper") is not None:
                nano.post("/api/servo", {"addr": 1, "angle": sv["gripper"]})
                time.sleep(0.2)
            if sv.get("camera") is not None:
                nano.post("/api/servo", {"addr": 2, "angle": sv["camera"]})
                time.sleep(0.1)

        # 等待
        if step.get("wait_ms"):
            ms = int(step["wait_ms"])
            for _ in range(ms // 100):
                if self.stop_request.is_set():
                    return
                time.sleep(0.1)

    def _wait_arrive(self, target, timeout):
        """等待底盘到达（通过状态缓存检测）"""
        start = time.time()
        while time.time() - start < timeout:
            if self.stop_request.is_set():
                return
            nano.update_cache()
            s = nano.get_cached_status()
            car = s.get("car", {})
            if target == "car" and car.get("reached"):
                return
            if target == "rotate" and car.get("rotate_reached"):
                return
            time.sleep(0.1)

    # ── 程序持久化 ────────────────────────────────────────────────────
    def save_program(self, name):
        with self.lock:
            if not self.steps:
                return False, "没有步骤可保存"
            data = {
                "name": name,
                "created": datetime.datetime.now().isoformat(),
                "steps": self.steps,
            }
            path = os.path.join(self.programs_dir, f"{name}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.programs[name] = list(self.steps)
            return True, f"已保存为 {name}"

    def load_program(self, name):
        path = os.path.join(self.programs_dir, f"{name}.json")
        if not os.path.isfile(path):
            return False, "程序不存在"
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        with self.lock:
            self.steps = data["steps"]
        return True, f"已加载 {name} ({len(data['steps'])} 步)"

    def _load_program_list(self):
        if os.path.isdir(self.programs_dir):
            for fname in os.listdir(self.programs_dir):
                if fname.endswith(".json"):
                    name = fname[:-5]
                    try:
                        with open(os.path.join(self.programs_dir, fname)) as f:
                            data = json.load(f)
                        self.programs[name] = data.get("steps", [])
                    except:
                        pass

    def list_programs(self):
        self._load_program_list()
        return list(self.programs.keys())

    def delete_program(self, name):
        path = os.path.join(self.programs_dir, f"{name}.json")
        if os.path.isfile(path):
            os.remove(path)
        self.programs.pop(name, None)


teach = TeachEngine()


# ===========================================================================
# 后台：状态轮询
# ===========================================================================
def _poll_loop():
    """每 200ms 拉取状态 + 健康检查（首次立即执行，之后每 5s）"""
    frames = 0
    last_time = time.time()
    last_health_check = -10  # 首次立即执行
    while True:
        # 状态拉取
        try:
            nano.update_cache()
        except:
            pass
        frames += 1
        elapsed = time.time() - last_time
        if elapsed >= 1.0:
            state.fps = int(frames / elapsed)
            frames = 0
            last_time = time.time()

        # 健康检查（首次立即，之后每 5 秒）
        now = time.time()
        if now - last_health_check >= 5.0:
            last_health_check = now

            # 检查 agent 是否活着
            agent_ok = False
            if ssh.is_connected and ssh.agent_running:
                try:
                    resp = urllib.request.urlopen(f"{NANO_API}/api/status", timeout=8)
                    if resp.getcode() == 200:
                        agent_ok = True
                except:
                    pass

            if agent_ok:
                # 底层检查：CH343 USB 是否还在
                out, _ = ssh.exec("ls /dev/ttyCH343* 2>/dev/null | wc -l")
                if out.strip() != "0":
                    continue  # 一切正常
                print("[健康] CH343 USB 掉线，重启 agent...")
                ssh.restart_agent()

            # SSH 断开或首次启动：尝试连接
            if PARAMIKO_AVAILABLE:
                if not ssh.is_connected:
                    print(f"[健康] 正在连接 {SSH_USER}@{SSH_HOST}...")
                    if ssh.connect():
                        ssh.ensure_agent()
                        # 等待 agent 就绪
                        for i in range(15):
                            result = nano.get("/api/status")
                            if result and "car" in result:
                                print("[健康] nano_agent 就绪")
                                state.connected = True
                                break
                            time.sleep(1)

        time.sleep(0.2)


# ===========================================================================
# Flask API — 前端兼容（保持 v1 所有端点不变）
# ===========================================================================

BASE = os.path.dirname(os.path.abspath(__file__))


@app.route("/")
def index():
    return send_file(os.path.join(BASE, "teach_pendant.html"))


# ── 状态 ──────────────────────────────────────────────────────────────
@app.route("/api/status")
def api_status():
    s = nano.get_cached_status()
    s["teach"] = {
        "running": state.teach_running,
        "paused": state.teach_paused,
        "step_index": state.teach_step_index,
    }
    s["state"] = state.state
    s["fps"] = state.fps
    s["connected"] = ("car" in s and "x" in s.get("car", {}))
    return jsonify(s)


# ── 底盘控制 → 代理到 Nano ────────────────────────────────────────────
@app.route("/api/chassis/move", methods=["POST"])
def api_chassis_move():
    data = request.get_json(force=True)
    mode = data.get("mode", "relative")
    path = "/api/chassis/abs" if mode == "absolute" else "/api/chassis/rel"
    result = nano.post(path, {
        "x": int(data.get("x", 0)),
        "y": int(data.get("y", 0)),
        "time": int(data.get("time", 500)),
    })
    return jsonify(result)


@app.route("/api/chassis/rotate", methods=["POST"])
def api_chassis_rotate():
    data = request.get_json(force=True)
    result = nano.post("/api/chassis/rotate", {
        "angle": float(data.get("angle", 0)),
        "speed": int(data.get("speed", 5)),
    })
    return jsonify(result)


@app.route("/api/chassis/stop", methods=["POST"])
def api_chassis_stop():
    nano.post("/api/chassis/stop")
    teach.stop_playback()
    return jsonify({"ok": True})


# ── 机械臂控制 → 代理到 Nano ──────────────────────────────────────────
@app.route("/api/arm/movej", methods=["POST"])
def api_arm_movej():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/movej", {
        "j1": int(data.get("j1", 0)),
        "j2": int(data.get("j2", 0)),
        "j3": int(data.get("j3", 0)),
        "vel": data.get("vel"),
        "acc": data.get("acc"),
    })
    return jsonify(result)


@app.route("/api/arm/movetoxyz", methods=["POST"])
def api_arm_movetoxyz():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/movetoxyz", {
        "x": float(data.get("x", 0)),
        "y": float(data.get("y", 175)),
        "z": float(data.get("z", 199)),
    })
    return jsonify(result)


@app.route("/api/arm/jog_start", methods=["POST"])
def api_arm_jog_start():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/jog_start", {
        "joint": int(data.get("joint", 1)),
        "direction": int(data.get("direction", 1)),
    })
    return jsonify(result)


@app.route("/api/arm/jog_stop", methods=["POST"])
def api_arm_jog_stop():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/jog_stop", {
        "joint": int(data.get("joint", 1)),
    })
    return jsonify(result)


@app.route("/api/arm/jog_rel", methods=["POST"])
def api_arm_jog_rel():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/jog_rel", {
        "joint": int(data.get("joint", 1)),
        "direction": int(data.get("direction", 1)),
        "steps": int(data.get("steps", 200)),
    })
    return jsonify(result)


@app.route("/api/arm/pose", methods=["POST"])
def api_arm_pose():
    data = request.get_json(force=True)
    result = nano.post("/api/arm/pose", {
        "name": data.get("name", "HOME"),
    })
    return jsonify(result)


@app.route("/api/arm/home", methods=["POST"])
def api_arm_home():
    result = nano.post("/api/arm/home")
    return jsonify(result)


# ── 舵机控制 → 代理到 Nano ────────────────────────────────────────────
@app.route("/api/servo", methods=["POST"])
def api_servo():
    data = request.get_json(force=True)
    result = nano.post("/api/servo", {
        "addr": int(data.get("addr", 1)),
        "angle": float(data.get("angle", 90)),
    })
    return jsonify(result)


@app.route("/api/servo/gripper", methods=["POST"])
def api_servo_gripper():
    data = request.get_json(force=True)
    action = int(data.get("action", 0))
    angles = {0: 258.0, 1: 215.0, 2: 100.0}
    angle = angles.get(action, 258.0)
    result = nano.post("/api/servo", {"addr": 1, "angle": angle})
    return jsonify(result)


# ── 示教编程（本地处理） ──────────────────────────────────────────────
@app.route("/api/teach/record", methods=["POST"])
def api_teach_record():
    data = request.get_json(force=True) or {}
    idx = teach.record_step(data.get("comment"))
    return jsonify({"ok": True, "index": idx, "count": teach.get_step_count()})


@app.route("/api/teach/steps")
def api_teach_steps():
    steps = teach.get_steps()
    return jsonify({
        "steps": steps,
        "count": len(steps),
        "running": state.teach_running,
        "paused": state.teach_paused,
        "current_index": state.teach_step_index,
    })


@app.route("/api/teach/step", methods=["POST"])
def api_teach_update_step():
    data = request.get_json(force=True)
    ok = teach.update_step(int(data.get("index", -1)), data.get("step", {}))
    return jsonify({"ok": ok})


@app.route("/api/teach/step/delete", methods=["POST"])
def api_teach_delete_step():
    data = request.get_json(force=True)
    ok = teach.delete_step(int(data.get("index", -1)))
    return jsonify({"ok": ok})


@app.route("/api/teach/clear", methods=["POST"])
def api_teach_clear():
    teach.clear_steps()
    return jsonify({"ok": True})


@app.route("/api/teach/reset_nano", methods=["POST"])
def api_teach_reset_nano():
    """一键重置 Nano agent（USB 掉线后恢复）"""
    ok = ssh.restart_agent()
    if not ok:
        # 如果 SSH 断了，先重连再重启
        if ssh.connect():
            ok = ssh.restart_agent()
    return jsonify({"ok": ok})


@app.route("/api/teach/run", methods=["POST"])
def api_teach_run():
    data = request.get_json(force=True) or {}
    ok, msg = teach.start_playback(int(data.get("loop", 1)))
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/teach/stop", methods=["POST"])
def api_teach_stop():
    teach.stop_playback()
    return jsonify({"ok": True})


@app.route("/api/teach/pause", methods=["POST"])
def api_teach_pause():
    ok = teach.toggle_pause()
    return jsonify({"ok": ok})


@app.route("/api/teach/step/reorder", methods=["POST"])
def api_teach_reorder():
    """步骤排序：direction=1 下移, -1 上移"""
    data = request.get_json(force=True)
    index = int(data.get("index", -1))
    direction = int(data.get("direction", 0))
    ok = teach.reorder_step(index, direction)
    return jsonify({"ok": ok})


@app.route("/api/teach/goto", methods=["POST"])
def api_teach_goto():
    """前往指定步骤的姿态"""
    data = request.get_json(force=True)
    index = int(data.get("index", -1))
    ok, msg = teach.goto_step(index)
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/teach/save", methods=["POST"])
def api_teach_save():
    data = request.get_json(force=True)
    ok, msg = teach.save_program(data.get("name", f"program_{int(time.time())}"))
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/teach/load", methods=["POST"])
def api_teach_load():
    data = request.get_json(force=True)
    ok, msg = teach.load_program(data.get("name", ""))
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/teach/programs")
def api_teach_programs():
    return jsonify({"programs": teach.list_programs()})


@app.route("/api/teach/program/delete", methods=["POST"])
def api_teach_delete_program():
    data = request.get_json(force=True)
    teach.delete_program(data.get("name", ""))
    return jsonify({"ok": True})


# ── 配置查询 → 代理到 Nano ────────────────────────────────────────────
@app.route("/api/navpoints")
def api_nav_points():
    result = nano.get("/api/navpoints")
    return jsonify(result)


@app.route("/api/poses")
def api_poses():
    result = nano.get("/api/poses")
    return jsonify(result)


# ── 摄像头画面 → 代理到 Nano 桥接服务器 ──────────────────────────────
@app.route("/api/camera")
def api_camera():
    try:
        resp = urllib.request.urlopen(
            f"http://{SSH_HOST}:5000/api/camera", timeout=3
        )
        return resp.read(), 200, {"Content-Type": "image/jpeg"}
    except:
        return jsonify({"error": "camera unavailable"}), 503


# ===========================================================================
# 启动
# ===========================================================================
def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 8080))

    # 状态轮询 + 健康检查（自动完成 SSH 连接和 agent 管理）
    t = threading.Thread(target=_poll_loop, daemon=True)
    t.start()

    print("=" * 50)
    print("  AGV Web 示教系统 v2.0")
    print("  SSH 直连版")
    print("=" * 50)
    print(f"  地址: http://<本机IP>:{port}")
    print(f"  Nano: {SSH_USER}@{SSH_HOST} (端口 {NANO_PORT})")
    print(f"  健康检查已启动，自动连接 Nano...")
    print(f"  Ctrl+C 停止")
    print("=" * 50)
    print()

    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)


if __name__ == "__main__":
    main()
