import serial, time, glob, os

print("=" * 50)
print("     电机专项测试")
print("=" * 50)

ports = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*"))
motor_count = 0

for p in ports:
    try:
        s = serial.Serial(p, 115200, timeout=0.3)
    except:
        print("  {} -> ERR".format(p))
        continue

    # Test if ZDT motor
    s.write(bytes([1, 0x3A, 0x6B]))
    time.sleep(0.25)
    n = s.in_waiting
    b = s.read(n) if n else b""

    if b and len(b) >= 4 and b[1] == 0x3A:
        f = b[2]
        motor_count += 1
        print("  {} -> M{} EN={} reached={}".format(p, motor_count, f & 1, (f >> 1) & 1))

        # Move 100 pulses
        s.write(bytes([1, 0xF3, 0xAB, 0x01, 0x01, 0x6B]))
        time.sleep(0.02)
        s.write(bytes([1, 0xFD, 0x00, 0x00, 0x64, 0x50, 0x00, 0x00, 0x00, 0x64, 0x01, 0x01, 0x6B]))
        time.sleep(0.01)
        s.write(bytes([1, 0xFF, 0x66, 0x6B]))
        time.sleep(0.4)
        s.write(bytes([1, 0x32, 0x6B]))
        time.sleep(0.25)
        n2 = s.in_waiting
        b2 = s.read(n2) if n2 else b""
        print("    运动: {}".format("moved" if b2 else "?"))
    else:
        # STM32 check
        s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
        time.sleep(1.5)
        n2 = s.in_waiting
        b2 = s.read(n2) if n2 else b""
        if b2 and "39ffff39" in b2.hex():
            print("  {} -> STM32".format(p))
        else:
            print("  {} -> EMPTY".format(p))
    s.close()

print("\n电机: {}/4".format(motor_count))
