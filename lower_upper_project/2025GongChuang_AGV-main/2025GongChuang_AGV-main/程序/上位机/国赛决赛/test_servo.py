import serial, time

print("STM32 舵机测试 — /dev/ttyUSB0 (FT232)")
print("=" * 50)

s = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.3)

servo_tests = [
    ("Servo1 夹爪",      1, 180, 100, 0x41),
    ("Servo2 摄像头",    2, 180, 150, 0x41),
    ("Servo3 托盘下",    3, 180, 268, 0x41),
    ("Servo4 托盘上",    4, 180, 124, 0x41),
]

for name, addr, test_deg, home_deg, func in servo_tests:
    # 移到测试角度
    ang = int(test_deg * 10)
    cmd = bytes([0x39, func, addr, ang & 0xFF, (ang >> 8) & 0xFF, 0, 0, 0, 0xFF])
    s.write(cmd)
    time.sleep(0.4)
    # 回初始角度
    ang2 = int(home_deg * 10)
    cmd2 = bytes([0x39, func, addr, ang2 & 0xFF, (ang2 >> 8) & 0xFF, 0, 0, 0, 0xFF])
    s.write(cmd2)
    time.sleep(0.3)
    print("  {}: {}° → {}°  已发送".format(name, test_deg, home_deg))

# 到位信号
print("\n到位信号测试:")
for i in range(3):
    s.write(bytes([0x39, 0x22, 0x0A, 0x00, 0x0A, 0x00, 0x0A, 0x00, 0xFF]))
    time.sleep(2)
    n = s.in_waiting
    b = s.read(n) if n else b""
    ok = "39ffff39" in b.hex() if b else False
    print("  test {}: {}".format(i + 1, "OK" if ok else "等待"))

s.close()
print("\n完成 — 观察舵机是否转动")
