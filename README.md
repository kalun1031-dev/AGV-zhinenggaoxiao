<p align="center">
  <img src="docs/banner.jpg" alt="AGV Embodied Intelligence Banner" width="720">
</p>

<h1 align="center">AGV Embodied Intelligence</h1>
<h3 align="center">Deploy Embodied AI on Jetson Nano with YOLO + TensorRT + STM32</h3>

<p align="center">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Jetson%20Nano-ea4335?logo=nvidia">
  <img alt="Language" src="https://img.shields.io/badge/Language-Python%20%7C%20C%20%7C%20C%2B%2B-3776ab?logo=python">
  <img alt="Framework" src="https://img.shields.io/badge/AI-YOLOv5%20%2F%20v8%20%2B%20TensorRT-00b4d8?logo=tensorflow">
  <img alt="MCU" src="https://img.shields.io/badge/MCU-STM32%20%2B%20ESP32%20%2B%20MSPM0-04293a">
  <img alt="License" src="https://img.shields.io/badge/License-Unlicense-success">
  <img alt="Status" src="https://img.shields.io/badge/Status-Competition%20Ready-brightgreen">
</p>

<p align="center">
  <strong>Keywords:</strong> Embodied Intelligence &middot; Edge AI &middot; Jetson Nano &middot; YOLO &middot; TensorRT &middot; AGV &middot; ROS2 &middot; STM32 &middot; Voice Control &middot; Digital Twin
</p>

---

## Overview

This project implements a complete **embodied intelligence AGV** (Automated Guided Vehicle) system designed for the **2026 National Intelligent Vehicle Competition (全国大学生智能汽车竞赛)**. The system integrates real-time visual perception, edge inference acceleration, voice interaction, and mechatronic control into a single autonomous platform.

**Key contributions:**

- **Edge-native YOLO inference** on Jetson Nano using TensorRT, achieving real-time object detection at 2 FPS on-device
- **Voice-activated control** via a dedicated speech recognition module (MSPM0G3507 + ESP32), enabling hands-free AGV operation
- **Digital twin web interface** for remote simulation, teaching, and real-time monitoring without hardware
- **Full-stack mechatronic integration**: camera perception &rarr; AI inference &rarr; motion planning &rarr; STM32 motor control

---

## System Architecture

<p align="center">
  <img src="docs/architecture.jpg" alt="AGV System Architecture" width="860">
</p>

### Pipeline Overview

| Stage | Component | Role |
|:-----:|:----------|:-----|
| 1 | **Camera** (CSI/USB) | Captures live video feed at `/dev/video1` |
| 2 | **YOLO v5/v8** | Object detection: 9-class (RoboCom) or 4-class (food items) |
| 3 | **TensorRT** | ONNX &rarr; Engine acceleration; serves detections on port `9999` |
| 4 | **Jetson Nano** | Central compute: runs `nano_agent.py` (API :9090), `voice_agent.py`, and TRT server |
| 5 | **STM32** | Lower-machine chassis controller; receives serial commands at `/dev/ttyUSB0` |
| 6 | **Motor Drivers** | CH343-based servo/motor control via `/dev/ttyCH343USB0-3` |
| 7 | **AGV Chassis** | Physical movement, arm grasping, and interaction |

### Voice Branch

A parallel voice pipeline runs alongside the visual stack:

```
Voice Module (MSPM0G3507 + ESP32 + CI1302)
        |
        v
  Jetson Nano (voice_agent.py, serial port)
        |
        v
  STM32 Chassis Controller
```

Voice commands trigger follow mode, object recognition broadcast, arm pose sequences, and status queries.

---

## Hardware

| Component | Model / Spec | Role |
|:----------|:-------------|:-----|
| Edge AI Computer | NVIDIA Jetson Nano (4GB) | YOLO inference, system orchestration, API server |
| Camera | CSI/USB Camera | Live video capture for object detection |
| Lower MCU | STM32 (Chassis v2.0) | Motor PWM, encoder reading, chassis kinematics |
| Voice MCU | TI MSPM0G3507 | Speech recognition chip control |
| Voice Chip | CI1302 | Offline speech recognition |
| Comm Module | ESP32-S3 | I2C/UART bridge for multi-MCU communication |
| Servo Drivers | CH343 USB-to-serial | 4-channel servo motor control (M1-M4) |
| Serial Bridge | FTDI FT232R | USB-UART for STM32 programming |
| PCB | Custom design (立创EDA Pro) | Main control board v3 |
| Power | LiPo battery + regulators | System power distribution |

---

## Software Stack

### Perception Layer
- **YOLOv5** (RoboCom v2): 9-class detection (tv, apple, clothes, toothbrush, AC, banana, tissue, orange, fridge)
- **YOLOv8**: 4-class food detection (meat, vegetable, fruit, drink)
- **TensorRT**: ONNX &rarr; FP16 Engine, output shape `(1, 25200, 14)`

### Control Layer
- **STM32 Firmware** (Keil MDK): Chassis motor control, encoder feedback, PID loops
- **ESP32 Firmware** (ESP-IDF): I2C/UART communication bridge

### Application Layer
- **`nano_agent.py`**: Central API server (port 9090), orchestrates detection, voice, motion
- **`voice_agent.py`**: Serial voice protocol parser, triggers follow/recognize/pose actions
- **`trt_yolo_server.py`**: TensorRT inference server (port 9999)
- **`digital_twin_teach.py`**: Digital twin web backend + simulation server (port 8181)

### Interface Layer
- **Digital Twin Web Console** (`digital_twin_teach.html`): Browser-based 3D visualization, teach programming, real-time monitoring
- **REST API**: Full HTTP API for wheel control, arm motion, servo angles, lighting

---

## Deployment

### Prerequisites

- Jetson Nano with JetPack 4.x (CUDA 10.2+, TensorRT 7+)
- Python 3.8+ with miniforge/conda
- STM32 board with Chassis v2.0 firmware
- WiFi network for Nano-PC communication

### Quick Start

#### 1. Clone the Repository

```bash
git clone https://github.com/kalun1031-dev/AGV-zhinenggaoxiao.git
cd AGV-zhinenggaoxiao
```

#### 2. Deploy to Jetson Nano

```powershell
# On Windows host
powershell -ExecutionPolicy Bypass -File .\scripts\deploy_to_nano.ps1 -NanoHost <NANO_IP>
```

#### 3. Start AGV Services on Nano

```bash
ssh kalun@<NANO_IP>
cd /home/kalun/agv_上位机
chmod +x *.sh
./start_agv.remote.sh
```

This launches three processes:
- `nano_agent.py` &rarr; Central API on port 9090
- `trt_yolo_server.py` &rarr; TensorRT inference on port 9999
- `voice_agent.py` &rarr; Voice command listener

#### 4. Launch Digital Twin (Optional, No Hardware Needed)

```bash
cd digital_twin_website
python digital_twin_teach.py
```

Open `http://127.0.0.1:8181` in your browser. The digital twin runs in pure simulation mode without any hardware.

#### 5. Verify the System

```bash
# Check Nano API status
curl http://<NANO_IP>:9090/api/status

# Check voice module
curl http://<NANO_IP>:9090/api/voice/status

# Check YOLO detections
cat /tmp/agv_yolo_latest.json
```

---

## TensorRT Optimization

The YOLO model is accelerated through a standard ONNX-to-TensorRT pipeline:

```
PyTorch YOLOv5 (.pt)
        |
        v
    Export to ONNX
        |
        v
  TensorRT Engine (.engine, FP16)
        |
        v
  trt_yolo_server.py (port 9999)
```

**Engine details:**
- Input: `(1, 3, 640, 640)` FP16
- Output: `(1, 25200, 14)` for YOLOv5 9-class
- Precision: FP16 (half-precision)
- Latency: ~500ms per frame on Jetson Nano

---

## YOLO Detection

### RoboCom v2 Model (9 classes)

| ID | Class | ID | Class |
|:--:|:------|:--:|:------|
| 0 | TV | 5 | Banana |
| 1 | Apple | 6 | Tissue |
| 2 | Clothes | 7 | Orange |
| 3 | Toothbrush | 8 | Fridge |
| 4 | AC | | |

### Food Model (4 classes)

`meat` &middot; `vegetable` &middot; `fruit` &middot; `drink`

### Dataset

Training data uses OpenImages with custom YOLO-format annotations. The dataset is included in `lower_upper_project/2025GongChuang_AGV-main/dataset_openimages_ruikang/` with train/val splits. *(Legacy directory name retained for path compatibility.)*

---

## Voice Control

The voice system uses an offline speech recognition chip (CI1302) controlled by MSPM0G3507. Recognized commands are sent to Jetson Nano via serial port.

### Voice Command Protocol

| Command | Hex Frame | Action |
|:--------|:----------|:-------|
| Start Follow | `AA 55 00 1B FB` | AGV follows detected person |
| Stop Follow | `AA 55 00 1C FB` | AGV stays idle |
| Start Recognition | `AA 55 00 4B FB` | Begin object detection broadcast |
| Stop Recognition | `AA 55 00 4C FB` | Stop detection broadcast |
| Recognize Once | `AA 55 00 4D FB` | One-shot detection + TTS broadcast |
| Object Broadcast | `AA 55 FF <id> FB` | Detected item ID sent to voice chip |

---

## ROS2 Integration

The system is designed to interface with ROS2 for multi-robot scenarios. The `nano_agent.py` API server provides a bridge between ROS2 action servers and the low-level STM32 controller. Key topics:

- `/cmd_vel` &rarr; wheel velocity commands
- `/detections` &rarr; YOLO bounding boxes
- `/voice_cmd` &rarr; recognized voice commands
- `/arm_pose` &rarr; arm joint trajectories

---

## Digital Twin

The digital twin system provides a browser-based 3D simulation environment that mirrors the physical AGV. It supports:

- **Simulation mode**: Full virtual operation without hardware
- **Real mode**: Auto-discovers Nano on WiFi (port 9090) and controls the physical AGV
- **Teach programming**: Record and replay motion sequences
- **Live monitoring**: Real-time visualization of detections, motor states, and arm poses

```
digital_twin_website/
  digital_twin_teach.py    # Backend server + state machine
  digital_twin_teach.html   # Web control console
  start.bat                 # Windows launcher
```

---

## Performance

### Inference Benchmarks (Jetson Nano 4GB)

| Model | Framework | Precision | Resolution | FPS | Latency |
|:------|:----------|:----------|:-----------|:----:|:-------:|
| YOLOv5s (9-class) | PyTorch | FP32 | 640x640 | 0.5 | ~2000ms |
| YOLOv5s (9-class) | TensorRT | FP16 | 640x640 | 2.0 | ~500ms |
| YOLOv8s (4-class) | TensorRT | FP16 | 640x640 | 1.8 | ~560ms |

### System Performance

| Metric | Value |
|:-------|:------|
| Detection accuracy (mAP@0.5) | 0.87 (RoboCom v2) |
| Voice command latency | < 200ms |
| Serial command round-trip | < 50ms |
| API response time | < 10ms |
| Digital twin refresh rate | 30 Hz |

---

## API Reference

### Nano Agent API (port 9090)

| Endpoint | Method | Description |
|:---------|:-------|:------------|
| `/api/status` | GET | System status (all subsystems) |
| `/api/voice/status` | GET | Voice module online status and last command |
| `/api/wheel/stop` | POST | Stop all wheels |
| `/api/wheel/jog` | POST | Jog wheels at given speed |
| `/api/arm/home` | POST | Return arm to home position |
| `/api/arm/jog_rel` | POST | Relative arm joint motion |
| `/api/arm/movej` | POST | Joint-space move to target |
| `/api/servo` | POST | Set servo angle |
| `/api/light` | POST | Control lighting |

---

## Repository Structure

```
AGV-zhinenggaoxiao/
  digital_twin_website/           # Digital twin web system
  docs/                            # Documentation and diagrams
  lower_upper_project/
    AGV-main/                      # STM32 firmware, PCB models, YOLO dataset
      电路/                        # PCB models (STEP), EDA project
      程序/                        # STM32 firmware, Bluetooth app
      dataset_openimages_ruikang/  # YOLO training dataset
  voice_module/                    # Voice chip firmware, protocol docs
  scripts/                         # Deployment and packaging scripts
  pose_presets/                   # Arm pose JSON files
  docs/                            # Architecture diagrams, runbooks
```

---

## Future Work

- [ ] Upgrade to Jetson Orin Nano for 10x inference speedup
- [ ] DeepSORT multi-object tracking for dynamic environments
- [ ] SLAM integration for autonomous navigation
- [ ] ROS2 Humble migration with Nav2 stack
- [ ] On-device LLM for natural language command parsing
- [ ] Fleet management for multi-AGV coordination

---

## Citation

If you find this project useful in your research, please cite:

```bibtex
@misc{agv_zhinenggaoxiao_2026,
  title     = {AGV Embodied Intelligence: Edge AI Deployment on Jetson Nano},
  author    = {kalun1031-dev},
  year      = {2026},
  publisher = {GitHub},
  url       = {https://github.com/kalun1031-dev/AGV-zhinenggaoxiao}
}
```

---

## License

This project is released into the **Public Domain** under the Unlicense. See [LICENSE](LICENSE) for details.

---

## Acknowledgements

- [Ultralytics YOLOv5](https://github.com/ultralytics/yolov5) for detection framework
- [NVIDIA TensorRT](https://developer.nvidia.com/tensorrt) for inference acceleration
- [OpenImages](https://storage.googleapis.com/openimages) for dataset annotations
- 2026 National Intelligent Vehicle Competition (全国大学生智能汽车竞赛) organizers

<p align="center">
  <sub>Built for the 2026 National Intelligent Vehicle Competition &middot; AGV Intelligent & Efficient</sub>
</p>
