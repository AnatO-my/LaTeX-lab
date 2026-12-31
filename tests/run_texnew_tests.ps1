param(
    [string]$Python = "python"
)

# texnew suite: the packages added with the texnew merge (otdeco, the genre
# packages, the kit options and the two theme presets), then every texnew
# template created from scratch and built, with its variants, a generated table
# and figure, a renamed part, every paper journal, and an export that builds without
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

# True only when MiKTeX knows the package and has not installed it. TeX Live and
# others answer false, so the build itself decides there.
function Test-PackageMissing {
    param([string]$Name)
    if (-not (Get-Command miktex -ErrorAction SilentlyContinue)) { return $false }
    return [bool](& miktex packages info $Name | Select-String -Pattern "^isInstalled:\s*false")
}

# Runs texnew in the current folder and fails the suite if it fails.
function Invoke-Texnew {
    param([string[]]$Arguments, [string]$Failure)
    & $Python @pythonArgs $texnew @Arguments
    if ($LASTEXITCODE -ne 0) { throw $Failure }
}

# Adds a table and a figure with texnew, puts both in main.tex and builds.
function Test-GeneratedFloats {
    param([string]$Label)
    # --into a file of its own: without --into, texnew copies to the clipboard.
    Set-Content -Path "smoke-snippet.tex" -Value "% receives the table and the figure" -Encoding Ascii
    Invoke-Texnew @("add", "table", "Smoke data", "--into", "smoke-snippet.tex") "texnew add table failed for $Label"
    Invoke-Texnew @("add", "figure", $picture, "--caption", "Smoke picture", "--width", "0.3", "--into", "smoke-snippet.tex") "texnew add figure failed for $Label"
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $main = Join-Path (Get-Location).Path "main.tex"
    $text = [System.IO.File]::ReadAllText($main)
    # Inside the letter, the poster's last block or the last frame; otherwise at the end.
    $at = $text.LastIndexOf("\end{document}")
    if ($text.Contains("\closing{")) { $at = $text.LastIndexOf("\closing{") }
    elseif ($text.Contains("{tikzposter}")) { $at = $text.IndexOf("}", $text.LastIndexOf("\block{")) + 2 }
    elseif ($text.Contains("\end{frame}")) { $at = $text.LastIndexOf("\end{frame}") }
    [System.IO.File]::WriteAllText($main, $text.Insert($at, "\input{smoke-snippet}`n"), $utf8)
    Invoke-Texnew @("build") "texnew build failed for $Label with a generated table and figure"
}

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

    Add-Type -AssemblyName System.Drawing
    $picture = Join-Path $projects "smoke-picture.png"
    $bitmap = New-Object System.Drawing.Bitmap(40, 20)
    $bitmap.Save($picture, [System.Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()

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
            if (-not (Test-Path "build\main.pdf")) {
                throw "Expected PDF is missing for the $template template"
            }

            $meta = Get-Content -Raw -Encoding UTF8 (Join-Path $root "tools\texnew\templates\$template\template.json") | ConvertFrom-Json

            # Every other version of the document, e.g. exam answers and slide handouts.
            if ($meta.variants) {
                foreach ($variant in $meta.variants.PSObject.Properties) {
                    Invoke-Texnew @("build", "--variant", $variant.Name) "texnew build --variant $($variant.Name) failed for the $template template"
                    if (-not (Test-Path "build\$($variant.Value.jobname).pdf")) {
                        throw "Expected PDF is missing for the $template template, variant $($variant.Name)"
                    }
                    Write-Host "PASS variant: $template $($variant.Name)" -ForegroundColor Green
                }
            }

            # Renaming a part changes the title printed in the document, not only the file name.
            if ($meta.add) {
                foreach ($kind in $meta.add.PSObject.Properties) {
                    if ($kind.Value.body -notmatch "\{\{\{title\}\}\}|\{\{number\}\}: \{\{title\}\}") {
                        continue    # quiz questions have no heading
                    }
                    Invoke-Texnew @("add", $kind.Name, "Smoke old heading") "texnew add $($kind.Name) failed for the $template template"
                    Invoke-Texnew @("rename", $kind.Name, "smoke-old-heading", "Smoke new heading") "texnew rename $($kind.Name) failed for the $template template"
                    $renamed = @(Get-ChildItem -File $kind.Value.dir -Filter "*smoke-new-heading.tex")
                    if ($renamed.Count -ne 1 -or -not (Select-String -Path $renamed[0].FullName -SimpleMatch "Smoke new heading" -Quiet)) {
                        throw "texnew rename left the old heading in a $template $($kind.Name)"
                    }
                }
            }

            Test-GeneratedFloats "the $template template"
        }
        finally {
            Pop-Location
        }
        Write-Host "PASS template: $template" -ForegroundColor Green
    }

    # ------------------------------------------------------------ every paper journal
    $journalClasses = @{ elsevier = "elsarticle"; ieee = "ieeetran" }    # the ones MiKTeX may lack
    $journals = Get-ChildItem -Directory (Join-Path $root "tools\texnew\templates\paper\variants") | ForEach-Object { $_.Name }
    foreach ($journal in $journals) {
        if ($journalClasses.ContainsKey($journal) -and (Test-PackageMissing $journalClasses[$journal])) {
            Write-Warning "SKIPPED paper journal ${journal}: MiKTeX package not installed: $($journalClasses[$journal])."
            continue
        }
        Write-Host "Creating and building the $journal paper..." -ForegroundColor Cyan
        Invoke-Texnew @("new", "paper", "Smoke journal $journal", "-y", "--no-git", "--dir", $projects, "--set", "journal=$journal") "texnew could not create a $journal paper"
        Push-Location (Join-Path $projects "smoke-journal-$journal")
        try {
            Invoke-Texnew @("build") "texnew build failed for the $journal paper"
            if (-not (Test-Path "build\main.pdf")) { throw "Expected PDF is missing for the $journal paper" }
            Test-GeneratedFloats "the $journal paper"
        }
        finally {
            Pop-Location
        }
        Write-Host "PASS paper journal: $journal" -ForegroundColor Green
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
