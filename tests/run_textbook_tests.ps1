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
    @{ Stem = "ottextbook_palatino";              Markers = @("OTTEXTBOOK-PALATINO"); Packages = @("mathpazo", "palatino") }
)

function Test-PackageMissing {
    param([string]$Name)
    if (-not (Get-Command miktex -ErrorAction SilentlyContinue)) { return $false }
    return [bool](& miktex packages info $Name | Select-String -Pattern "^isInstalled:\s*false")
}

Push-Location $root
try {
    $outputDir = Join-Path $root "build\tests\textbook"
    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

    foreach ($document in $documents) {
        $source = "tests\$($document.Stem).tex"

        # Optional font packages: ask MiKTeX first. Building without them can start
        # a download, because MiKTeX's font helpers ignore -disable-installer.
        $missing = @($document.Packages | Where-Object { $_ -and (Test-PackageMissing $_) })
        if ($missing.Count -gt 0) {
            Write-Warning "SKIPPED ${source}: MiKTeX package(s) not installed: $($missing -join ', ')."
            continue
        }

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

    $global:LASTEXITCODE = 0
    Write-Host "All ottextbook tests passed." -ForegroundColor Green
}
finally {
    Pop-Location
}
