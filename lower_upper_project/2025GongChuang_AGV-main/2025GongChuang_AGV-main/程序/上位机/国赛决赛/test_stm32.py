import serial, time, glob, os, struct

print("=" * 56)
print("      Jetson Nano STM32 + 舵机 专项测试")
print("=" * 56)

ports = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyTHS*"))
results = {}

# ==== 1. 端口扫描 ====
print("\n[1] 扫描所有端口...")
for p in ports:
    if not os.path.exists(p):
        continue
    try:
        s = serial.Serial(p, 115200, timeout=0.3)
    except:
        print("  {} -> 无权/I/O".format(p))
        continue

    # Test ZDT motor (0x3A = S_FLAG)
    s.write(bytes([1, 0x3A, 0x6B]))
    time.sleep(0.25)
    n = s.in_waiting
    b = s.read(n) if n else b""
    if b and len(b) >= 4 and b[1] == 0x3A:
        f = b[2]
        results[p] = ("MOTOR", f & 1)
        print("  {} -> MOTOR (en={})".format(p, f & 1))
        s.close()
        continue

    # Test STM32 (0x39 0x71 = LED toggle, safe)
    s.reset_input_buffer()
    s.write(bytes([0x39, 0x71, 0x01, 0, 0, 0, 0, 0, 0xFF]))
    time.sleep(0.5)
    n2 = s.in_waiting
    b2 = s.read(n2) if n2 else b""
    h2 = b2.hex() if b2 else "no"

    # Test move command with timeout
    if h2 == "no":
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(2)
        n3 = s.in_waiting
        b3 = s.read(n3) if n3 else b""
        h3 = b3.hex() if b3 else "no"
    else:
        h3 = "no"

    if "39ffff39" in h2 or "39ffff39" in h3:
        results[p] = ("STM32",)
        print("  {} -> STM32".format(p))
    elif "40ffff40" in h2 or "40ffff40" in h3:
        results[p] = ("STM32",)
        print("  {} -> STM32 (旋转到位)".format(p))
    elif h2 != "no" and len(h2) > 3:
        print("  {} -> DATA: {}".format(p, h2[:30]))
    elif h3 != "no" and len(h3) > 3:
        print("  {} -> DATA(echo?): {}".format(p, h3[:30]))
    else:
        print("  {} -> EMPTY".format(p))
    s.close()

# ==== 2. STM32 舵机测试 ====
stm_port = None
for p, v in results.items():
    if v[0] == "STM32":
        stm_port = p
        break

if stm_port:
    print("\n[2] STM32 舵机测试 ({})".format(stm_port))
    try:
        s = serial.Serial(stm_port, 115200, timeout=0.3)
    except:
        print("  -> 无法打开")
        stm_port = None

    if stm_port:
        servos = [
            ("夹爪", 1, 180, 100),
            ("摄像头", 2, 180, 150),
            ("托盘下", 3, 180, 268),
            ("托盘上", 4, 180, 124),
        ]
        for name, sid, test_angle, home_angle in servos:
            # Move to test angle
            ang_int = int(test_angle * 10)
            s.write(bytes([0x39, 0x41, sid, ang_int & 0xFF, (ang_int >> 8) & 0xFF, 0, 0, 0, 0xFF]))
            time.sleep(0.4)
            # Move back to home
            ang_int2 = int(home_angle * 10)
            s.write(bytes([0x39, 0x41, sid, ang_int2 & 0xFF, (ang_int2 >> 8) & 0xFF, 0, 0, 0, 0xFF]))
            time.sleep(0.3)
            # Check for any response
            n = s.in_waiting
            resp = s.read(n).hex() if n else ""
            print("  Servo {} ({}) → {}°→{}° {}".format(sid, name, test_angle, home_angle, "OK" if resp == "" else "resp:" + resp[:20]))
        s.close()
else:
    print("\n[2] STM32 舵机测试 -> 跳过 (未检测到STM32)")

# ==== 3. STM32 到位信号完整性 ====
if stm_port:
    print("\n[3] STM32 到位信号测试...")
    s = serial.Serial(stm_port, 115200, timeout=0.5)
    for i in range(3):
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(2)
        n = s.in_waiting
        b = s.read(n) if n else b""
        h = b.hex() if b else "no"
        ok = "39ffff39" in h
        print("  test {}: {}".format(i + 1, "到位 OK" if ok else "数据:" + h[:20]))
    s.close()

# ==== 4. 汇总 ====
mcount = sum(1 for v in results.values() if v[0] == "MOTOR")
stm = sum(1 for v in results.values() if v[0] == "STM32")

print("\n[4] 汇总")
print("  电机: {}/4".format(mcount))
print("  STM32: {} ({})".format("YES" if stm else "NO", stm_port if stm else "N/A"))
