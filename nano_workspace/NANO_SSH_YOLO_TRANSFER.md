# Nano YOLOv5n 家庭物品模型传输

本目录已准备好：

- `yolov5n_household_nano_package.zip`
- `models/robocom_v2_best.pt`
- `models/robocom_v2_best.onnx`
- `models/coco.names`
- `models/coco_household_classes.txt`
- `trt_yolo_server.py`
- `start_yolo_trt_server.sh`

模型是 YOLOv5n/COCO 方向的小模型包，覆盖常见家庭物品，包括杯子、碗、椅子、沙发、电视、笔记本电脑、鼠标、遥控器、键盘、手机、微波炉、烤箱、冰箱、书、时钟、花瓶、剪刀、牙刷等。

## 一键传输

确认 Nano SSH 可用后，在 Windows PowerShell 里运行。USB 网络默认地址：

```powershell
cd "C:\Users\kalun\Documents\jeston nano"
.\transfer_yolov5n_to_nano.ps1 -NanoHost 192.168.137.2 -NanoUser kalun
```

如果 Nano 实际在 HON WiFi：

```powershell
.\transfer_yolov5n_to_nano.ps1 -NanoHost 192.168.9.196 -NanoUser kalun
```

## Nano 端启动

```bash
cd ~/jeston_nano
python3 models/build_robocom_trt.py
./start_yolo_trt_server.sh
```

如果只想先运行 HTTP/WiFi 控制，不跑视觉：

```bash
python3 nano_agent.py --host 0.0.0.0 --port 9090
```

## 当前 SSH 不通时检查

在 Nano 上执行：

```bash
ip addr
sudo systemctl status ssh --no-pager
sudo systemctl enable --now ssh
```

在 Windows 上测试：

```powershell
Test-NetConnection 10.33.245.196 -Port 22
ssh kalun@10.33.245.196
```

USB 网络时：

```powershell
ping 192.168.137.2
ssh kalun@192.168.137.2
```

如果 ping 通但 SSH 端口不通，先在 Nano 上开启 SSH 服务：

```bash
sudo apt update
sudo apt install -y openssh-server
sudo systemctl enable --now ssh
```

## 不用 SSH 的备用方法

把 `yolov5n_household_nano_package.zip` 复制到 U 盘，然后在 Nano 上：

```bash
mkdir -p ~/jeston_nano
cp /media/$USER/*/yolov5n_household_nano_package.zip ~/jeston_nano/
cd ~/jeston_nano
unzip -o yolov5n_household_nano_package.zip
python3 models/build_robocom_trt.py
./start_yolo_trt_server.sh
```
