import serial
import time

print("===== 串口监听测试 =====")

# 测试 STM32 端口 - 发送移动命令并等待回应
print("\n[STM32] 打开 /dev/ttyUSB0...")
try:
    ser = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.1)
    print("[STM32] 打开成功，监听 3 秒看是否有数据...")

    # 先清空缓冲区
    ser.reset_input_buffer()

    # 监听 3 秒看是否有自发数据
    start = time.time()
    total_bytes = 0
    while time.time() - start < 3.0:
        n = ser.in_waiting
        if n > 0:
            data = ser.read(n)
            total_bytes += n
            print(f"  [{time.time()-start:.2f}s] 收到 {n} 字节: {' '.join(format(b,'02X') for b in data)}")
        time.sleep(0.05)

    if total_bytes == 0:
        print("  (无自发数据)")

    # 发送小车相对移动命令 (0,0,0) 看是否有到位信号
    print("\n[STM32] 发送相对移动 (X=0, Y=0, T=10)...")
    cmd = bytes([0x39, 0x22, 0x00, 0x00, 0x00, 0x00, 0x0A, 0x00, 0xFF])
    ser.write(cmd)
    print(f"  发送: {' '.join(format(b,'02X') for b in cmd)}")

    # 等待 2 秒看是否有到位信号
    start = time.time()
    while time.time() - start < 2.0:
        n = ser.in_waiting
        if n > 0:
            data = ser.read(n)
            print(f"  [{time.time()-start:.2f}s] 收到: {' '.join(format(b,'02X') for b in data)}")
        time.sleep(0.05)

    ser.close()
    print("[STM32] 关闭")
except Exception as e:
    print(f"[STM32] 错误: {e}")

# 测试 ZDT 端口 - 读取电机参数
print("\n[ZDT] 打开 /dev/ttyUSB1...")
try:
    ser = serial.Serial("/dev/ttyUSB1", 115200, timeout=0.1)
    print("[ZDT] 打开成功")

    ser.reset_input_buffer()

    # 读电机1固件版本 (地址1, 命令0x1F)
    cmd = bytes([0x01, 0x1F, 0x6B])
    ser.write(cmd)
    print(f"  发送读版本: {' '.join(format(b,'02X') for b in cmd)}")

    # 等待 1 秒
    start = time.time()
    got = False
    while time.time() - start < 1.0:
        n = ser.in_waiting
        if n > 0:
            data = ser.read(n)
            print(f"  收到: {' '.join(format(b,'02X') for b in data)}")
            got = True
        time.sleep(0.05)

    if not got:
        print("  (无回应)")

    ser.close()
    print("[ZDT] 关闭")
except Exception as e:
    print(f"[ZDT] 错误: {e}")

print("\n===== 测试完成 =====")
