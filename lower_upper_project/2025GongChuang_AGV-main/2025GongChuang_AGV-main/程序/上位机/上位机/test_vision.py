"""4电机协同追踪 - 保持码块居中且距离恒定"""
import cv2, numpy as np, serial, time, sys

# ---- 串口 ----
ser = {}
for i, p in enumerate(["/dev/ttyCH343USB0", "/dev/ttyCH343USB1",
                        "/dev/ttyCH343USB2", "/dev/ttyCH343USB3"], 1):
    ser[i] = serial.Serial(p, 115200, timeout=0)

def motor_enable(addr):
    ser[addr].write(bytes([1, 0xF3, 0xAB, 0x01, 0x01, 0x6B]))

def motor_move(addr, direction, clk, vel=120, acc=60):
    if clk < 20:
        return  # 太小不动
    ser[addr].write(bytes([1, 0xF3, 0xAB, 0x01, 0x01, 0x6B]))
    time.sleep(0.003)
    ser[addr].write(bytes([1, 0xFD, direction,
              (vel >> 8) & 0xFF, vel & 0xFF, acc,
              (clk >> 24) & 0xFF, (clk >> 16) & 0xFF,
              (clk >> 8) & 0xFF, clk & 0xFF,
              0x01, 0x01, 0x6B]))
    time.sleep(0.003)
    ser[addr].write(bytes([1, 0xFF, 0x66, 0x6B]))

# 启用全部
for i in range(1, 5):
    motor_enable(i)
time.sleep(0.1)

# ---- 视觉参数 ----
lower_r1 = np.array([0, 130, 130])
upper_r1 = np.array([10, 255, 255])
lower_r2 = np.array([150, 30, 70])
upper_r2 = np.array([180, 255, 255])
CX, CY = 320, 240
TARGET_AREA = 80000   # 目标面积(像素) = 恒定距离
AREA_TOLERANCE = 0.15  # 面积容差15%
DEAD_X = 10            # 水平死区
DEAD_AREA = 0.05       # 面积死区5%

Kp_x = 10      # 水平比例
Kp_area = 0.003  # 面积->脉冲比例

# ---- 摄像头 ----
cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
if not cap.isOpened():
    cap = cv2.VideoCapture("/dev/video0", cv2.CAP_V4L2)

print("=== 4电机协同追踪 ===")
print("目标面积={:.0f}px (恒定距离)".format(TARGET_AREA))
print("M1=水平 M2/M3=距离/高度 Ctrl+C停止\n")

start = time.time()
last_move = {1: 0, 2: 0, 3: 0}
last_print = time.time()
fc = 0

try:
    while True:
        ret, frame = cap.read()
        fc += 1
        if not ret:
            continue

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.bitwise_or(
            cv2.inRange(hsv, lower_r1, upper_r1),
            cv2.inRange(hsv, lower_r2, upper_r2))

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            c = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(c)
            if area > 200:
                M = cv2.moments(c)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    dx = cx - CX
                    dy = -(cy - CY)

                    now = time.time()
                    moved = []

                    # M1: 水平追踪
                    if abs(dx) > DEAD_X and now - last_move[1] > 0.25:
                        pulses = int(abs(dx) * Kp_x)
                        pulses = max(20, min(pulses, 500))
                        direction = 0 if dx > 0 else 1
                        motor_move(1, direction, pulses)
                        last_move[1] = now
                        moved.append("M1")

                    # M2: 距离控制 (面积大了=太近=后退, 面积小了=太远=前进)
                    area_ratio = area / TARGET_AREA
                    if abs(area_ratio - 1.0) > DEAD_AREA and now - last_move[2] > 0.4:
                        pulses = int(abs(area_ratio - 1.0) * TARGET_AREA * Kp_area)
                        pulses = max(20, min(pulses, 400))
                        if area > TARGET_AREA * (1 + DEAD_AREA):
                            # 太近 -> M2后退(dir=1)
                            motor_move(2, 1, pulses)
                            moved.append("M2后退")
                        elif area < TARGET_AREA * (1 - DEAD_AREA):
                            # 太远 -> M2前进(dir=0)
                            motor_move(2, 0, pulses)
                            moved.append("M2前进")
                        last_move[2] = now

                    # M3: 高度微调 (根据dy)
                    if abs(dy) > 30 and now - last_move[3] > 0.5:
                        pulses = min(abs(dy) * 2, 300)
                        if dy > 0:  # 物体偏上
                            motor_move(3, 0, pulses)
                            moved.append("M3上")
                        else:  # 物体偏下
                            motor_move(3, 1, pulses)
                            moved.append("M3下")
                        last_move[3] = now

                    if moved and time.time() - last_print > 0.5:
                        hdir = ">>>" if dx > DEAD_X else ("<<<" if dx < -DEAD_X else "---")
                        adir = "远" if area < TARGET_AREA * 0.85 else ("近" if area > TARGET_AREA * 1.15 else "OK")
                        print("[{:.1f}s] dx={:+.0f} area={:.0f}/{} h:{} d:{} | {}".format(
                            time.time() - start, dx, area, TARGET_AREA, hdir, adir, " ".join(moved)))
                        last_print = time.time()

        time.sleep(0.02)

except KeyboardInterrupt:
    pass

cap.release()
for s in ser.values():
    s.close()
print("\nDone")
