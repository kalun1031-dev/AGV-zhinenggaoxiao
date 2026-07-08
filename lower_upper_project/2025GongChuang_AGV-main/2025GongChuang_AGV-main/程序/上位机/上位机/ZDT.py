"""
ZDT/Emm_V5 步进电机驱动 — 多通道独立串口版
每个电机占用一个独立 TTL 转 USB 串口，通过环境变量配置：
  AGV_PORT_M1 ~ AGV_PORT_M4 (默认 /dev/ttyUSB0 ~ /dev/ttyUSB3)
"""
import time
import serial
import struct
import threading
import os
from model import GLOBAL_MODEL as gMODEL

# ---- 初始化串口（每个电机独立） ----
_ser = {}       # addr -> Serial
_ser_locks = {} # addr -> Lock
_buffers = {}   # addr -> bytearray

_motor_count = 4  # 电机数量

for addr in range(1, _motor_count + 1):
    env_key = f"AGV_PORT_M{addr}"
    if gMODEL.platform == 0:  # Windows
        default_port = f"COM{addr}"
    else:  # Linux
        # CH344 四路串口: M1~M4
        _defaults = {1: "/dev/ttyCH343USB0", 2: "/dev/ttyCH343USB1",
                     3: "/dev/ttyCH343USB2", 4: "/dev/ttyCH343USB3"}
        default_port = _defaults.get(addr, f"/dev/ttyUSB{addr - 1}")
    port = os.environ.get(env_key, default_port)
    try:
        _ser[addr] = serial.Serial(port, baudrate=115200, timeout=0.5)
        _ser_locks[addr] = threading.Lock()
        _buffers[addr] = bytearray()
        print(f"[ZDT] 电机{addr} -> {port} 打开成功")
    except Exception as e:
        print(f"[ZDT] 电机{addr} -> {port} 打开失败: {e}")
        _ser[addr] = None
        _ser_locks[addr] = threading.Lock()
        _buffers[addr] = bytearray()

flag_lock = threading.Lock()

Motor_CLK = [0, 0, 0, 0]
Reached_Flag = 0


def _get_ser(addr):
    """获取电机对应的串口对象，未连接返回 None"""
    return _ser.get(addr)


def _write(addr, cmd):
    """向指定电机串口写入命令。
    addr=1~4 选择端口，命令首字节自动替换为1（独立端口下每电机地址均为1）。
    addr=0 广播到所有端口。"""
    if addr == 0:
        _write_all(cmd)
        return
    s = _get_ser(addr)
    if s is None:
        print(f"[ZDT] 电机{addr} 串口未连接，跳过命令")
        return
    # 命令首字节改为1（独立端口模式下电机地址均为出厂默认1）
    cmd_fixed = bytearray(cmd)
    if cmd_fixed[0] > 0:
        cmd_fixed[0] = 1
    with _ser_locks[addr]:
        s.write(bytes(cmd_fixed))


def _write_all(cmd):
    """向所有已连接的电机写入命令（用于同步触发等广播命令）"""
    for addr in range(1, _motor_count + 1):
        _write(addr, cmd)


def set_reached_flag(value):
    global Reached_Flag
    with flag_lock:
        Reached_Flag = value


def Receive():
    """从所有串口接收数据并解析"""
    global Motor_CLK, Reached_Flag

    for addr in range(1, _motor_count + 1):
        s = _get_ser(addr)
        if s is None:
            continue
        buf = _buffers[addr]
        data = None
        with _ser_locks[addr]:
            available = s.in_waiting
        if available:
            with _ser_locks[addr]:
                data = s.read(available)
        if data:
            hex_data = ' '.join(f'{byte:02X}' for byte in data)
            print(f"[ZDT M{addr}] Received: {hex_data}")
            buf += data

        # 解析缓冲区
        while len(buf) > 0:
            before_len = len(buf)
            index = 0
            while index <= len(buf):
                processed = False

                # 到位信号（4字节：addr, 0xFD, 0x9F, 0x6B）
                if index + 4 <= len(buf):
                    if (buf[index + 1] == 0xFD and buf[index + 2] == 0x9F
                            and buf[index + 3] == 0x6B):
                        set_reached_flag(1)
                        index += 4
                        processed = True

                # 脉冲数据（8字节：addr, 0x32, sign, p0, p1, p2, p3, 0x6B）
                if not processed and index + 8 <= len(buf):
                    if buf[index + 1] == 0x32 and buf[index + 7] == 0x6B:
                        packet_addr = buf[index]
                        sign = buf[index + 2]
                        pulse_bytes = buf[index + 3:index + 7]
                        pulse = int.from_bytes(pulse_bytes, byteorder='big',
                                               signed=False)
                        if sign == 0x01:
                            pulse = -pulse
                        if 1 <= packet_addr <= 4:
                            Motor_CLK[packet_addr - 1] = pulse
                        index += 8
                        processed = True

                if not processed:
                    if index >= len(buf):
                        break
                    index += 1

            # 更新缓冲区
            buf[:] = buf[index:]
            if len(buf) == before_len:
                break


# ======== 对照表 ========
# S_VER=0  S_RL=1  S_PID=2  S_VBUS=3  S_CPHA=5  S_ENCL=7
# S_TPOS=8  S_VEL=9  S_CPOS=10  S_PERR=11  S_FLAG=13
# S_Conf=14  S_State=15  S_ORG=16

_FUNC_CODES = {
    'S_VER': 0x1F, 'S_RL': 0x20, 'S_PID': 0x21,
    'S_VBUS': 0x24, 'S_CPHA': 0x27, 'S_ENCL': 0x31,
    'S_CLK': 0x32, 'S_TPOS': 0x33, 'S_VEL': 0x35,
    'S_CPOS': 0x36, 'S_PERR': 0x37, 'S_FLAG': 0x3A,
    'S_ORG': 0x3B, 'S_Conf': 0x42, 'S_State': 0x43,
}


def Emm_V5_Read_Sys_Params(addr, s):
    """读取驱动板参数"""
    cmd = bytearray(4)
    cmd[0] = addr
    cmd[1] = _FUNC_CODES.get(s, 0x00)
    cmd[2] = 0x6B
    _write(addr, cmd[:3])


def Emm_V5_Reset_CurPos_To_Zero(addr):
    """将当前位置清零"""
    cmd = bytes([addr, 0x0A, 0x6D, 0x6B])
    _write(addr, cmd)


def Emm_V5_Reset_Clog_Pro(addr):
    """解除堵转保护"""
    cmd = bytes([addr, 0x0E, 0x52, 0x6B])
    _write(addr, cmd)


def Emm_V5_Modify_Ctrl_Mode(addr, svF, ctrl_mode):
    """修改控制模式"""
    cmd = bytes([addr, 0x46, 0x69,
                 0x01 if svF else 0x00,
                 ctrl_mode, 0x6B])
    _write(addr, cmd)


def Emm_V5_En_Control(addr, state, snF):
    """使能/失能电机"""
    cmd = bytes([addr, 0xF3, 0xAB,
                 0x01 if state else 0x00,
                 0x01 if snF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Vel_Control(addr, dir, vel, acc, snF):
    """速度控制"""
    cmd = bytes([addr, 0xF6, dir,
                 (vel >> 8) & 0xFF, vel & 0xFF,
                 acc,
                 0x01 if snF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Pos_Control(addr, dir, vel, acc, clk, raF, snF):
    """位置控制"""
    cmd = bytes([addr, 0xFD, dir,
                 (vel >> 8) & 0xFF, vel & 0xFF,
                 acc,
                 (clk >> 24) & 0xFF, (clk >> 16) & 0xFF,
                 (clk >> 8) & 0xFF, clk & 0xFF,
                 0x01 if raF else 0x00,
                 0x01 if snF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Stop_Now(addr, snF):
    """立即停止"""
    cmd = bytes([addr, 0xFE, 0x98,
                 0x01 if snF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Synchronous_motion(addr):
    """多机同步触发。addr=0 广播到所有已连接电机"""
    cmd = bytes([addr, 0xFF, 0x66, 0x6B])
    if addr == 0:
        _write_all(cmd)
    else:
        _write(addr, cmd)


def Emm_V5_Origin_Set_O(addr, svF):
    """设置单圈回零零点"""
    cmd = bytes([addr, 0x93, 0x88,
                 0x01 if svF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Origin_Modify_Params(addr, svF, o_mode, o_dir, o_vel, o_tm,
                                 sl_vel, sl_ma, sl_ms, potF):
    """修改回零参数"""
    cmd = bytes([addr, 0x4C, 0xAE,
                 0x01 if svF else 0x00,
                 o_mode, o_dir,
                 (o_vel >> 8) & 0xFF, o_vel & 0xFF,
                 (o_tm >> 24) & 0xFF, (o_tm >> 16) & 0xFF,
                 (o_tm >> 8) & 0xFF, o_tm & 0xFF,
                 (sl_vel >> 8) & 0xFF, sl_vel & 0xFF,
                 (sl_ma >> 8) & 0xFF, sl_ma & 0xFF,
                 (sl_ms >> 8) & 0xFF, sl_ms & 0xFF,
                 0x01 if potF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Reached_En(addr, en):
    """到位返回使能"""
    cmd = bytes([addr, 0x48, 0xD1,
                 0x00, 0x19, 0x02, 0x02, 0x02,
                 0x01 if addr == 2 else 0x00,
                 0x10, 0x01, 0x00, 0x03, 0xE8, 0x0B, 0xB8,
                 0x13, 0x88, 0x05, 0x07, 0x01, 0x00,
                 0x02 if en else 0x00,
                 0x01, 0x00, 0x08, 0x0A, 0xF0, 0x0F, 0xA0,
                 0x00, 0x08, 0x6B])
    _write(addr, cmd)


def Emm_V5_Origin_Trigger_Return(addr, o_mode, snF):
    """触发回零"""
    cmd = bytes([addr, 0x9A, o_mode,
                 0x01 if snF else 0x00, 0x6B])
    _write(addr, cmd)


def Emm_V5_Origin_Interrupt(addr):
    """强制中断回零"""
    cmd = bytes([addr, 0x9C, 0x48, 0x6B])
    _write(addr, cmd)


def Emm_V5_Receive_Data(addr):
    """从指定电机串口接收数据（阻塞，超时 100ms）"""
    s = _get_ser(addr)
    if s is None:
        return "", 0
    rx = bytearray(128)
    i = 0
    last_time = time.time() * 1000
    while True:
        if s.in_waiting:
            if i < 128:
                rx[i] = s.read(1)[0]
                i += 1
                last_time = time.time() * 1000
        else:
            now = time.time() * 1000
            if (now - last_time) > 100:
                hex_data = ' '.join(['{:02x}'.format(b) for b in rx[:i]])
                hex_data = hex_data.strip('00 ')
                if hex_data and hex_data[0] != '0':
                    hex_data = '0' + hex_data
                return hex_data, len(hex_data.replace(' ', '')) // 2


def Real_time_location(addr):
    """读取电机实时位置"""
    pos = 0.0
    Motor_Cur_Pos = 0.0
    Emm_V5_Read_Sys_Params(addr, 'S_CPOS')
    time.sleep(0.001)
    data1, count1 = Emm_V5_Receive_Data(addr)
    if data1 and count1 > 0:
        data1_hex = data1.split()
        if (len(data1_hex) >= 7 and int(data1_hex[0], 16) == addr
                and int(data1_hex[1], 16) == 0x36):
            pos = struct.unpack('>I',
                                bytes.fromhex(''.join(data1_hex[3:7])))[0]
            Motor_Cur_Pos = float(pos) * 360.0 / 65536.0
            if int(data1_hex[2], 16):
                Motor_Cur_Pos = -Motor_Cur_Pos
    print('Motor{}: {:.1f}'.format(addr, Motor_Cur_Pos))
    time.sleep(0.001)
