param(
    [string]$Python = "python"
)

# texnew suite: the packages added with the texnew merge (otdeco, the genre
# packages, the kit options and the two theme presets), then every texnew
# template created from scratch and built, and an export that builds without
# LaTeX-lab. Run from the repository root in a MiKTeX PowerShell.

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "powershell_log_helpers.ps1")

# Prefer the Windows py launcher, as the other runners do.
$pythonArgs = @()
if (-not $PSBoundParameters.ContainsKey("Python") -and (Get-Command py -ErrorAction SilentlyContinue)) {
    $Python = "py"
    $pythonArgs = @("-3")
}

$fixtures = @(
    [pscustomobject]@{ Source = "tests\otdeco_package_smoke.tex";   Marker = "OTDECO-SMOKE:PACKAGE" },
    [pscustomobject]@{ Source = "tests\otdeco_noaliases_smoke.tex"; Marker = "OTDECO-SMOKE:NOALIASES" },
    [pscustomobject]@{ Source = "tests\otgenre_packages_smoke.tex"; Marker = "OTGENRE-SMOKE:PACKAGES" },
    [pscustomobject]@{ Source = "tests\ot_kit_options_smoke.tex";   Marker = "OTKIT-SMOKE:OPTIONS" },
    [pscustomobject]@{ Source = "tests\ot_theme_presets_smoke.tex"; Marker = "OTBEAMER-SMOKE:THEME" },
    [pscustomobject]@{ Source = "tests\otposter_theme_smoke.tex";   Marker = "OTPOSTER-SMOKE:THEME" }
)

Push-Location $root
try {
    if (-not (Get-Command latexmk -ErrorAction SilentlyContinue)) {
        throw "latexmk was not found on PATH."
    }

    # ------------------------------------------------------------ package fixtures
    $fixtureOut = Join-Path $root "build\tests\texnew-packages"
    New-Item -ItemType Directory -Force -Path $fixtureOut | Out-Null
    foreach ($fixture in $fixtures) {
        $stem = [System.IO.Path]::GetFileNameWithoutExtension($fixture.Source)
        Write-Host "Building $($fixture.Source)..." -ForegroundColor Cyan
        & latexmk -pdf -g -interaction=nonstopmode -halt-on-error "-outdir=$fixtureOut" $fixture.Source
        if ($LASTEXITCODE -ne 0) {
            throw "LaTeX compilation failed for $($fixture.Source)"
        }
        $logPath = Join-Path $fixtureOut "$stem.log"
        if (-not (Invoke-LogSelectString -Path $logPath -SimpleMatch -Pattern $fixture.Marker -Quiet)) {
            throw "$($fixture.Source) did not emit expected marker: $($fixture.Marker)"
        }
        Write-Host "PASS fixture: $($fixture.Source)" -ForegroundColor Green
    }

    # ------------------------------------------------------------ every template
    $texnew = Join-Path $root "tools\texnew\texnew.py"
    $projects = Join-Path $root "build\tests\texnew-projects"
    if (Test-Path $projects) {
        Remove-Item -Recurse -Force $projects
    }
    New-Item -ItemType Directory -Force -Path $projects | Out-Null

    $templates = Get-ChildItem -Directory (Join-Path $root "tools\texnew\templates") |
        Where-Object { -not $_.Name.StartsWith("_") } | ForEach-Object { $_.Name }
    foreach ($template in $templates) {
        Write-Host "Creating and building the $template template..." -ForegroundColor Cyan
        & $Python @pythonArgs $texnew new $template "Smoke $template" -y --no-git --dir $projects
        if ($LASTEXITCODE -ne 0) {
            throw "texnew could not create a $template project"
        }
        $project = Join-Path $projects "smoke-$template"
        Push-Location $project
        try {
            & $Python @pythonArgs $texnew build
            if ($LASTEXITCODE -ne 0) {
                throw "texnew build failed for the $template template"
            }
        }
        finally {
            Pop-Location
        }
        if (-not (Test-Path (Join-Path $project "build\main.pdf"))) {
            throw "Expected PDF is missing for the $template template"
        }
        Write-Host "PASS template: $template" -ForegroundColor Green
    }

    # ------------------------------------------------------------ export without LaTeX-lab
    $science = Join-Path $projects "smoke-science"
    Push-Location $science
    try {
        & $Python @pythonArgs $texnew export -o (Join-Path $projects "science-export.zip")
        if ($LASTEXITCODE -ne 0) {
            throw "texnew export failed"
        }
    }
    finally {
        Pop-Location
    }
    $unzipped = Join-Path $projects "science-export"
    Expand-Archive -LiteralPath (Join-Path $projects "science-export.zip") -DestinationPath $unzipped -Force
    if (-not (Test-Path (Join-Path $unzipped "otscience.cls"))) {
        throw "The export does not bundle otscience.cls"
    }
    $savedLab = $env:LATEX_LAB_ROOT
    $savedInputs = $env:TEXINPUTS
    $env:LATEX_LAB_ROOT = Join-Path $projects "no-latex-lab-here"
    $env:TEXINPUTS = ""
    Push-Location $unzipped
    try {
        & latexmk -pdf -interaction=nonstopmode main.tex
        if ($LASTEXITCODE -ne 0) {
            throw "The exported project did not build without LaTeX-lab"
        }
    }
    finally {
        Pop-Location
        $env:LATEX_LAB_ROOT = $savedLab
        $env:TEXINPUTS = $savedInputs
    }
    Write-Host "PASS export builds without LaTeX-lab" -ForegroundColor Green

    $global:LASTEXITCODE = 0
    Write-Host "All texnew tests passed." -ForegroundColor Green
}
finally {
    Pop-Location
}
