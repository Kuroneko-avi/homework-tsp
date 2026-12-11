param(
    [Parameter(Mandatory=$true)][string]$InputFile,
    [Parameter(Mandatory=$true)][string]$OutputFile,
    [double]$Seconds = 600,
    [int]$Seed = 20261211,
    [switch]$NoNeural
)
$ErrorActionPreference = "Stop"
$ResolvedInput = (Resolve-Path $InputFile).Path
$ResolvedOutput = [System.IO.Path]::GetFullPath($OutputFile)
$Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$Run = Join-Path $PSScriptRoot "solve_tsp.py"
$ArgsList = @($Run, "--input", $ResolvedInput, "--output", $ResolvedOutput, "--time_limit", "$Seconds", "--seed", "$Seed", "--device", "cuda")
if ($NoNeural) { $ArgsList += "--no-neural" }
& $Python @ArgsList
if ($LASTEXITCODE -ne 0) { throw "Run reported a failed component. Check the .jsonl.work directory; flushed valid submissions are preserved." }
