import serial, time

def probe(port, baud=115200):
    try:
        s = serial.Serial(port, baud, timeout=0.3, write_timeout=0.5)
    except:
        return port, "BUSY"
    results = []
    # ZDT flag
    s.reset_input_buffer()
    s.write(bytes([1, 0x3A, 0x6B]))
    time.sleep(0.2)
    n = s.in_waiting
    if n:
        buf = s.read(n)
        if len(buf) >= 4 and buf[1] == 0x3A:
            f = buf[2]
            results.append("ZDT(en={},reach={})".format(f & 1, (f >> 1) & 1))
        else:
            results.append("data:{}".format(buf.hex()[:12]))
    # STM32 test
    s.reset_input_buffer()
    s.write(bytes([0x39, 0x71, 0x01, 0, 0, 0, 0, 0, 0xFF]))
    time.sleep(0.5)
    n = s.in_waiting
    if n:
        buf = s.read(n)
        h = buf.hex()
        if "39ffff39" in h:
            results.append("STM32_OK")
        else:
            results.append("data:{}".format(h[:16]))
    s.close()
    return port, " | ".join(results) if results else "silent"

def listen(port, sec=2.0):
    try:
        s = serial.Serial(port, 115200, timeout=0.1)
        s.reset_input_buffer()
        t0 = time.time()
        while time.time() - t0 < sec:
            n = s.in_waiting
            if n:
                d = s.read(n)
                s.close()
                return d.hex()
            time.sleep(0.05)
        s.close()
        return "no auto data"
    except:
        return "ERR"

print("=== Port Identification ===")
for p in ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyUSB2", "/dev/ttyACM0", "/dev/ttyTHS1", "/dev/ttyTHS2"]:
    r = probe(p)
    print("{}: {}".format(r[0], r[1]))

print("\n=== Auto Data Listen (2s) ===")
for p in ["/dev/ttyACM0", "/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyUSB2"]:
    d = listen(p, 2)
    print("{}: {}".format(p, d[:80]))

print("\n=== USB Detail ===")
import subprocess
r = subprocess.run(["lsusb"], capture_output=True, text=True)
print(r.stdout)
