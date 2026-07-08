#!/usr/bin/env python3
"""
STM32 串口通信模块 — 与下位机通信控制底盘和机械臂
"""
import time
import threading
import serial
import serial.tools.list_ports


# ── 指令协议 ──────────────────────────────────────────────────
# 下位机 jetson.c 接收 9 字节二进制帧:
#   0x39, cmd, data0..data5, 0xFF

CMD_MOVE    = "MOVE"
CMD_STOP    = "STOP"
CMD_ARM     = "ARM"
CMD_GRIPPER = "GRIPPER"
CMD_PUMP    = "PUMP"
CMD_LIFT    = "LIFT"
CMD_STATUS  = "STATUS"


class STM32Controller:
    """STM32 串口控制器"""

    def __init__(self, port=None, baud=115200, timeout=0.5):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser = None
        self._lock = threading.Lock()
        self.connected = False
        self._recv_thread = None
        self._running = False
        self.last_status = ""

        # 自动检测串口
        if port is None:
            self.port = self._auto_detect_port()

        if self.port:
            self.connect()

    def _auto_detect_port(self):
        """自动检测 STM32 串口 (CH340)"""
        ports = list(serial.tools.list_ports.comports())
        # 优先 CH340 / USB 转串口
        for p in ports:
            if "CH340" in p.description or "USB" in p.description:
                return p.device
        # 取第一个可用串口
        for p in ports:
            return p.device
        return None

    def connect(self):
        try:
            self.ser = serial.Serial(
                self.port, self.baud,
                timeout=self.timeout,
                write_timeout=1
            )
            self.connected = True
            self._running = True
            self._recv_thread = threading.Thread(
                target=self._recv_loop, daemon=True
            )
            self._recv_thread.start()
            return True
        except Exception as e:
            self.connected = False
            return False

    def close(self):
        self._running = False
        if self._recv_thread:
            self._recv_thread.join(timeout=2)
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
        self.connected = False

    def send(self, cmd: str, *params):
        """发送指令到下位机"""
        if not self.connected or not self.ser:
            return False
        payload = f"{cmd}:{','.join(str(p) for p in params)}\n"
        with self._lock:
            try:
                self.ser.write(payload.encode())
                return True
            except Exception:
                self.connected = False
                return False

    def send_raw(self, data: bytes):
        """发送原始数据"""
        if not self.connected or not self.ser:
            return False
        with self._lock:
            try:
                self.ser.write(data)
                return True
            except Exception:
                self.connected = False
                return False

    def _send_frame(self, cmd: int, *data):
        body = [int(x) & 0xFF for x in data[:6]]
        body.extend([0] * (6 - len(body)))
        return self.send_raw(bytes([0x39, cmd & 0xFF, *body, 0xFF]))

    @staticmethod
    def _u16_le(value):
        value = max(0, min(65535, int(value)))
        return value & 0xFF, (value >> 8) & 0xFF

    @staticmethod
    def _i16_le(value):
        value = max(-32768, min(32767, int(value))) & 0xFFFF
        return value & 0xFF, (value >> 8) & 0xFF

    def _recv_loop(self):
        """接收线程 — 读取下位机返回状态"""
        buf = b""
        while self._running and self.ser:
            try:
                if self.ser.in_waiting > 0:
                    chunk = self.ser.read(self.ser.in_waiting)
                    buf += chunk
                    if b"\n" in buf:
                        lines = buf.split(b"\n")
                        buf = lines[-1]
                        for line in lines[:-1]:
                            self.last_status = line.decode("utf-8", errors="replace").strip()
                else:
                    time.sleep(0.01)
            except Exception:
                self.connected = False
                break

    # ── 高级控制接口 ───────────────────────────────────────────

    def move_to(self, x: float, y: float):
        """移动到底盘坐标 (mm)"""
        xl, xh = self._u16_le(x)
        yl, yh = self._u16_le(y)
        return self._send_frame(0x21, xl, xh, yl, yh, 30)

    def stop(self):
        """紧急停止"""
        return self._send_frame(0x24)

    def set_arm(self, j1: float, j2: float, j3: float, j4: float):
        """设置机械臂关节角度"""
        ok = True
        for addr, angle in enumerate((j1, j2, j3, j4), 1):
            ang10 = int(round(float(angle) * 10.0))
            al, ah = self._u16_le(ang10)
            ok = self._send_frame(0x41, addr, al, ah) and ok
            time.sleep(0.01)
        return ok

    def set_gripper(self, angle: float):
        """设置夹爪角度 0~180"""
        return self.send(CMD_GRIPPER, angle)

    def set_pump(self, on: bool):
        """吸泵开关"""
        return self.send(CMD_PUMP, "on" if on else "off")

    def set_lift(self, height: float):
        """升降台高度 (mm)"""
        return self.send(CMD_LIFT, height)

    def request_status(self):
        """请求下位机状态"""
        return self.send(CMD_STATUS)
