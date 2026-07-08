#!/usr/bin/env bash
set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

if ! python3 - <<'PY'
import socket
s = socket.socket()
s.settimeout(0.2)
try:
    s.connect(("127.0.0.1", 9999))
    raise SystemExit(0)
except Exception:
    raise SystemExit(1)
finally:
    s.close()
PY
then
  chmod +x "$APP_DIR/start_yolo_trt_server.sh"
  "$APP_DIR/start_yolo_trt_server.sh" > "$APP_DIR/yolo_trt_server.log" 2>&1 &
  echo "YOLO TRT server starting, log: $APP_DIR/yolo_trt_server.log"
  sleep 2
fi

python3 nano_agent.py --host 0.0.0.0 --port 9090 "$@"
