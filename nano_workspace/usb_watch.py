#!/usr/bin/env python3
from __future__ import annotations

import glob
import hashlib
import subprocess
import time


def snapshot() -> str:
    parts: list[str] = []
    for cmd in (["lsusb"], ["ls", "-l", "/dev/serial/by-id"]):
        try:
            parts.append(subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True))
        except Exception as exc:
            parts.append(str(exc))
    for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/hidraw*"):
        parts.extend(sorted(glob.glob(pattern)))
    return "\n".join(parts)


def main() -> int:
    print("开始监控30秒: 请拔下语音模块再插回")
    last = ""
    for _ in range(30):
        text = snapshot()
        digest = hashlib.md5(text.encode()).hexdigest()
        if digest != last:
            print(f"---CHANGE {time.strftime('%H:%M:%S')}---")
            print(text)
            last = digest
        time.sleep(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
