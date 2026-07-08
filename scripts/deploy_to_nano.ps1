param(
  [string]$NanoHost = "192.168.9.196",
  [string]$NanoUser = "kalun",
  [string]$RemoteDir = "/home/kalun/agv_上位机"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$NanoWorkspace = Join-Path $RepoRoot "nano_workspace"
$PosePresets = Join-Path $RepoRoot "pose_presets"

if (!(Test-Path $NanoWorkspace)) {
  throw "nano_workspace not found: $NanoWorkspace"
}

$Target = "$NanoUser@$NanoHost"

ssh $Target "mkdir -p '$RemoteDir' '$RemoteDir/poses'"

$files = @(
  "nano_agent.py",
  "voice_agent.py",
  "trt_yolo_server.py",
  "yolo_cache_agent.py",
  "restart_agv_agents.py",
  "start_agv.remote.sh",
  "start_nano_agent.sh",
  "start_yolo_trt_server.sh",
  "usb_watch.py"
)

foreach ($file in $files) {
  $src = Join-Path $NanoWorkspace $file
  if (Test-Path $src) {
    scp $src "$Target`:$RemoteDir/$file"
  }
}

$modelDir = Join-Path $NanoWorkspace "models"
if (Test-Path $modelDir) {
  ssh $Target "mkdir -p '$RemoteDir/models'"
  scp -r "$modelDir\*" "$Target`:$RemoteDir/models/"
}

if (Test-Path $PosePresets) {
  ssh $Target "mkdir -p '$RemoteDir/poses'"
  scp "$PosePresets\*.json" "$Target`:$RemoteDir/poses/"
}

ssh $Target "cd '$RemoteDir' && chmod +x *.sh || true"

Write-Host "Deployment finished. SSH: ssh $Target"
Write-Host "Start command: cd $RemoteDir && ./start_agv.remote.sh"
