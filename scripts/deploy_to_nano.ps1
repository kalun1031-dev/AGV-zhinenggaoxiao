param(
  [Parameter(Mandatory = $true)]
  [string]$NanoHost,
  [string]$NanoUser = "kalun",
  [string]$RemoteDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$NanoWorkspace = Join-Path $RepoRoot "nano_workspace"
$PosePresets = Join-Path $RepoRoot "pose_presets"
$UpperProjectRoot = Join-Path $RepoRoot "lower_upper_project\2025GongChuang_AGV-main"
$UpperDirName = [string]::Concat([char]0x4E0A, [char]0x4F4D, [char]0x673A)
$AgvDirName = "agv_$UpperDirName"

if (-not $RemoteDir) {
  $RemoteDir = "/home/$NanoUser/$AgvDirName"
}

if (!(Test-Path $NanoWorkspace)) {
  throw "nano_workspace not found: $NanoWorkspace"
}

$UpperEntry = Get-ChildItem -Path $UpperProjectRoot -Recurse -File -Filter "main.py" |
  Where-Object { Test-Path (Join-Path $_.Directory.FullName "presenter.py") } |
  Select-Object -First 1

if (-not $UpperEntry) {
  throw "upper workspace containing main.py and presenter.py was not found under: $UpperProjectRoot"
}
$UpperWorkspace = $UpperEntry.Directory.FullName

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

ssh $Target "mkdir -p '$RemoteDir/$UpperDirName'"
scp -r "$UpperWorkspace\*" "$Target`:$RemoteDir/$UpperDirName/"

ssh $Target "cd '$RemoteDir' && chmod +x *.sh '$UpperDirName'/*.sh || true"

Write-Host "Deployment finished. SSH: ssh $Target"
Write-Host "Start command: cd $RemoteDir && ./start_agv.remote.sh"
