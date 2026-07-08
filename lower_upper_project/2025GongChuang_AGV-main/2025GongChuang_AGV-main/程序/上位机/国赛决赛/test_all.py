import serial, time, glob, os

print("=" * 56)
print("     Jetson Nano 全部设备总测试")
print("=" * 56)

ports = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*"))
results = {}

# ==== 1. 端口识别 ====
print("\n[1/5] 端口识别")
for p in ports:
    try:
        s = serial.Serial(p, 115200, timeout=0.3)
    except:
        print("  {} ERR".format(p))
        continue
    s.write(bytes([1, 0x3A, 0x6B]))
    time.sleep(0.25)
    n = s.in_waiting
    b = s.read(n) if n else b""
    if b and len(b) >= 4 and b[1] == 0x3A:
        f = b[2]
        results[p] = "MOTOR"
        print("  {} -> MOTOR en={} reached={} stall={}".format(p, f & 1, (f >> 1) & 1, (f >> 2) & 1))
    else:
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(1.5)
        n2 = s.in_waiting
        b2 = s.read(n2) if n2 else b""
        h2 = b2.hex() if b2 else "no"
        if "39ffff39" in h2:
            results[p] = "STM32"
            print("  {} -> STM32".format(p))
        else:
            print("  {} -> EMPTY".format(p))
    s.close()

# ==== 2. 电机运动 ====
print("\n[2/5] 电机运动 (100脉冲)")
for p, typ in results.items():
    if typ != "MOTOR":
        continue
    s = serial.Serial(p, 115200, timeout=0.3)
    s.write(bytes([1, 0xF3, 0xAB, 0x01, 0x01, 0x6B]))
    time.sleep(0.02)
    s.write(bytes([1, 0xFD, 0x00, 0x00, 0x64, 0x50, 0x00, 0x00, 0x00, 0x64, 0x01, 0x01, 0x6B]))
    time.sleep(0.01)
    s.write(bytes([1, 0xFF, 0x66, 0x6B]))
    time.sleep(0.4)
    s.write(bytes([1, 0x32, 0x6B]))
    time.sleep(0.25)
    n = s.in_waiting
    b = s.read(n) if n else b""
    print("  {} moved".format(p) if b else "  {} ?".format(p))
    s.close()

# ==== 3. STM32 到位信号 ====
stm = [p for p, t in results.items() if t == "STM32"]
if stm:
    print("\n[3/5] STM32 到位信号")
    s = serial.Serial(stm[0], 115200, timeout=0.5)
    for i in range(3):
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(2)
        n = s.in_waiting
        b = s.read(n) if n else b""
        print("  {} {}".format(i + 1, "OK" if b and "39ffff39" in b.hex() else "NO"))
    s.close()
else:
    print("\n[3/5] STM32 到位信号 — 跳过 (未检测到)")

# ==== 4. 摄像头 ====
print("\n[4/5] 摄像头")
for v in ["/dev/video0", "/dev/video1"]:
    if os.path.exists(v):
        print("  {} 存在".format(v))

# ==== 5. 汇总 ====
m = sum(1 for v in results.values() if v == "MOTOR")
s = sum(1 for v in results.values() if v == "STM32")
c = any(os.path.exists(v) for v in ["/dev/video0", "/dev/video1"])

print("\n[5/5] 汇总")
print("  MOTOR:  {}/4  (M1={} M2={} M3={} M4={})".format(
    m,
    "/dev/motor_m1" if os.path.exists("/dev/motor_m1") else "MISSING",
    "/dev/motor_m2" if os.path.exists("/dev/motor_m2") else "MISSING",
    "/dev/motor_m3" if os.path.exists("/dev/motor_m3") else "MISSING",
    "/dev/motor_m4" if os.path.exists("/dev/motor_m4") else "MISSING"))
print("  STM32:   {}".format("YES" if s else "NO (FT232 被拔下，请重新插入)"))
print("  Camera:  {}".format("YES" if c else "NO"))
print("=" * 56)
