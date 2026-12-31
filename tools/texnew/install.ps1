# Puts this folder (LaTeX-lab\tools\texnew) at the front of your user PATH so
# `texnew` works in any new terminal. Nothing is copied: texnew runs from
# LaTeX-lab, so pulling LaTeX-lab updates it too.
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
if (-not $py) {
    Write-Warning "Python 3 was not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again."
    exit 1
}

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not $userPath) { $userPath = "" }
$parts = @($userPath -split ";" | Where-Object { $_ -ne "" })

# Other folders with a texnew launcher (an older stand-alone copy, say) would
# be found first if they came earlier; this folder goes to the front.
$others = @($parts | Where-Object { $_ -ne $dir -and (Test-Path (Join-Path $_ "texnew.cmd")) })
$rest = @($parts | Where-Object { $_ -ne $dir })
[Environment]::SetEnvironmentVariable("Path", ((@($dir) + $rest) -join ";"), "User")
Write-Host "texnew on your PATH: $dir"
foreach ($other in $others) {
    Write-Host "Another texnew is also on your PATH: $other"
    Write-Host "  This one now comes first. Remove that folder from PATH (or delete it) when you no longer need it."
}

if (-not (Get-Command pdflatex -ErrorAction SilentlyContinue)) {
    Write-Warning "pdflatex was not found. You can still create projects, but 'texnew build' needs MiKTeX or TeX Live."
}

Write-Host ""
Write-Host "Done. Open a NEW terminal and try:"
Write-Host "    texnew lab"
Write-Host "    texnew list"
Write-Host "    texnew            (asks you step by step)"
