import time
import serial
import os
from model import GLOBAL_MODEL as gMODEL
import threading

class STM32Controller:
    def __init__(self):
        self.stm32 = None
        self.buffer = bytearray()
        self.lock = threading.Lock()

        try:
            if gMODEL.platform == 0:  # Windows
                self.stm32 = serial.Serial('COM3', baudrate=115200, timeout=1)
            elif gMODEL.platform == 1:  # Linux
                port = os.environ.get("AGV_STM32_PORT", "/dev/ttyUSB1")
                self.stm32 = serial.Serial(port, 115200, timeout=1)
            print(f"[STM32] 串口打开成功: {port if gMODEL.platform == 1 else 'COM3'}")
        except Exception as e:
            print(f"[STM32] 串口不可用 ({e}), STM32 命令将静默跳过")

    def _write(self, cmd):
        if self.stm32 is None:
            return
        try:
            with self.lock:
                self.stm32.write(cmd)
        except:
            pass

    def Data_Receive(self):
        if self.stm32 is None:
            return
        data = None
        try:
            with self.lock:
                available = self.stm32.in_waiting
        except:
            return
        if available:
            try:
                with self.lock:
                    data = self.stm32.read(available)
            except:
                return
        if data:
            hex_data = ' '.join(f'{byte:02X}' for byte in data)
            print(f"Received stm32 data (HEX): {hex_data}")
            self.buffer += data
        while len(self.buffer) >= 4:
            before_len = len(self.buffer)
            idx = 0
            while idx <= len(self.buffer) - 4:
                processed = False
                # 到位信号
                if (self.buffer[idx] == 0x39 and idx + 4 <= len(self.buffer)
                        and self.buffer[idx + 1] == 0xFF
                        and self.buffer[idx + 2] == 0xFF
                        and self.buffer[idx + 3] == 0x39):
                    gMODEL.isCarReached.set(1)
                    idx += 4
                    processed = True
                # 旋转到位
                if not processed and (self.buffer[idx] == 0x40 and idx + 4 <= len(self.buffer)
                        and self.buffer[idx + 1] == 0xFF
                        and self.buffer[idx + 2] == 0xFF
                        and self.buffer[idx + 3] == 0x40):
                    gMODEL.isRotateReached.set(1)
                    idx += 4
                    processed = True
                # 校准状态确认 (注释)
                if not processed and idx + 4 <= len(self.buffer):
                    if (self.buffer[idx] == 0x93 and self.buffer[idx + 1] == 0x11
                            and self.buffer[idx + 3] == 0xFF):
                        idx += 4
                        processed = True
                if not processed:
                    if idx >= len(self.buffer):
                        break
                    idx += 1
            self.buffer = self.buffer[idx:]
            if len(self.buffer) == before_len:
                break

    # ===== 舵机控制 =====
    def Servo_Move(self, addr, angle):
        if self.stm32 is None:
            return
        ang10 = int(angle * 10)
        cmd = bytes([0x39, 0x41, addr, ang10 & 0xFF, (ang10 >> 8) & 0xFF, 0, 0, 0, 0xFF])
        self._write(cmd)

    def Gripper_En(self, state):
        """夹爪使能: 1=闭合, 0=松开, 2=半开"""
        self.Servo_Move(1, 215.0 if state == 1 else 100.0 if state == 2 else 258.0)

    def Servo2_Ctrl(self, state):
        """摄像头舵机: 0=朝下, 1=朝前"""
        self.Servo_Move(2, 150.6 if state == 0 else 180.6)

    def Servo3_Ctrl(self, pos):
        """托盘下层舵机: 0=初始, 2=工作(顺180), 3=避让Dir2, 4=避让Dir3"""
        angles = {0: 268.0, 2: 174.3, 3: 90.0, 4: 48.0}
        self.Servo_Move(3, angles.get(pos, 268.0))

    def Servo4_Ctrl(self, pos):
        """托盘上层舵机: 0~4"""
        angles = {0: 210.0, 1: 131.0, 2: 43.0, 3: 90.0, 4: 132.0}
        self.Servo_Move(4, angles.get(pos, 131.0))

    # ===== 小车控制 =====
    def CarMove_Rel(self, XYt):
        if XYt[2] <= 0:
            return
        gMODEL.isCarReached.set(0)
        t_X = int(XYt[0]) & 0xFFFF
        t_Y = int(XYt[1]) & 0xFFFF
        t_t = int(XYt[2]) & 0xFF
        cmd = bytes([0x39, 0x22,
                     t_X & 0xFF, (t_X >> 8) & 0xFF,
                     t_Y & 0xFF, (t_Y >> 8) & 0xFF,
                     t_t, 0x00, 0xFF])
        self._write(cmd)

    def CarMove_Abs(self, XYt):
        if XYt[0] < 0 or XYt[1] < 0 or XYt[2] < 0:
            return
        gMODEL.isCarReached.set(0)
        t_X = int(XYt[0]) & 0xFFFF
        t_Y = int(XYt[1]) & 0xFFFF
        t_t = int(XYt[2]) & 0xFF
        cmd = bytes([0x39, 0x21,
                     t_X & 0xFF, (t_X >> 8) & 0xFF,
                     t_Y & 0xFF, (t_Y >> 8) & 0xFF,
                     t_t, 0x00, 0xFF])
        self._write(cmd)

    def Car_Rotate(self, angle, speed):
        gMODEL.isRotateReached.set(0)
        a = int(angle) & 0xFFFF
        s = int(speed) & 0xFF
        cmd = bytes([0x39, 0x61, a & 0xFF, (a >> 8) & 0xFF, s, 0, 0, 0, 0xFF])
        self._write(cmd)

    def Circle_Centre_Send(self, cx, cy):
        cx10 = int(cx * 10) & 0xFFFF
        cy10 = int(cy * 10) & 0xFFFF
        cmd = bytes([0x39, 0x31,
                     cx10 & 0xFF, (cx10 >> 8) & 0xFF,
                     cy10 & 0xFF, (cy10 >> 8) & 0xFF,
                     0, 0, 0xFF])
        self._write(cmd)

    def Start_or_Stop_PosCali(self, state, direction):
        cmd = bytes([0x39, 0x32, state & 0xFF, direction & 0xFF, 0, 0, 0, 0xFF])
        self._write(cmd)

    def Clear_GyroErr(self, state):
        cmd = bytes([0x39, 0x51, state & 0xFF, 0, 0, 0, 0, 0xFF])
        self._write(cmd)

    def LED_En(self, state):
        cmd = bytes([0x39, 0x71, state & 0xFF, 0, 0, 0, 0, 0xFF])
        self._write(cmd)
