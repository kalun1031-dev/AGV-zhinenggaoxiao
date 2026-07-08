import serial, time, glob, os, subprocess

print("=" * 60)
print("     Jetson Nano 全端口设备映射")
print("=" * 60)

# 1. USB 设备列表
print("\n[USB设备列表]")
result = subprocess.run(["lsusb"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
for line in result.stdout.decode().strip().split("\n"):
    print("  " + line)

# 2. 串口列表
print("\n[串口设备]")
ports = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyTHS*"))
for p in ports:
    if os.path.exists(p):
        print("  {} 存在".format(p))

# 3. 端口功能识别
print("\n[端口功能识别]")
results = {}
for p in ports:
    if not os.path.exists(p):
        continue
    try:
        s = serial.Serial(p, 115200, timeout=0.3)
    except:
        continue

    # Test ZDT motor
    s.write(bytes([1, 0x3A, 0x6B]))
    time.sleep(0.25)
    n = s.in_waiting
    b = s.read(n) if n else b""

    if b and len(b) >= 4 and b[1] == 0x3A:
        f = b[2]
        results[p] = "MOTOR"
        print("  {} -> 电机 (EN={} 到位={} 堵转={})".format(p, f & 1, (f >> 1) & 1, (f >> 2) & 1))
    else:
        # Test STM32
        s.reset_input_buffer()
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(1.5)
        n2 = s.in_waiting
        b2 = s.read(n2) if n2 else b""
        h2 = b2.hex() if b2 else "no"

        if "39ffff39" in h2:
            results[p] = "STM32"
            print("  {} -> STM32 底盘".format(p))
        elif "40ffff40" in h2:
            results[p] = "STM32"
            print("  {} -> STM32 (旋转).".format(p))
        elif h2 == "no":
            # Check for echo loopback
            s.write(b"TEST1234")
            time.sleep(0.3)
            n3 = s.in_waiting
            b3 = s.read(n3) if n3 else b""
            if b3 == b"TEST1234":
                print("  {} -> LOOPBACK (TX/RX短接)".format(p))
            else:
                print("  {} -> 无设备".format(p))
        else:
            print("  {} -> 未知数据: {}".format(p, h2[:30]))
    s.close()

# 4. 摄像头
print("\n[摄像头]")
for v in ["/dev/video0", "/dev/video1"]:
    if os.path.exists(v):
        print("  {} 存在".format(v))

# 5. 汇总
mcount = sum(1 for v in results.values() if v == "MOTOR")
stm32 = sum(1 for v in results.values() if v == "STM32")
cam = any(os.path.exists(v) for v in ["/dev/video0", "/dev/video1"])

print("\n" + "=" * 60)
print(" 电机: {}/4   STM32: {}   摄像头: {}".format(mcount, "YES" if stm32 else "NO", "YES" if cam else "NO"))
print("=" * 60)
