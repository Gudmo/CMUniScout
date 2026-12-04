[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$SavePath,

    [string]$CachePath,

    [ValidateRange(1, 65535)]
    [int]$Port = 8765,

    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Push-Location $ProjectRoot
try {
    if ($SavePath) {
        $ResolvedSave = (Resolve-Path -LiteralPath $SavePath).Path
        if (-not $CachePath) {
            $BaseName = [IO.Path]::GetFileNameWithoutExtension($ResolvedSave)
            $SafeName = $BaseName -replace '[^A-Za-z0-9._-]', '_'
            $CachePath = Join-Path $ProjectRoot "dual_scout_$SafeName.sqlite"
        }
        & python -m dual_scout import $ResolvedSave --output $CachePath
        if ($LASTEXITCODE -ne 0) {
            throw "Dual Scout import failed with exit code $LASTEXITCODE"
        }
    }
    $ServerArguments = @("-m", "dual_scout", "serve")
    if ($CachePath) {
        $ServerArguments += $CachePath
    }
    $ServerArguments += @("--port", "$Port")
    if (-not $NoBrowser) {
        $ServerArguments += "--open-browser"
    }
    & python @ServerArguments
}
finally {
    Pop-Location
}
