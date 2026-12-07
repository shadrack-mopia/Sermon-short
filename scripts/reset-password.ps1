# Make a one-time password reset link for an account (for an owner who is locked out).
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\reset-password.ps1 -Email you@example.com [-Minutes 60]
param([Parameter(Mandatory = $true)][string]$Email, [int]$Minutes = 60, [int]$WebPort = 3100)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$be = Join-Path $root "backend"
$py = "$be\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "No Python environment found at backend\.venv. Run scripts\setup.ps1 first." }
Push-Location $be
try {
    & $py scripts\reset_password.py --email $Email --minutes $Minutes --base-url "http://localhost:$WebPort"
} finally {
    Pop-Location
}
