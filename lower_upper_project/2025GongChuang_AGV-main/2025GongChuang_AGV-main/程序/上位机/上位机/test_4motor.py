"""4电机独立端口扫描和小幅度测试"""
import serial, time

ports = {}
for i, addr in enumerate([1, 2, 3, 4]):
    p = "/dev/ttyUSB{}".format(i)
    try:
        s = serial.Serial(p, 115200, timeout=0.2)
        ports[addr] = s
        print("M{} -> {} OK".format(addr, p))
    except:
        print("M{} -> {} 不可用".format(addr, p))

# 扫描在线状态
print("\n=== 扫描电机 ===")
online = []
for addr in sorted(ports.keys()):
    s = ports[addr]
    s.reset_input_buffer()
    s.write(bytes([addr, 0x3A, 0x6B]))
    time.sleep(0.2)
    n = s.in_waiting
    buf = s.read(n) if n else b""
    if buf:
        h = " ".join("{:02X}".format(b) for b in buf)
        flag = ""
        if len(buf) >= 4 and buf[1] == 0x3A:
            f = buf[2]
            flag = "(en={}, reached={}, stall={})".format(f & 1, (f >> 1) & 1, (f >> 2) & 1)
        print("M{}: {} {}".format(addr, h, flag))
        online.append(addr)

        # 读位置
        s.reset_input_buffer()
        s.write(bytes([addr, 0x32, 0x6B]))
        time.sleep(0.2)
        n2 = s.in_waiting
        b2 = s.read(n2) if n2 else b""
        if b2:
            h2 = " ".join("{:02X}".format(b) for b in b2)
            print("  位置: {}".format(h2))
    else:
        print("M{}: 无回应 (未通电/未连接)".format(addr))

# 小幅测试
print("\n=== 小幅度测试 (每个100脉冲) ===")
for addr in online:
    s = ports[addr]
    s.reset_input_buffer()
    s.write(bytes([addr, 0xF3, 0xAB, 0x01, 0x01, 0x6B]))
    time.sleep(0.05)
    s.write(bytes([addr, 0xFD, 0x00, 0x00, 0x64, 0x32, 0x00, 0x00, 0x00, 0x64, 0x01, 0x01, 0x6B]))
    time.sleep(0.01)
    s.write(bytes([addr, 0xFF, 0x66, 0x6B]))
    time.sleep(0.3)
    s.write(bytes([addr, 0x32, 0x6B]))
    time.sleep(0.2)
    n = s.in_waiting
    buf = s.read(n) if n else b""
    if buf:
        h = " ".join("{:02X}".format(b) for b in buf)
        print("M{}: move done -> {}".format(addr, h))
    else:
        print("M{}: 命令已发送, 无位置回应".format(addr))

for s in ports.values():
    s.close()
print("\n完成")
