#!/usr/bin/env python3
from __future__ import annotations

import itertools
import time


PORT = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
INIT = bytes([0xAA, 0x55, 0xFF, 0x67, 0xFB])


def main() -> int:
    import serial  # type: ignore

    for dtr, rts in itertools.product([False, True], [False, True]):
        print(f"MODE dtr={dtr} rts={rts}: say wake word + 小车前进 now")
        ser = serial.Serial(PORT, 115200, timeout=0.08)
        ser.dtr = dtr
        ser.rts = rts
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.write(INIT)
        ser.flush()
        end = time.time() + 7
        got = False
        while time.time() < end:
            n = ser.in_waiting or 1
            chunk = ser.read(n)
            if chunk:
                got = True
                print(time.strftime("%H:%M:%S"), chunk.hex(" "))
        ser.close()
        if not got:
            print("NO_BYTES")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
