import serial, time

se = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.3)

def send(cmd):
    se.write(bytes(cmd))

def read_wait(wait=0.3):
    time.sleep(wait)
    buf = b""
    n = se.in_waiting
    if n: buf = se.read(n)
    return buf

def read_pos(addr):
    se.reset_input_buffer()
    send([addr, 0x32, 0x6B])
    buf = read_wait(0.2)
    if buf:
        i = 0
        while i + 7 < len(buf):
            if buf[i+1] == 0x32 and buf[i+7] == 0x6B:
                sign = buf[i+2]
                pulse = int.from_bytes(buf[i+3:i+7], "big", signed=False)
                if sign == 1: pulse = -pulse
                return pulse, buf
            i += 1
    return None, buf

# Read initial state
print("=== Motor 1 State ===")
send([1, 0x3A, 0x6B])
r = read_wait()
print(f"FLAG: {r.hex() if r else 'none'}")

pos, raw = read_pos(1)
print(f"Position: {pos} pulses, raw: {raw.hex() if raw else 'none'}")

# Set to position mode (ctrl_mode=2, store=1)
print("\n=== Set Position Mode ===")
send([1, 0x46, 0x69, 0x01, 0x02, 0x6B])
r = read_wait()
print(f"Resp: {r.hex() if r else 'none'}")

# Enable motor 1 (state=1, sync=1)
print("\n=== Enable Motor 1 ===")
send([1, 0xF3, 0xAB, 0x01, 0x01, 0x6B])
r = read_wait()
print(f"Resp: {r.hex() if r else 'none'}")

# Absolute position move to 1000 pulses
# addr=1, dir=0(CW), vel=100rpm, acc=50, clk=1000, raF=0(abs), snF=1(sync)
print("\n=== Move to 1000 pulses ===")
vel = 100
acc = 50
clk = 1000
cmd = [
    1, 0xFD, 0x00,
    (vel >> 8) & 0xFF, vel & 0xFF,
    acc,
    (clk >> 24) & 0xFF, (clk >> 16) & 0xFF, (clk >> 8) & 0xFF, clk & 0xFF,
    0x00,  # absolute
    0x01,  # sync
    0x6B
]
print(f"CMD: {' '.join('{:02X}'.format(b) for b in cmd)}")
send(cmd)
time.sleep(0.01)

# Sync trigger
send([0, 0xFF, 0x66, 0x6B])
print("Sync sent")

# Monitor position
print("\n=== Monitor ===")
for i in range(15):
    time.sleep(0.2)
    pos, raw = read_pos(1)
    buf_hex = ' '.join('{:02X}'.format(b) for b in raw) if raw else "none"
    print(f"[{i*0.2:.1f}s] pos={pos}  raw={buf_hex}")

se.close()
print("\nDone")
