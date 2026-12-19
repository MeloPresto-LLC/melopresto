# SPDX-FileCopyrightText: 2026 MeloPresto LLC
# SPDX-License-Identifier: Apache-2.0

<#
.SYNOPSIS
Download, SHA-256 verify, and extract FluidR3_GM.sf2 on Windows runners.

.DESCRIPTION
Downloads the pinned Debian/Ubuntu fluid-soundfont-gm .deb package with mirror
fallbacks, verifies its SHA-256 digest, extracts FluidR3_GM.sf2 using 7-Zip
(with Python tarfile fallback), validates the RIFF/sfbk header, and writes the
resolved SoundFont path to stdout (or appends `soundfont=<path>` to
GITHUB_OUTPUT when -GitHubOutput is specified).
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$WorkDir,

    [switch]$GitHubOutput
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$sevenZip = Get-Command 7z -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1
if (-not $sevenZip -and (Test-Path "C:\Program Files\7-Zip\7z.exe")) {
    $sevenZip = "C:\Program Files\7-Zip\7z.exe"
}
if (-not $sevenZip) {
    throw "7z executable not found on runner"
}

$debExtract = Join-Path $WorkDir "deb"
$tarExtract = Join-Path $WorkDir "tar"
New-Item -ItemType Directory -Force -Path $WorkDir, $debExtract, $tarExtract | Out-Null

$debSources = @(
    @{
        Name     = "Debian fluid-soundfont-gm 3.1-6"
        FileName = "fluid-soundfont-gm_3.1-6_all.deb"
        Url      = "https://deb.debian.org/debian/pool/main/f/fluid-soundfont/fluid-soundfont-gm_3.1-6_all.deb"
        Sha256   = "9965fbcc6acee17d6f72b685d28c7f968ec64eba14645445b476d5c6cc2eee4c"
    },
    @{
        Name     = "Debian fluid-soundfont-gm 3.1-5.3"
        FileName = "fluid-soundfont-gm_3.1-5.3_all.deb"
        Url      = "https://deb.debian.org/debian/pool/main/f/fluid-soundfont/fluid-soundfont-gm_3.1-5.3_all.deb"
        Sha256   = "6f531493ac4e4d9772fd96b2488ea1790af81c196135fbdd25997da0781fc60e"
    },
    @{
        Name     = "Ubuntu fluid-soundfont-gm 3.1-5.3"
        FileName = "fluid-soundfont-gm_3.1-5.3_ubuntu_all.deb"
        Url      = "https://archive.ubuntu.com/ubuntu/pool/universe/f/fluid-soundfont/fluid-soundfont-gm_3.1-5.3_all.deb"
        Sha256   = "eadee8a07697a15789c16c542b355cdf5bc01f97f7c19d1ac8ae237c7d73fce4"
    }
)

$debPath = $null
foreach ($source in $debSources) {
    $candidatePath = Join-Path $WorkDir $source.FileName
    Write-Host "Downloading $($source.Name) from $($source.Url)..."
    & curl.exe --fail --location --retry 3 --retry-delay 5 --silent --show-error --output $candidatePath $source.Url
    if ($LASTEXITCODE -eq 0 -and (Test-Path $candidatePath)) {
        $actualSha256 = (Get-FileHash -Path $candidatePath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualSha256 -ne $source.Sha256) {
            throw "SoundFont .deb SHA-256 mismatch for $($source.Url): expected $($source.Sha256), got $actualSha256"
        }
        Write-Host "Verified $($source.Name) SHA-256: $actualSha256"
        $debPath = $candidatePath
        break
    }
    Write-Host "Download failed for $($source.Url) (exit $LASTEXITCODE); trying next mirror..."
}
if (-not $debPath) {
    throw "Failed to download fluid-soundfont-gm .deb from all configured mirrors"
}

$pyExtractSf2 = @(
    'import pathlib, shutil, sys, tarfile'
    'src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])'
    'dst.mkdir(parents=True, exist_ok=True)'
    'with tarfile.open(src, "r:*") as tf:'
    '    for m in tf.getmembers():'
    '        if m.isfile() and m.name.lower().endswith(".sf2"):'
    '            with tf.extractfile(m) as r, (dst / pathlib.Path(m.name).name).open("wb") as w:'
    '                shutil.copyfileobj(r, w)'
) -join "`n"

& $sevenZip x -y "-o$debExtract" $debPath | Out-Null
if ($LASTEXITCODE -ne 0) { throw "7z failed extracting .deb ($LASTEXITCODE)" }

$debFiles = @(Get-ChildItem -Path $debExtract -Recurse -File)
Write-Host "Files extracted from .deb ($($debFiles.Count)):"
foreach ($f in $debFiles) {
    Write-Host "  $($f.FullName) ($($f.Length) bytes)"
}

$sf2Item = $debFiles | Where-Object { $_.Extension -ieq ".sf2" } | Sort-Object Length -Descending | Select-Object -First 1

if (-not $sf2Item) {
    $dataTar = $debFiles | Where-Object { $_.Name -ieq "data.tar" } | Select-Object -First 1

    if (-not $dataTar) {
        $dataTarCompressed = $debFiles | Where-Object { $_.Name -ilike "data.tar.*" } | Select-Object -First 1
        if (-not $dataTarCompressed) {
            $listed = ($debFiles | ForEach-Object { $_.Name }) -join ", "
            throw "Neither .sf2, data.tar, nor data.tar.* found after extracting .deb. Found: [$listed]"
        }
        Write-Host "Decompressing inner archive: $($dataTarCompressed.FullName)"
        & $sevenZip x -y "-o$debExtract" $dataTarCompressed.FullName | Out-Null
        if ($LASTEXITCODE -eq 0) {
            $debFilesAfter = @(Get-ChildItem -Path $debExtract -Recurse -File)
            $sf2Item = $debFilesAfter | Where-Object { $_.Extension -ieq ".sf2" } | Sort-Object Length -Descending | Select-Object -First 1
            $dataTar = $debFilesAfter | Where-Object { $_.Name -ieq "data.tar" } | Select-Object -First 1
        } else {
            Write-Host "7z failed decompressing $($dataTarCompressed.Name) (exit $LASTEXITCODE); falling back to Python tarfile"
            & python -c $pyExtractSf2 $dataTarCompressed.FullName $tarExtract
            if ($LASTEXITCODE -ne 0) {
                throw "Both 7z and Python tarfile failed extracting $($dataTarCompressed.FullName) ($LASTEXITCODE)"
            }
        }
    }

    if (-not $sf2Item -and $dataTar) {
        Write-Host "Extracting tar archive: $($dataTar.FullName)"
        & $sevenZip x -y "-o$tarExtract" $dataTar.FullName | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "7z failed extracting $($dataTar.Name) (exit $LASTEXITCODE); falling back to Python tarfile"
            & python -c $pyExtractSf2 $dataTar.FullName $tarExtract
            if ($LASTEXITCODE -ne 0) {
                throw "Both 7z and Python tarfile failed extracting $($dataTar.FullName) ($LASTEXITCODE)"
            }
        }
    }
}

$sf2Candidates = @()
if (Test-Path $tarExtract) {
    $sf2Candidates += @(Get-ChildItem -Path $tarExtract -Recurse -File -Filter "*.sf2")
}
if (Test-Path $debExtract) {
    $sf2Candidates += @(Get-ChildItem -Path $debExtract -Recurse -File -Filter "*.sf2")
}
$sf2Item = $sf2Candidates | Sort-Object Length -Descending | Select-Object -First 1
if (-not $sf2Item) {
    throw "No .sf2 SoundFont found after extracting fluid-soundfont-gm"
}
if ($sf2Item.Length -le 1048576) {
    throw "SoundFont $($sf2Item.FullName) is unexpectedly small ($($sf2Item.Length) bytes)"
}

$headerBytes = New-Object byte[] 12
$stream = [System.IO.File]::OpenRead($sf2Item.FullName)
try {
    $read = $stream.Read($headerBytes, 0, 12)
    if ($read -ne 12) { throw "Could not read 12-byte RIFF/sfbk header from $($sf2Item.FullName)" }
} finally {
    $stream.Dispose()
}
$riffAscii = [System.Text.Encoding]::ASCII.GetString($headerBytes, 0, 4)
$sfbkAscii = [System.Text.Encoding]::ASCII.GetString($headerBytes, 8, 4)
if ($riffAscii -ne "RIFF" -or $sfbkAscii -ne "sfbk") {
    throw "SoundFont header check failed: expected 'RIFF'/'sfbk', got '$riffAscii'/'$sfbkAscii'"
}
$sf2Sha256 = (Get-FileHash -Path $sf2Item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Host "Verified SoundFont: $($sf2Item.FullName) ($($sf2Item.Length) bytes, header=$riffAscii/$sfbkAscii, sha256=$sf2Sha256)"

if ($GitHubOutput) {
    if (-not $env:GITHUB_OUTPUT) {
        throw "GITHUB_OUTPUT environment variable is not set"
    }
    Add-Content -Path $env:GITHUB_OUTPUT -Value "soundfont=$($sf2Item.FullName)"
} else {
    Write-Output $sf2Item.FullName
}
