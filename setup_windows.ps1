param([switch]$RebuildNative)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Check-Exit([string]$Step) { if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit $LASTEXITCODE)." } }
py -3.13 -m venv .venv
Check-Exit "Create Python 3.13 environment"
$Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $Python -m pip install --upgrade pip
Check-Exit "Update pip"
& $Python -m pip install -r requirements.txt
Check-Exit "Install NumPy and SciPy"
# Verified cp313 Windows x64 wheel; CUDA runtime is in the wheel. A compatible NVIDIA driver is required.
& $Python -m pip install "torch==2.9.1" --index-url https://download.pytorch.org/whl/cu128
Check-Exit "Install CUDA PyTorch"
if ($RebuildNative -or !(Test-Path "bin\tsp_lkh.exe")) {
    & $Python -m pip install cmake
    Check-Exit "Install CMake"
    & $Python scripts\build_native.py
    Check-Exit "Build native solver (Visual Studio C++ Build Tools or MinGW required)"
}
& $Python scripts\check_environment.py --require-cuda --require-python313 --output environment_check.json
Check-Exit "Verify actual CUDA kernels and native solver"
Write-Host "Setup and local smoke tests passed. Run .\run_windows.ps1 -InputFile <file> -OutputFile <new-output.jsonl>."
