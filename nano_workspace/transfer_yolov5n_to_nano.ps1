param(
  [string]$NanoHost = "192.168.137.2",
  [string]$NanoUser = "kalun",
  [string]$RemoteDir = "~/jeston_nano",
  [string]$Package = "yolov5n_household_nano_package.zip"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Package)) {
  throw "Package not found: $Package"
}

$target = "${NanoUser}@${NanoHost}"

Write-Host "Testing SSH: $target"
ssh -o ConnectTimeout=8 $target "mkdir -p $RemoteDir"

Write-Host "Uploading package..."
scp -o ConnectTimeout=8 $Package "${target}:${RemoteDir}/"

Write-Host "Installing package on Nano..."
ssh -o ConnectTimeout=8 $target @"
set -e
cd $RemoteDir
unzip -o $Package
mkdir -p models
chmod +x start_yolo_trt_server.sh || true
echo '[OK] YOLOv5n household package installed at' \$(pwd)
ls -lh models/robocom_v2_best.pt models/robocom_v2_best.onnx models/coco.names
echo 'Next on Nano:'
echo '  cd $RemoteDir'
echo '  python3 models/build_robocom_trt.py'
echo '  ./start_yolo_trt_server.sh'
"@

Write-Host "Done."
