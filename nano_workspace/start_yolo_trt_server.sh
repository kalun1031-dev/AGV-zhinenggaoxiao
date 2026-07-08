#!/usr/bin/env bash
set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
ENGINE="$APP_DIR/models/robocom_v2_best.engine"
ONNX="$APP_DIR/models/robocom_v2_best.onnx"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"

if [ ! -f "$ENGINE" ] || [ "$ONNX" -nt "$ENGINE" ]; then
  echo "Building TensorRT engine from $ONNX"
  "$PYTHON_BIN" "$APP_DIR/models/build_robocom_trt.py"
fi

exec "$PYTHON_BIN" "$APP_DIR/trt_yolo_server.py" --host 127.0.0.1 --port 9999
