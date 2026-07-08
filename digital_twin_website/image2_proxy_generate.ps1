param(
  [Parameter(Mandatory = $true)]
  [string]$ApiKey,

  [Parameter(Mandatory = $true)]
  [string]$BaseUrl,

  [string]$Prompt = "AGV digital twin teaching system UI hero visual, orange black mobile robot chassis with robotic arm, top-down factory map overlay, clean industrial control dashboard style, realistic product render, no watermark, no readable text",
  [string]$Out = "C:\Users\kalun\Desktop\AGV_Digital_Twin_Website\output\imagegen\agv-image2-proxy.png",
  [string]$Size = "2048x1152",
  [ValidateSet("low", "medium", "high")]
  [string]$Quality = "medium"
)

$ErrorActionPreference = "Stop"

$py = "C:\Users\kalun\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$cli = "C:\Users\kalun\.codex\skills\.system\imagegen\scripts\image_gen.py"

if (-not (Test-Path -LiteralPath $py)) {
  throw "Bundled Python not found: $py"
}
if (-not (Test-Path -LiteralPath $cli)) {
  throw "imagegen CLI not found: $cli"
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Out) | Out-Null

$env:OPENAI_API_KEY = $ApiKey
$env:OPENAI_BASE_URL = $BaseUrl.TrimEnd("/")

& $py $cli generate `
  --model gpt-image-2 `
  --prompt $Prompt `
  --size $Size `
  --quality $Quality `
  --out $Out `
  --force

Write-Host "image2 output: $Out"
