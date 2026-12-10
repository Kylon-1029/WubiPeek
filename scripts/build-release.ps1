[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DistRoot = Join-Path $ProjectRoot "dist"
$BuildRoot = Join-Path $ProjectRoot "build"
$ReleaseName = "WubiPeek-1.1.0-windows-x64"
$ReleaseDir = Join-Path $DistRoot $ReleaseName
$ReleaseZip = Join-Path $DistRoot "$ReleaseName.zip"
$IconPath = Join-Path $ProjectRoot "assets\WubiPeek.ico"
$VersionFile = Join-Path $ProjectRoot "packaging\version_info.txt"

Push-Location $ProjectRoot
try {
    & python -c "import PyInstaller"
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller is missing. Run: python -m pip install -r requirements-build.txt"
    }

    if (-not (Test-Path -LiteralPath $IconPath)) {
        & python (Join-Path $ProjectRoot "scripts\generate-icon.py")
        if ($LASTEXITCODE -ne 0) {
            throw "Application icon generation failed"
        }
    }

    & python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --windowed `
        --name WubiPeek `
        --icon $IconPath `
        --version-file $VersionFile `
        --add-data "$ProjectRoot\data;data" `
        --add-data "$ProjectRoot\assets;assets" `
        --paths $ProjectRoot `
        --workpath (Join-Path $BuildRoot "pyinstaller-work") `
        --specpath (Join-Path $BuildRoot "pyinstaller-spec") `
        --distpath $DistRoot `
        (Join-Path $ProjectRoot "pyside_app.py")
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed"
    }

    $ResolvedDist = [IO.Path]::GetFullPath($DistRoot)
    $ResolvedRelease = [IO.Path]::GetFullPath($ReleaseDir)
    $ReleasePrefix = $ResolvedDist + [IO.Path]::DirectorySeparatorChar
    $IsWithinDist = $ResolvedRelease.StartsWith($ReleasePrefix, [StringComparison]::OrdinalIgnoreCase)
    if (-not $IsWithinDist) {
        throw "Release directory is outside dist"
    }
    if (Test-Path -LiteralPath $ReleaseDir) {
        Remove-Item -LiteralPath $ReleaseDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path (Join-Path $ReleaseDir "licenses") -Force | Out-Null

    $ExePath = Join-Path $DistRoot "WubiPeek.exe"
    Copy-Item -LiteralPath $ExePath -Destination $ReleaseDir
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "README.md") -Destination $ReleaseDir
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "LICENSE") -Destination $ReleaseDir
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "THIRD_PARTY_NOTICES.md") -Destination $ReleaseDir
    Copy-Item `
        -LiteralPath (Join-Path $ProjectRoot "licenses\LGPL-3.0.txt") `
        -Destination (Join-Path $ReleaseDir "licenses")

    Compress-Archive -Path (Join-Path $ReleaseDir "*") -DestinationPath $ReleaseZip -Force

    $HashLines = foreach ($Path in @($ExePath, $ReleaseZip)) {
        $Hash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
        "$Hash  $([IO.Path]::GetFileName($Path))"
    }
    $HashPath = Join-Path $DistRoot "SHA256SUMS.txt"
    Set-Content -LiteralPath $HashPath -Value $HashLines -Encoding ascii

    [pscustomobject]@{
        Exe = $ExePath
        Zip = $ReleaseZip
        Hashes = $HashPath
        ExeSizeMB = [math]::Round((Get-Item -LiteralPath $ExePath).Length / 1MB, 2)
        ZipSizeMB = [math]::Round((Get-Item -LiteralPath $ReleaseZip).Length / 1MB, 2)
    } | Format-List
} finally {
    Pop-Location
}
