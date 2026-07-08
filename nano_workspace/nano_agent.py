#!/usr/bin/env python3
"""
AGV Nano Agent v1.2 — 修复关节映射
ZDT地址映射: addr1=J1底座, addr2=J2大臂(57步进,方向反转), addr3=J3小臂, addr4=J4末端
"""
import sys, os, json, time, threading, glob
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

AGV_PATH = os.path.expanduser("~/agv_上位机")
if os.path.isdir(AGV_PATH):
    sys.path.insert(0, AGV_PATH)
    upper = os.path.join(AGV_PATH, "上位机")
    if os.path.isdir(upper):
        sys.path.insert(0, upper)
else:
    alt = os.path.expanduser("~/小车/上位机/国赛")
    if os.path.isdir(alt):
        sys.path.insert(0, alt)
    else:
        print(f"[ERR] AGV dir not found: {AGV_PATH}")
        sys.exit(1)


def _sort_ports(ports):
    return sorted(ports, key=lambda p: int(p.split("USB")[1]))


# ── 端口检测（优先环境变量） ──────────────────────────────
_tty_ports = sorted(glob.glob("/dev/ttyUSB*"))
_env_stm32 = os.environ.get("AGV_STM32_PORT", "")
if _env_stm32 and os.path.exists(_env_stm32):
    os.environ["AGV_STM32_PORT"] = _env_stm32
    print(f"[nano_agent] STM32 -> {_env_stm32} (env)")
elif _tty_ports:
    os.environ["AGV_STM32_PORT"] = _tty_ports[0]
    print(f"[nano_agent] STM32 -> {_tty_ports[0]}")
else:
    print("[nano_agent] 未检测到 STM32")

_initial_ports = _sort_ports(glob.glob("/dev/ttyCH343USB*"))
_env_m = {i: os.environ.get(f"AGV_PORT_M{i}", "") for i in range(1, 5)}
for i in range(1, 5):
    if _env_m[i] and os.path.exists(_env_m[i]):
        os.environ[f"AGV_PORT_M{i}"] = _env_m[i]
        print(f"[nano_agent] 电机{i} -> {_env_m[i]} (env)")
    elif i - 1 < len(_initial_ports):
        os.environ[f"AGV_PORT_M{i}"] = _initial_ports[i - 1]
        print(f"[nano_agent] 电机{i} -> {_initial_ports[i - 1]}")

try:
    from stm32 import STM32Controller
    from robocal import RoboArm, MotionParams
    from model import GLOBAL_MODEL as gMODEL
    import ZDT as zdt
    import serial as _serial

    print("[OK] AGV 模块导入成功")
except Exception as e:
    print(f"[ERR] 导入失败: {e}")
    sys.exit(1)

# ── 全局状态 ──────────────────────────────────────────
NAV_POINTS = {
    "P0_Start": {"x": 500, "y": 3800},
    "P1_Cross": {"x": 1200, "y": 2200},
    "P2_E": {"x": 2200, "y": 3300},
    "P3_D": {"x": 3000, "y": 2200},
    "P4_A": {"x": 3900, "y": 3400},
    "P5_B": {"x": 3900, "y": 600},
    "P6_C": {"x": 700, "y": 600},
}
ARM_POSES = ["HOME", "SEARCH", "PICK_READY", "PICK", "LIFT", "PLACE"]
HOME_JOINTS = [2900, -1169, -2796, 2100]
HOME_SERVOS = {1: 180, 2: 180, 3: 180, 4: 180}
VOICE_STATUS_PATH = Path(os.environ.get("AGV_VOICE_STATUS", "/tmp/agv_voice_status.json"))


def voice_status():
    try:
        return json.loads(VOICE_STATUS_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "online": False,
            "enabled": True,
            "port": "",
            "error": f"voice_agent not running: {exc}",
        }

# ZDT地址映射: buttons J1/J2/J3/J4 -> ZDT motor addresses 1/2/3/4
# addr2 = 57步进电机(大臂), 方向反转 -> 代码中 -j2
# addr4 = J4 末端 tilt
J4CLK_NORMAL = 3579  # robocal.py J4clk_normal
J4CLK_TILTED = 4779  # robocal.py J4clk_tilted

arm_lock = threading.Lock()
chassis_lock = threading.Lock()

print("[nano_agent] 初始化 STM32...")
stm = STM32Controller()

print("[nano_agent] 初始化 机械臂...")
arm = RoboArm()


def _zdt_receive_loop():
    while True:
        try:
            with arm_lock:
                zdt.Receive()
        except Exception:
            pass
        time.sleep(0.01)


threading.Thread(target=_zdt_receive_loop, daemon=True).start()

car_x, car_y, car_heading = 500, 3800, 0.0
servo_angles = [215.0, 180.6, 268.0, 210.0]
# 轮子电机位置追踪 (M1/M2/M3/M4)
wheel_positions = [0, 0, 0, 0]


def _raw_motor_clk_to_joints(raw):
    values = (list(raw) + [0, 0, 0, 0])[:4]
    return [int(values[0]), -int(values[1]), int(values[2]), int(values[3])]


def _pos_control_signed(addr, target, vel, acc, reverse=False):
    value = -int(target) if reverse else int(target)
    zdt.Emm_V5_Pos_Control(addr, 1 if value < 0 else 0, vel, acc, abs(value), 1, 1)


def _move_four_joints(j1, j2, j3, j4, velacc):
    # Four-axis preset replay must address the physical ports directly:
    # M1/J1 -> addr1, M2/J2 -> addr2, M3/J3 -> addr3, M4/J4 -> addr4.
    # J2 is wired with reversed direction, so its target is negated here.
    _pos_control_signed(1, j1, velacc[0][0], velacc[0][1])
    time.sleep(0.003)
    _pos_control_signed(2, j2, velacc[1][0], velacc[1][1], reverse=True)
    time.sleep(0.003)
    _pos_control_signed(3, j3, velacc[2][0], velacc[2][1])
    time.sleep(0.003)
    _pos_control_signed(4, j4, velacc[3][0], velacc[3][1])
    time.sleep(0.005)
    zdt.Emm_V5_Synchronous_motion(0)


# 从硬件读取初始关节位置（避免启动时电机跳零）
def _init_arm_positions():
    time.sleep(0.5)
    with arm_lock:
        try:
            return _raw_motor_clk_to_joints(zdt.Motor_CLK)
        except Exception:
            return [0, 0, 0, 0]

arm_positions = _init_arm_positions()
print(f"[nano_agent] 初始关节位置: {arm_positions}")
_status_lock = threading.Lock()


def _read_hardware_status():
    try:
        stm.Data_Receive()
    except Exception:
        pass
    with arm_lock:
        try:
            joints = _raw_motor_clk_to_joints(zdt.Motor_CLK)
        except Exception:
            joints = [0, 0, 0, 0]
    try:
        car_reached = bool(gMODEL.isCarReached.get())
    except Exception:
        car_reached = True
    try:
        rotate_reached = bool(gMODEL.isRotateReached.get())
    except Exception:
        rotate_reached = True
    return joints, car_reached, rotate_reached


def _move_with_retry(fn, *args, **kwargs):
    for attempt in range(3):
        try:
            return fn(*args, **kwargs)
        except (IOError, OSError, _serial.SerialException) as e:
            print(f"[retry] attempt {attempt + 1}: {e}")
            time.sleep(1.5)
            _ensure_motor_ports(wait=True)
            time.sleep(0.5)
    return None


_last_ch343_ports = []
_motor_ports_lock = threading.Lock()


def _serial_matches_port(addr, port):
    try:
        ser = zdt._ser.get(addr)
        if not ser or not ser.is_open:
            return False
        if getattr(ser, "port", None) != port:
            return False
        fd_stat = os.fstat(ser.fileno())
        path_stat = os.stat(port)
        return fd_stat.st_rdev == path_stat.st_rdev
    except Exception:
        return False


def _ensure_motor_ports(wait=False):
    global _last_ch343_ports
    with _motor_ports_lock:
        ports = _sort_ports(glob.glob("/dev/ttyCH343USB*"))
        if not ports and wait:
            for _ in range(20):
                time.sleep(0.5)
                ports = _sort_ports(glob.glob("/dev/ttyCH343USB*"))
                if ports:
                    break
        if not ports:
            _last_ch343_ports = []
            return False

        ports_ok = ports == _last_ch343_ports
        for addr in range(1, 5):
            expected = ports[addr - 1] if addr - 1 < len(ports) else None
            if expected and not _serial_matches_port(addr, expected):
                ports_ok = False
                break
        if ports_ok:
            return True

        _last_ch343_ports = list(ports)
        print(f"[port] CH343 -> {ports}")
        for addr in range(1, 5):
            try:
                if addr in zdt._ser and zdt._ser[addr] and zdt._ser[addr].is_open:
                    try:
                        zdt._ser[addr].close()
                    except Exception:
                        pass
            except Exception:
                pass
            if addr - 1 < len(ports):
                try:
                    s = _serial.Serial(ports[addr - 1], baudrate=115200, timeout=0.5)
                    with zdt._ser_locks[addr]:
                        zdt._ser[addr] = s
                    try:
                        zdt.Emm_V5_En_Control(addr, 1, 0)
                    except Exception:
                        pass
                    print(f"[port] 电机{addr} -> {ports[addr - 1]}")
                except Exception as e:
                    print(f"[port] 电机{addr} 失败: {e}")
        return True


def _motor_port_monitor():
    while True:
        try:
            _ensure_motor_ports(wait=False)
        except Exception as e:
            print(f"[port] monitor error: {e}")
        time.sleep(2.0)


# =====================================================================
# HTTP Handler
# =====================================================================
class NanoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            self._handle_get_status()
        elif path == "/api/voice/status":
            self._json(200, voice_status())
        elif path == "/api/navpoints":
            self._json(200, {"points": NAV_POINTS})
        elif path == "/api/poses":
            self._json(200, {"poses": ARM_POSES})
        else:
            self._json(404, {"error": "not_found"})

    def _handle_get_status(self):
        joints, car_reached, rotate_reached = _read_hardware_status()
        with _status_lock:
            cx, cy, ch = car_x, car_y, car_heading
            sv = list(servo_angles)
            wp = list(wheel_positions)
        j4 = joints[3] if len(joints) > 3 else 0
        self._json(
            200,
            {
                "car": {
                    "x": cx, "y": cy, "heading": ch,
                    "reached": car_reached, "rotate_reached": rotate_reached,
                },
                "arm": {"joints": [joints[0], joints[1], joints[2], j4]},
                "servos": {
                    "gripper": round(sv[0], 1), "camera": round(sv[1], 1),
                    "tray3": round(sv[2], 1), "tray4": round(sv[3], 1),
                },
                "wheels": wp,
                "voice": voice_status(),
                "connected": True,
            },
        )

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        handlers = {
            "/api/chassis/rel": self._chassis_rel,
            "/api/chassis/abs": self._chassis_abs,
            "/api/chassis/rotate": self._chassis_rotate,
            "/api/chassis/stop": self._chassis_stop,
            "/api/wheel/jog": self._wheel_jog,
            "/api/wheel/stop": self._wheel_stop,
            "/api/arm/movej": self._arm_movej,
            "/api/arm/movetoxyz": self._arm_movetoxyz,
            "/api/arm/jog_rel": self._arm_jog_rel,
            "/api/arm/pose": self._arm_pose,
            "/api/arm/home": self._arm_home,
            "/api/arm/set_zero": self._arm_set_zero,
            "/api/servo": self._servo,
            "/api/light": self._light,
        }
        handler = handlers.get(path)
        if handler:
            try:
                handler(body)
            except Exception as e:
                self._json(500, {"ok": False, "error": str(e)})
        else:
            self._json(404, {"ok": False, "error": "not_found"})

    # ── 底盘 ──
    def _chassis_rel(self, body):
        x, y, t = int(body.get("x", 0)), int(body.get("y", 0)), int(body.get("time", 500))
        with chassis_lock:
            stm.CarMove_Rel([x, y, max(1, t // 100)])
        with _status_lock:
            global car_x, car_y
            import math
            rad = math.radians(car_heading)
            car_x += int(x * math.cos(rad) - y * math.sin(rad))
            car_y += int(x * math.sin(rad) + y * math.cos(rad))
        self._json(200, {"ok": True})

    def _chassis_abs(self, body):
        x, y, t = int(body.get("x", 500)), int(body.get("y", 3800)), int(body.get("time", 1000))
        with chassis_lock:
            stm.CarMove_Abs([x, y, max(1, t // 100)])
        with _status_lock:
            global car_x, car_y
            car_x, car_y = x, y
        self._json(200, {"ok": True})

    def _chassis_rotate(self, body):
        angle = int(float(body.get("angle", 0)))
        speed = max(20, min(120, int(body.get("speed", 55))))
        angle = max(-180, min(180, angle))
        cmd = bytes([0x39, 0x61, angle & 0xFF, (angle >> 8) & 0xFF, speed & 0xFF, 0, 0, 0, 0xFF])
        with chassis_lock:
            try:
                stm._write(cmd)
            except Exception as e:
                self._json(500, {"ok": False, "error": f"rotate_write_failed: {e}"})
                return
        self._json(200, {"ok": True, "angle": angle, "speed": speed})

    def _chassis_stop(self, body):
        with chassis_lock:
            try:
                zdt.Emm_V5_Stop_Now(0, 0)
            except Exception:
                pass
            try:
                stm._write(bytes([0x39, 0x24, 0, 0, 0, 0, 0, 0, 0xFF]))
            except Exception:
                pass
        self._json(200, {"ok": True})

    # ── 轮子电机独立控制(STM32 0x23单轮/0x24全部停止) ──
    def _wheel_jog(self, body):
        motor = int(body.get("motor", 1))
        direction = int(body.get("direction", 1))
        if motor < 1 or motor > 4:
            self._json(400, {"ok": False, "error": "invalid_motor"})
            return
        direction = 1 if direction >= 0 else -1
        speed = int(body.get("speed", 200))
        speed_rpm = max(5, min(120, speed // 8)) * direction  # 5~120 RPM, 带方向
        cmd = bytes([0x39, 0x23, motor & 0xFF,
                     speed_rpm & 0xFF, (speed_rpm >> 8) & 0xFF,
                     0, 0, 0, 0xFF])
        with chassis_lock:
            try:
                stm._write(cmd)
            except Exception as e:
                self._json(500, {"ok": False, "error": f"wheel_write_failed: {e}"})
                return
        global wheel_positions
        idx = motor - 1
        wheel_positions[idx] += speed_rpm
        self._json(200, {"ok": True, "pos": wheel_positions[idx], "rpm": speed_rpm})

    def _wheel_stop(self, body):
        cmd = bytes([0x39, 0x24, 0, 0, 0, 0, 0, 0, 0xFF])
        with chassis_lock:
            try:
                stm._write(cmd)
            except Exception as e:
                self._json(500, {"ok": False, "error": f"wheel_stop_failed: {e}"})
                return
        self._json(200, {"ok": True})

    def _light(self, body):
        state = int(body.get("state", 0))
        state = max(0, min(4, state))
        with chassis_lock:
            try:
                stm.LED_En(state)
            except Exception as e:
                self._json(500, {"ok": False, "error": f"light_failed: {e}"})
                return
        self._json(200, {"ok": True, "state": state})

    # ── 机械臂 movej (示教姿态回放) ──
    def _movej_internal(self, body):
        global arm_positions
        joints = body.get("joints")
        if isinstance(joints, list):
            values = (joints + [0, 0, 0, arm_positions[3]])[:4]
            j1, j2, j3, j4 = [int(v) for v in values]
        else:
            j1 = int(body.get("j1", 0))
            j2 = int(body.get("j2", 0))
            j3 = int(body.get("j3", 0))
            j4 = int(body.get("j4", arm_positions[3]))
        vel, acc = body.get("vel", 1200), body.get("acc", 100)
        velacc = [[vel, acc], [800, 80], [800, 80], [800, 80]]
        with arm_lock:
            _ensure_motor_ports()
            _move_four_joints(j1, j2, j3, j4, velacc)
            arm_positions = [j1, j2, j3, j4]

    def _arm_movej(self, body):
        self._movej_internal(body)
        self._json(200, {"ok": True})

    def _arm_movetoxyz(self, body):
        global arm_positions
        x, y, z = float(body.get("x", 0)), float(body.get("y", 175)), float(body.get("z", 199))
        vel, acc = body.get("vel", 1200), body.get("acc", 100)
        velacc = [[vel, acc], [800, 80], [800, 80]]
        with arm_lock:
            _ensure_motor_ports()
            _move_with_retry(arm.MoveP_AccDec, x, y, z, velacc)
            try:
                j1, j2, j3 = arm.pos_cal_global(x, y, z)
                arm_positions = [j1, j2, j3, arm_positions[3]]
            except Exception:
                pass
        self._json(200, {"ok": True})

    # ── 点动 ──
    def _arm_jog_rel(self, body):
        joint = int(body.get("joint", 1))
        direction = int(body.get("direction", 1))
        steps = int(body.get("steps", 600))
        if joint < 1 or joint > 4:
            self._json(400, {"ok": False, "error": "invalid_joint"})
            return

        global arm_positions

        # J1/J2/J3/J4: 全部支持，映射到 ZDT addr1/addr2/addr3/addr4。
        idx = joint - 1  # 0=J1, 1=J2, 2=J3, 3=J4
        arm_positions[idx] += direction * steps

        velacc = [[3000, 200], [800, 80], [800, 80], [800, 80]]
        with arm_lock:
            _ensure_motor_ports()
            try:
                _move_four_joints(*arm_positions, velacc)
                self._json(200, {"ok": True})
            except Exception as e:
                self._json(500, {"ok": False, "error": str(e)})

    # ── 姿态 ──
    def _arm_pose(self, body):
        name = body.get("name", "HOME")
        if name == "HOME":
            self._movej_internal({"joints": HOME_JOINTS})
            self._set_home_servos()
            self._json(200, {"ok": True})
            return
        pose_map = {
            "HOME": (0, 175, 199), "SEARCH": (0, 298, 155),
            "PICK_READY": (0, 289, 234), "PICK": (0, 350, 185),
            "LIFT": (0, 175, 199), "PLACE": (0, 289, 210),
        }
        pulse_map = {
            "HOME": [0, 331, 4], "SEARCH": [0, 3918, 1981],
            "PICK_READY": [0, 3179, 3072], "PICK": [0, 4378, 4151],
            "LIFT": [0, 331, 4], "PLACE": [0, 3310, 2569],
        }
        if name not in pose_map:
            self._json(400, {"ok": False, "error": "unknown_pose"})
            return
        x, y, z = pose_map[name]
        velacc = [[1200, 100], [800, 80], [800, 80]]
        with arm_lock:
            _ensure_motor_ports()
            _move_with_retry(arm.MoveP_AccDec, x, y, z, velacc)
            global arm_positions
            if name in pulse_map:
                arm_positions = list(pulse_map[name]) + [arm_positions[3]]
        self._json(200, {"ok": True})

    def _arm_home(self, body):
        self._movej_internal({"joints": HOME_JOINTS})
        self._set_home_servos()
        self._json(200, {"ok": True})

    def _arm_set_zero(self, body):
        global arm_positions
        set_home = bool(body.get("set_home", True))
        with arm_lock:
            _ensure_motor_ports()
            for addr in range(1, 5):
                zdt.Emm_V5_Reset_CurPos_To_Zero(addr)
                time.sleep(0.03)
            try:
                zdt.Motor_CLK[:] = [0, 0, 0, 0]
            except Exception:
                pass
            arm_positions = [0, 0, 0, 0]
            if set_home:
                HOME_JOINTS[:] = [0, 0, 0, 0]
        self._json(200, {"ok": True, "joints": arm_positions, "home_joints": list(HOME_JOINTS)})

    def _set_home_servos(self):
        global servo_angles
        with chassis_lock:
            for addr, angle in HOME_SERVOS.items():
                stm.Servo_Move(addr, angle)
                servo_angles[addr - 1] = angle

    # ── 舵机 ──
    def _servo(self, body):
        addr = int(body.get("addr", 1))
        angle = float(body.get("angle", 90))
        if addr < 1 or addr > 4:
            self._json(400, {"ok": False, "error": "invalid_addr"})
            return
        with chassis_lock:
            stm.Servo_Move(addr, angle)
        with _status_lock:
            global servo_angles
            servo_angles[addr - 1] = angle
        self._json(200, {"ok": True})

    # ── 工具 ──
    def _json(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


# =====================================================================
def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9090
    HTTPServer.allow_reuse_address = True
    for attempt in range(5):
        try:
            server = HTTPServer(("0.0.0.0", port), NanoHandler)
            break
        except OSError as e:
            if "Address already in use" in str(e) and attempt < 4:
                print(f"[nano_agent] port {port} busy, retry {attempt + 1}/5")
                time.sleep(2)
            else:
                raise
    print(f"[nano_agent] 启动成功, 监听端口 {port}")
    threading.Thread(target=_motor_port_monitor, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[nano_agent] 关闭")
        server.server_close()


if __name__ == "__main__":
    main()
