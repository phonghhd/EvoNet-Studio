<#
.SYNOPSIS
    EvoNet-Studio v3.0 — Native Windows PowerShell Installer & Launcher.
.DESCRIPTION
    Detects Python 3.10-3.14, creates an isolated virtual environment, configures UTF-8
    encoding for Vietnamese text, installs dependencies (CPU/Edge or CUDA GPU), verifies
    the installation with `evonet doctor`, and optionally launches Studio immediately.
.EXAMPLE
    .\setup.ps1
    .\setup.ps1 -Gpu -Launch
#>
[CmdletBinding()]
param(
    [switch]$Gpu,
    [switch]$Offline,
    [switch]$Launch,
    [int]$Port = 7860
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  EvoNet-Studio v3.0 — Sovereign AI Control Plane (Windows)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Locate compatible Python interpreter (3.10+)
$PythonCmd = $null
foreach ($candidate in @("py -3", "python", "python3")) {
    try {
        $parts = $candidate -split " "
        $verOut = & $parts[0] @($parts[1..($parts.Length-1)] + @("-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")) 2>$null
        if ($LASTEXITCODE -eq 0 -and $verOut) {
            $v = [version]$verOut.Trim()
            if ($v -ge [version]"3.10") {
                $PythonCmd = $candidate
                Write-Host "[OK] Found Python $verOut ($candidate)" -ForegroundColor Green
                break
            }
        }
    } catch {}
}

if (-not $PythonCmd) {
    Write-Error "Python 3.10+ is required. Install from https://www.python.org/downloads/ and check 'Add Python to PATH'."
    exit 1
}

# 2. Create virtual environment if missing
$VenvDir = Join-Path $PSScriptRoot "venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "[*] Creating virtual environment at $VenvDir ..." -ForegroundColor Yellow
    $parts = $PythonCmd -split " "
    & $parts[0] @($parts[1..($parts.Length-1)] + @("-m", "venv", $VenvDir))
}

# 3. Install dependencies
if (-not $Offline) {
    Write-Host "[*] Upgrading pip and installing EvoNet-Studio dependencies..." -ForegroundColor Yellow
    & $VenvPy -m pip install --upgrade pip
    if ($Gpu) {
        & $VenvPy -m pip install -r (Join-Path $PSScriptRoot "requirements-gpu.txt")
    } else {
        & $VenvPy -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")
    }
    & $VenvPy -m pip install --no-deps -e $PSScriptRoot
}

# 4. Run self-diagnostic Doctor
Write-Host "[*] Running EvoNet-Studio Doctor diagnostics..." -ForegroundColor Yellow
& $VenvPy (Join-Path $PSScriptRoot "app.py") --doctor --offline

Write-Host ""
Write-Host "[SUCCESS] EvoNet-Studio v3.0 is ready!" -ForegroundColor Green
Write-Host "  Start Studio : .\venv\Scripts\evonet.exe up --port $Port" -ForegroundColor White
Write-Host "  Or directly  : .\venv\Scripts\python.exe app.py --port $Port" -ForegroundColor White
Write-Host "  Check NodeID : .\venv\Scripts\evonet.exe node-id" -ForegroundColor White

if ($Launch) {
    Write-Host "[*] Launching EvoNet-Studio on http://127.0.0.1:$Port ..." -ForegroundColor Cyan
    & $VenvPy (Join-Path $PSScriptRoot "app.py") --port $Port
}
