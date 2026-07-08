#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Temporary serial probe for the CI1302 voice module on Nano."""

from __future__ import annotations

import argparse
import time


INIT_FRAME = bytes([0xAA, 0x55, 0xFF, 0x67, 0xFB])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--seconds", type=float, default=12.0)
    parser.add_argument("--init", action="store_true")
    args = parser.parse_args()

    import serial  # type: ignore

    ser = serial.Serial(args.port, args.baud, timeout=0.1)
    if args.init:
        ser.write(INIT_FRAME)
        ser.flush()
    end = time.time() + args.seconds
    print(f"probe {args.port} {args.baud}, speak wake word + command now")
    while time.time() < end:
        waiting = int(getattr(ser, "in_waiting", 0) or 0)
        chunk = ser.read(waiting or 1)
        if chunk:
            print(time.strftime("%H:%M:%S"), chunk.hex(" "))
    ser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
