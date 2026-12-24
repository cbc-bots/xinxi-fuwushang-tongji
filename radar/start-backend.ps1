$ErrorActionPreference = 'SilentlyContinue'
$radarDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$statusUrl = 'http://127.0.0.1:18737/api/status'

try {
  $existing = Invoke-WebRequest -Uri $statusUrl -UseBasicParsing -TimeoutSec 2
  if ($existing.StatusCode -eq 200) {
    Write-Host '声澜舆情后台已在运行：http://127.0.0.1:18737'
    exit 0
  }
} catch {}

$python = (Get-Command python.exe).Source
if (-not $python) {
  Write-Host '未找到 python.exe，请先安装 Python 3.10+'
  exit 1
}

Start-Process -FilePath $python -ArgumentList 'server.py' -WorkingDirectory $radarDir -WindowStyle Hidden
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep -Milliseconds 500
  try {
    $ready = Invoke-WebRequest -Uri $statusUrl -UseBasicParsing -TimeoutSec 2
    if ($ready.StatusCode -eq 200) {
      Write-Host '声澜舆情后台已在后台运行（无控制台窗口）：http://127.0.0.1:18737'
      exit 0
    }
  } catch {}
}
Write-Host '启动超时，请检查 Python 环境或端口 18737 占用情况'
exit 1
