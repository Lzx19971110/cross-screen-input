# One-click setup for 跨屏输入 (Windows PowerShell 5+ / 7+)
# Usage: powershell -ExecutionPolicy Bypass -File .\install.ps1 -ApiKey "sk-..." [-PipIndex "https://pypi.tuna.tsinghua.edu.cn/simple"]
param(
    [string]$ApiKey = "",
    [string]$PipIndex = ""
)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$pyCmd = $null
$pyPrefix = @()
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    & $py.Source -3 -c "import sys; assert sys.version_info >= (3, 10)" 2>$null
    if ($LASTEXITCODE -eq 0) { $pyCmd = $py.Source; $pyPrefix = @("-3") }
}
if (-not $pyCmd) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        & $python.Source -c "import sys; assert sys.version_info >= (3, 10)" 2>$null
        if ($LASTEXITCODE -eq 0) { $pyCmd = $python.Source }
    }
}
if (-not $pyCmd) {
    throw "Python 3.10+ not found. Install Python from https://www.python.org (keep tcl/tk checked)."
}

Write-Host "Using Python: $pyCmd $pyPrefix"
& $pyCmd @pyPrefix -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) { throw "This Python has no tkinter. Reinstall Python from python.org with tcl/tk." }

if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv ..."
    & $pyCmd @pyPrefix -m venv .venv
}

$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "Installing dependencies ..."
$pipArgs = @("-m", "pip", "install", "-r", "requirements.txt")
if ($PipIndex) { $pipArgs += @("-i", $PipIndex) }
& $venvPy @pipArgs
if ($LASTEXITCODE -ne 0) { throw "pip install failed." }

$keyFile = Join-Path $PSScriptRoot "deepseek_key.txt"
if ($ApiKey) {
    Set-Content -LiteralPath $keyFile -Value $ApiKey.Trim() -NoNewline -Encoding ascii
    Write-Host "Saved DeepSeek key to deepseek_key.txt (gitignored)."
} elseif (-not (Test-Path $keyFile) -and -not $env:DEEPSEEK_API_KEY) {
    $entered = Read-Host "DeepSeek API Key (or press Enter to configure later)"
    if ($entered) {
        Set-Content -LiteralPath $keyFile -Value $entered.Trim() -NoNewline -Encoding ascii
        Write-Host "Saved DeepSeek key to deepseek_key.txt (gitignored)."
    }
}

Write-Host "Running self-check ..."
& $venvPy voice_type.py --check

Write-Host ""
Write-Host "Next steps:"
Write-Host "1. Start MicYou on PC and phone (output/input device: Steam Streaming Microphone)"
Write-Host "2. Start resident: .\.venv\Scripts\pythonw.exe voice_type.py"
Write-Host "3. Phone browser: http://<PC-IP>:8765/ then Add to Home Screen"
Write-Host "4. Click an input box on PC, press Alt+S or tap the phone button, then speak"
