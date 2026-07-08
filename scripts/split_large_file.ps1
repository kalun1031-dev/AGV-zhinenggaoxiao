param(
  [Parameter(Mandatory=$true)][string]$InputPath,
  [int]$PartMB = 90
)

$ErrorActionPreference = "Stop"
if (!(Test-Path -LiteralPath $InputPath)) {
  throw "Input file not found: $InputPath"
}

$file = Get-Item -LiteralPath $InputPath
$partSize = $PartMB * 1MB
$buffer = New-Object byte[] (4MB)
$index = 0

$stream = [System.IO.File]::OpenRead($file.FullName)
try {
  while ($stream.Position -lt $stream.Length) {
    $partPath = "{0}.part{1:D3}" -f $file.FullName, $index
    $out = [System.IO.File]::Create($partPath)
    try {
      $written = 0L
      while ($written -lt $partSize -and $stream.Position -lt $stream.Length) {
        $toRead = [Math]::Min($buffer.Length, $partSize - $written)
        $read = $stream.Read($buffer, 0, [int]$toRead)
        if ($read -le 0) { break }
        $out.Write($buffer, 0, $read)
        $written += $read
      }
    } finally {
      $out.Dispose()
    }
    $index++
  }
} finally {
  $stream.Dispose()
}

Write-Host "Created $index parts next to $($file.FullName)"
