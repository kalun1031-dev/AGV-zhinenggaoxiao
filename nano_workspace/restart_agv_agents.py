#!/usr/bin/env python3
from __future__ import annotations

import os
import signal
import socket
import subprocess
import time
from pathlib import Path


AGV_DIR = str(Path.home() / "agv_\u4e0a\u4f4d\u673a")
PY = "/home/kalun/miniforge3/envs/agv/bin/python"
SYS_PY = "/usr/bin/python3.6"
STM32_BY_ID = "/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A9X7W33T-if00-port0"
VOICE_BY_ID = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"


def _cmdline(pid: int) -> str:
    try:
        return open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
    except Exception:
        return ""


def kill_agents() -> None:
    me = os.getpid()
    parent = os.getppid()
    for pid_text in filter(str.isdigit, os.listdir("/proc")):
        pid = int(pid_text)
        if pid in {me, parent}:
            continue
        cmd = _cmdline(pid)
        if "nano_agent.py" in cmd or "voice_agent.py" in cmd or "yolo_cache_agent.py" in cmd:
            try:
                os.kill(pid, signal.SIGTERM)
                print("killed", pid, cmd)
            except ProcessLookupError:
                pass
    time.sleep(1.0)


def start_agent(name: str, env: dict[str, str], log_path: str, *args: str) -> None:
    merged = os.environ.copy()
    merged.update(env)
    log = open(log_path, "ab", buffering=0)
    subprocess.Popen(
        [PY, os.path.join(AGV_DIR, name), *args],
        cwd=AGV_DIR,
        env=merged,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )


def process_running(marker: str) -> bool:
    for pid_text in filter(str.isdigit, os.listdir("/proc")):
        if marker in _cmdline(int(pid_text)):
            return True
    return False


def first_existing(*paths: str) -> str:
    for path in paths:
        if path and os.path.exists(path):
            return path
    return ""


def wait_port(host: str, port: int, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def print_target_processes() -> None:
    for pid_text in filter(str.isdigit, os.listdir("/proc")):
        pid = int(pid_text)
        cmd = _cmdline(pid)
        if any(marker in cmd for marker in ("nano_agent.py", "voice_agent.py", "yolo_cache_agent.py", "trt_yolo_server.py", "/main.py")):
            print(pid, cmd)


def start_trt_if_needed() -> None:
    if process_running("trt_yolo_server.py"):
        print("trt_yolo_server.py already running")
        return
    env = os.environ.copy()
    env.update({
        "ENGINE_PATH": os.path.join(AGV_DIR, "models", "robocom_v2_best.engine"),
        "YOLO_TRT_PORT": "9999",
        "YOLO_CONF": os.environ.get("YOLO_CONF", "0.18"),
        "YOLO_MAX_DET": os.environ.get("YOLO_MAX_DET", "50"),
    })
    log = open("/tmp/trt_tcp.log", "ab", buffering=0)
    subprocess.Popen(
        [SYS_PY, "-u", os.path.join(AGV_DIR, "trt_yolo_server.py")],
        cwd=AGV_DIR,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    print("started trt_yolo_server.py")
    wait_port("127.0.0.1", 9999, timeout=25.0)


def main() -> int:
    kill_agents()
    start_trt_if_needed()

    stm32 = first_existing(os.environ.get("AGV_STM32_PORT", ""), STM32_BY_ID, "/dev/ttyUSB0", "/dev/ttyUSB1")
    voice = os.environ.get("AGV_VOICE_PORT", "") or VOICE_BY_ID

    common_env = {
        "AGV_STM32_PORT": stm32,
        "AGV_DETECTION_FILE": "/tmp/agv_yolo_latest.json",
    }
    start_agent("nano_agent.py", common_env, "/tmp/nano_agent.log", "9090")
    time.sleep(1.0)
    if process_running("/\u4e0a\u4f4d\u673a/main.py"):
        print("GUI owns camera; yolo_cache_agent skipped")
    else:
        start_agent("yolo_cache_agent.py", common_env, "/tmp/yolo_cache_agent.log")
    start_agent(
        "voice_agent.py",
        {**common_env, "AGV_VOICE_PORT": voice},
        "/tmp/voice_agent.log",
    )
    time.sleep(2.0)
    print("stm32 =", stm32 or "not found")
    print("voice =", voice)
    print("detection_cache = /tmp/agv_yolo_latest.json")
    print_target_processes()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
