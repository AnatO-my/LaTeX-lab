<#
.SYNOPSIS
    Tests for ottextbook: header behaviour, options after each OT class, and
    the error for an invalid option.

        powershell -ExecutionPolicy Bypass -File tests\run_textbook_tests.ps1
#>

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "powershell_log_helpers.ps1")

$documents = @(
    @{ Stem = "ottextbook_article_smoke";         Markers = @("OTTEXTBOOK-ARTICLE:[Chapter 3", "OTTEXTBOOK-RUNNING:[Summary]") }
    @{ Stem = "ottextbook_book_smoke";            Markers = @("OTTEXTBOOK-FRONT:[Preface]", "OTTEXTBOOK-BOOK:[Chapter 1 \textperiodcentered  Waves]") }
    @{ Stem = "ottextbook_options_otscience";     Markers = @("OTTEXTBOOK-OPTIONS:otscience") }
    @{ Stem = "ottextbook_options_studentnotes";  Markers = @("OTTEXTBOOK-OPTIONS:studentnotes") }
    @{ Stem = "ottextbook_options_physicsquiz";   Markers = @("OTTEXTBOOK-OPTIONS:physicsquiz") }
    @{ Stem = "ottextbook_options_otengineering"; Markers = @("OTTEXTBOOK-OPTIONS:otengineering") }
)

Push-Location $root
try {
    $outputDir = Join-Path $root "build\tests\textbook"
    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

    foreach ($document in $documents) {
        $source = "tests\$($document.Stem).tex"
        Write-Host "Building $source..." -ForegroundColor Cyan
        & latexmk -pdf -g -interaction=nonstopmode -halt-on-error "-outdir=$outputDir" $source
        if ($LASTEXITCODE -ne 0) { throw "LaTeX compilation failed for $source" }

        $log = Join-Path $outputDir "$($document.Stem).log"
        foreach ($marker in $document.Markers) {
            if (-not (Invoke-LogSelectString -Path $log -SimpleMatch -Pattern $marker -Quiet)) {
                throw "$source did not emit expected marker: $marker"
            }
        }
        Write-Host "PASS $source" -ForegroundColor Green
    }

    $source = "tests\ottextbook_invalid_option.tex"
    Write-Host "Building expected-failure test $source..." -ForegroundColor Yellow
    & latexmk -pdf -g -interaction=nonstopmode -halt-on-error "-outdir=$outputDir" $source
    if ($LASTEXITCODE -eq 0) { throw "$source unexpectedly compiled successfully." }
    $log = Join-Path $outputDir "ottextbook_invalid_option.log"
    if (-not (Invoke-LogSelectString -Path $log -SimpleMatch -Pattern "Invalid body option: comic" -Quiet)) {
        throw "$source failed without the expected package error."
    }
    Write-Host "PASS expected failure: $source" -ForegroundColor Green

    # The Palatino fonts are an optional download. Installing them is the user's
    # choice, so a missing font is reported as a skip and never prompts.
    $source = "ottextbook_palatino.tex"
    Write-Host "Building tests\$source..." -ForegroundColor Cyan
    $savedInputs = $env:TEXINPUTS
    $env:TEXINPUTS = "$root/src/classes;$root/src/packages;$savedInputs"
    Push-Location tests
    try {
        & pdflatex -disable-installer -interaction=nonstopmode -halt-on-error "-output-directory=$outputDir" $source
        $built = ($LASTEXITCODE -eq 0)
    }
    finally {
        Pop-Location
        $env:TEXINPUTS = $savedInputs
    }
    $log = Join-Path $outputDir "ottextbook_palatino.log"
    if ($built -and (Invoke-LogSelectString -Path $log -SimpleMatch -Pattern "OTTEXTBOOK-PALATINO" -Quiet)) {
        Write-Host "PASS tests\$source" -ForegroundColor Green
    }
    elseif (Invoke-LogSelectString -Path $log -Pattern @("not loadable", "File .(mathpazo\.sty|\S*ppl\.fd). not found") -Quiet) {
        Write-Warning "SKIPPED tests\${source}: the Palatino fonts are not installed (MiKTeX packages mathpazo and palatino)."
    }
    else {
        throw "tests\$source failed."
    }

    $global:LASTEXITCODE = 0
    Write-Host "All ottextbook tests passed." -ForegroundColor Green
}
finally {
    Pop-Location
}
