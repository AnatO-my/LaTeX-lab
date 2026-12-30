$ErrorActionPreference = "Stop"

function Invoke-LogSelectString {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,

        [Parameter(Mandatory = $true)]
        [string[]]$Pattern,

        [switch]$SimpleMatch,
        [switch]$Quiet,
        [int]$Attempts = 20,
        [int]$DelayMilliseconds = 250
    )

    for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
        try {
            $parameters = @{
                Path    = $Path
                Pattern = $Pattern
            }
            if ($SimpleMatch) {
                $parameters.SimpleMatch = $true
            }
            if ($Quiet) {
                $parameters.Quiet = $true
            }
            $result = Select-String @parameters
            if (-not $Quiet -or $result) {
                return $result
            }

            # TeX breaks log lines at 79 characters, so whether a message stays
            # in one piece depends on the length of the checkout path. Rejoin
            # broken lines before reporting that the text is missing.
            $text = [System.Text.StringBuilder]::new()
            foreach ($line in @(Get-Content -LiteralPath $Path)) {
                [void]$text.Append($line)
                if ($line.Length -ne 79) {
                    [void]$text.Append("`n")
                }
            }
            $parameters.Remove("Path")
            return [bool]($text.ToString() -split "`n" | Select-String @parameters)
        }
        catch [System.IO.IOException], [System.UnauthorizedAccessException] {
            if ($attempt -eq $Attempts) {
                throw
            }
            Start-Sleep -Milliseconds $DelayMilliseconds
        }
    }
}
