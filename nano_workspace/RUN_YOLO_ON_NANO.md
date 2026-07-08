# Run YOLOv5n on Jetson Nano

This project now uses the COCO pretrained YOLOv5n model with the existing local TCP inference protocol.
The GUI/client still connects to `127.0.0.1:9999`; the Nano agent still listens on `9090`.

## First run on Nano

Copy this project folder to the Jetson Nano, then run:

```bash
cd ~/jeston\ nano
chmod +x start_nano_agent.sh start_yolo_trt_server.sh install_nano_agent_service.sh
./start_nano_agent.sh
```

On the first run, `start_yolo_trt_server.sh` builds:

```text
models/robocom_v2_best.engine
```

from:

```text
models/robocom_v2_best.onnx
```

The first TensorRT build can take a few minutes on Nano. After it is built, later starts reuse the `.engine` file.

## Check YOLO service

In another Nano terminal:

```bash
tail -f yolo_trt_server.log
```

You should see a line like:

```text
YOLO TRT server listening on 127.0.0.1:9999
```

You can also check the port:

```bash
ss -ltnp | grep 9999
```

## Install boot service

```bash
cd ~/jeston\ nano
./install_nano_agent_service.sh
```

This systemd service runs `start_nano_agent.sh`, which starts the YOLO TensorRT server first and then starts `nano_agent.py`.

## Rebuild after replacing ONNX

If you replace `models/robocom_v2_best.onnx`, the startup script automatically rebuilds the engine when the ONNX is newer than the engine.
To force a rebuild:

```bash
rm -f models/robocom_v2_best.engine
./start_yolo_trt_server.sh
```

## Common issues

If `yolo_trt_server.log` says `pycuda is required`, install PyCUDA for the Jetson Python environment.

If TensorRT cannot parse the ONNX, confirm the file is the small YOLOv5n ONNX:

```bash
ls -lh models/robocom_v2_best.onnx
```

It should be about `3.8M`.
