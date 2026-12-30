@echo off
setlocal EnableExtensions
title Faulty project setup

set "FAULTY_CMD=%~f0"
set "FAULTY_SCRIPT_DIR=%~dp0"
set "FAULTY_PS=%TEMP%\faulty-setup-%RANDOM%%RANDOM%.ps1"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $raw=[IO.File]::ReadAllText($env:FAULTY_CMD); $marker='##### POWERSHELL #####'; $idx=$raw.LastIndexOf($marker); if($idx -lt 0){ throw 'embedded setup script not found' }; [IO.File]::WriteAllText($env:FAULTY_PS, $raw.Substring($idx+$marker.Length), (New-Object System.Text.UTF8Encoding($false)))"
if not errorlevel 1 goto unpacked
echo.
echo [X] Could not unpack the embedded setup script.
set "RC=1"
goto report
:unpacked
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%FAULTY_PS%" %*
set "RC=%ERRORLEVEL%"
del "%FAULTY_PS%" >nul 2>&1
:report
echo.
if "%RC%"=="0" echo Setup finished successfully.
if not "%RC%"=="0" echo Setup failed with exit code %RC%.
echo "%cmdcmdline%" | find /I "%~f0" >nul
if errorlevel 1 goto done
if "%FAULTY_NO_PAUSE%"=="1" goto done
echo.
pause
:done
exit /b %RC%
##### POWERSHELL #####
#requires -Version 5.1
<#
    Faulty project one-shot setup for Windows.
    Finds or installs JDK 21, JavaFX 21 and IntelliJ IDEA, wires JavaFX into the
    IntelliJ project configuration, verifies the build and opens the project.
#>
param(
    [Parameter(Position = 0)]
    [string]$ProjectPath = ''
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

$script:DepsRoot = Join-Path $env:LOCALAPPDATA 'FaultyDeps'
$script:BackupDir = Join-Path $script:DepsRoot ('backups\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Write-Step([string]$Message) { Write-Host ''; Write-Host "==> $Message" -ForegroundColor Cyan }
function Write-Info([string]$Message) { Write-Host "    $Message" -ForegroundColor Gray }
function Write-Ok([string]$Message) { Write-Host "    [OK] $Message" -ForegroundColor Green }
function Write-Note([string]$Message) { Write-Host "    [!] $Message" -ForegroundColor Yellow }
function Write-Problem([string]$Message) { Write-Host "    [X] $Message" -ForegroundColor Red }

function Write-TextFile([string]$Path, [string]$Content) {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Content, $script:Utf8NoBom)
}

function ConvertTo-XmlAttr([string]$Value) {
    return [System.Security.SecurityElement]::Escape($Value)
}

function Save-XmlDocument($Document, [string]$Path) {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $settings = New-Object System.Xml.XmlWriterSettings
    $settings.Indent = $true
    $settings.IndentChars = '  '
    $settings.NewLineChars = "`r`n"
    $settings.Encoding = $script:Utf8NoBom
    $writer = [System.Xml.XmlWriter]::Create($Path, $settings)
    try { $Document.Save($writer) } finally { $writer.Dispose() }
}

function Backup-File([string]$Path, [string]$Name) {
    if (-not (Test-Path -LiteralPath $Path)) { return }
    if (-not (Test-Path -LiteralPath $script:BackupDir)) {
        New-Item -ItemType Directory -Path $script:BackupDir -Force | Out-Null
    }
    Copy-Item -LiteralPath $Path -Destination (Join-Path $script:BackupDir $Name) -Force
}

function Test-ProjectDir([string]$Dir) {
    if (-not $Dir) { return $false }
    if (-not (Test-Path -LiteralPath $Dir -PathType Container)) { return $false }
    return (Test-Path -LiteralPath (Join-Path $Dir 'src\ui\FacilityFaultApp.java') -PathType Leaf)
}

function Resolve-CleanPath([string]$Path) {
    $full = (Resolve-Path -LiteralPath $Path).Path
    if ($full.Length -gt 3 -and $full.EndsWith('\')) { $full = $full.TrimEnd('\') }
    return $full
}

# Quotes a single argument the way Windows programs expect, so a trailing
# backslash (for example from "%~dp0") does not escape the closing quote.
function ConvertTo-QuotedArg([string]$Value) {
    $escaped = [regex]::Replace($Value, '(\\*)"', '$1$1\"')
    $escaped = [regex]::Replace($escaped, '(\\+)$', '$1$1')
    return '"' + $escaped + '"'
}

function Find-FaultyProject([string]$Hint) {
    $candidateDirs = New-Object System.Collections.ArrayList

    if ($Hint) {
        $h = $Hint.Trim().Trim('"')
        if (-not (Test-Path -LiteralPath $h)) { throw "The path you gave does not exist: $h" }
        $item = Get-Item -LiteralPath $h
        if ($item.PSIsContainer) {
            [void]$candidateDirs.Add($item.FullName)
            $sub = Join-Path $item.FullName 'faulty'
            if (Test-Path -LiteralPath $sub -PathType Container) { [void]$candidateDirs.Add($sub) }
            foreach ($d in @(Get-ChildItem -LiteralPath $item.FullName -Directory -ErrorAction SilentlyContinue)) {
                if ($d.Name -match '(?i)^faulty$') { [void]$candidateDirs.Add($d.FullName) }
            }
        } else {
            $d = $item.Directory
            for ($k = 0; $k -lt 5 -and $d; $k++) {
                [void]$candidateDirs.Add($d.FullName)
                $d = $d.Parent
            }
        }
    }

    foreach ($base in @($env:FAULTY_SCRIPT_DIR, $PSScriptRoot)) {
        if (-not $base) { continue }
        [void]$candidateDirs.Add($base)
        [void]$candidateDirs.Add((Join-Path $base 'faulty'))
        $parent = Split-Path -Parent ($base.TrimEnd('\'))
        if ($parent) { [void]$candidateDirs.Add($parent) }
    }

    $known = @(
        (Join-Path $env:USERPROFILE 'Desktop\Projects\faulty'),
        (Join-Path $env:USERPROFILE 'Desktop\faulty'),
        (Join-Path $env:USERPROFILE 'Documents\faulty'),
        (Join-Path $env:USERPROFILE 'Downloads\faulty'),
        (Join-Path $env:USERPROFILE 'Projects\faulty'),
        (Join-Path $env:USERPROFILE 'source\repos\faulty'),
        (Join-Path $env:USERPROFILE 'OneDrive\Desktop\Projects\faulty'),
        (Join-Path $env:USERPROFILE 'OneDrive\Desktop\faulty'),
        (Join-Path $env:USERPROFILE 'OneDrive\Documents\faulty'),
        'C:\Projects\faulty',
        'D:\Projects\faulty',
        'C:\faulty',
        'D:\faulty'
    )
    foreach ($k in $known) { [void]$candidateDirs.Add($k) }

    foreach ($c in $candidateDirs) {
        if ($c -and (Test-ProjectDir $c)) { return (Resolve-CleanPath $c) }
    }

    Write-Info 'Project not in a known location. Searching Desktop, Documents and Downloads...'
    $searchRoots = @(
        (Join-Path $env:USERPROFILE 'Desktop'),
        (Join-Path $env:USERPROFILE 'Documents'),
        (Join-Path $env:USERPROFILE 'Downloads'),
        (Join-Path $env:USERPROFILE 'OneDrive\Desktop'),
        (Join-Path $env:USERPROFILE 'OneDrive\Documents'),
        'C:\Users\Public\Desktop'
    )
    foreach ($root in $searchRoots) {
        if (-not $root -or -not (Test-Path -LiteralPath $root -PathType Container)) { continue }
        $hits = @(Get-ChildItem -LiteralPath $root -Recurse -Depth 6 -File -Filter 'FacilityFaultApp.java' -ErrorAction SilentlyContinue)
        foreach ($hit in $hits) {
            $uiDir = $hit.Directory
            if ($uiDir -and $uiDir.Parent -and $uiDir.Parent.Parent) {
                $dir = $uiDir.Parent.Parent.FullName
                if (Test-ProjectDir $dir) { return $dir }
            }
        }
    }

    if ([Environment]::UserInteractive) {
        for ($try = 0; $try -lt 3; $try++) {
            try { $answer = Read-Host 'Enter the full path to the faulty project folder (or press Enter to cancel)' } catch { $answer = $null }
            if (-not $answer) { break }
            $answer = $answer.Trim().Trim('"')
            if (Test-ProjectDir $answer) { return (Resolve-CleanPath $answer) }
            $nested = Join-Path $answer 'faulty'
            if ((Test-Path -LiteralPath $nested) -and (Test-ProjectDir $nested)) { return (Resolve-CleanPath $nested) }
            Write-Note 'That folder does not look like the faulty project (missing src\ui\FacilityFaultApp.java).'
        }
    }
    return $null
}

# ---------------------------------------------------------------------------
#  Small system helpers: winget, downloads, zip extraction
# ---------------------------------------------------------------------------

function Get-WingetPath {
    $cmd = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $p = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\winget.exe'
    if (Test-Path -LiteralPath $p) { return $p }
    return $null
}

function Invoke-WingetInstall([string]$PackageId) {
    $winget = Get-WingetPath
    if (-not $winget) {
        Write-Note 'winget is not available on this PC.'
        return $false
    }
    Write-Info "Installing '$PackageId' with winget (approve the Windows prompt if one appears)..."
    $wgArgs = @('install', '--id', $PackageId, '--exact', '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements', '--silent', '--disable-interactivity')
    try {
        & $winget @wgArgs
        $code = $LASTEXITCODE
    } catch {
        Write-Note "winget could not run: $($_.Exception.Message)"
        return $false
    }
    if ($code -ne 0) {
        Write-Note "winget exited with code $code; I will verify whether the package actually installed."
        return $false
    }
    return $true
}

function Get-RemoteFile([string]$Url, [string]$Destination) {
    $dir = Split-Path -Parent $Destination
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue }
    Write-Info "Downloading: $Url"
    $curl = Join-Path $env:SystemRoot 'System32\curl.exe'
    if (Test-Path -LiteralPath $curl) {
        & $curl -L --fail --progress-bar --retry 2 --output $Destination $Url
        if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $Destination) -and ((Get-Item -LiteralPath $Destination).Length -gt 0)) { return $true }
        Write-Note "curl download failed (exit code $LASTEXITCODE)."
        return $false
    }
    try {
        $wc = New-Object System.Net.WebClient
        $wc.DownloadFile($Url, $Destination)
        return ((Test-Path -LiteralPath $Destination) -and ((Get-Item -LiteralPath $Destination).Length -gt 0))
    } catch {
        Write-Note "Download failed: $($_.Exception.Message)"
        return $false
    }
}

function Expand-Zip([string]$ZipPath, [string]$Destination) {
    if (-not (Test-Path -LiteralPath $Destination)) { New-Item -ItemType Directory -Path $Destination -Force | Out-Null }
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    if (Test-Path -LiteralPath $tar) {
        & $tar -xf $ZipPath -C $Destination
        if ($LASTEXITCODE -eq 0) { return }
        Write-Note 'tar extraction failed, falling back to Expand-Archive.'
    }
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $Destination -Force
}

# ---------------------------------------------------------------------------
#  JDK 21
# ---------------------------------------------------------------------------

function Get-JdkInfo {
    param([string]$Home2)
    if (-not $Home2) { return $null }
    $clean = ($Home2.Trim().Trim('"')) -replace '/', '\'
    $java = Join-Path $clean 'bin\java.exe'
    $javac = Join-Path $clean 'bin\javac.exe'
    if (-not (Test-Path -LiteralPath $java -PathType Leaf) -or -not (Test-Path -LiteralPath $javac -PathType Leaf)) { return $null }
    $version = $null
    $vendor = $null
    $rel = Join-Path $clean 'release'
    if (Test-Path -LiteralPath $rel) {
        foreach ($line in [System.IO.File]::ReadAllLines($rel)) {
            if ($line -match '^JAVA_VERSION="([^"]+)"') { $version = $Matches[1] }
            elseif ($line -match '^IMPLEMENTOR="([^"]+)"') { $vendor = $Matches[1] }
        }
    }
    if (-not $version) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try { $out = (& $java -version 2>&1 | Out-String) } catch { $out = '' } finally { $ErrorActionPreference = $prevEap }
        if ($out -match 'version "([^"]+)"') { $version = $Matches[1] }
    }
    if (-not $version) { return $null }
    $major = ($version -split '[\.\-_\+]')[0]
    return [pscustomobject]@{
        Home    = (Resolve-CleanPath $clean)
        Version = $version
        Major   = $major
        Vendor  = $vendor
        Java    = $java
        Javac   = $javac
    }
}

function Find-Jdk21 {
    $candidates = New-Object System.Collections.Generic.List[string]

    if ($env:JAVA_HOME) { $candidates.Add($env:JAVA_HOME) }

    $javaCmd = Get-Command java.exe -ErrorAction SilentlyContinue
    if ($javaCmd) {
        $binDir = Split-Path -Parent $javaCmd.Source
        if ($binDir) { $candidates.Add((Split-Path -Parent $binDir)) }
    }

    # JDKs already registered in any IntelliJ IDEA config
    $jb = Join-Path $env:APPDATA 'JetBrains'
    if (Test-Path -LiteralPath $jb) {
        foreach ($cfg in @(Get-ChildItem -LiteralPath $jb -Directory -ErrorAction SilentlyContinue)) {
            $tbl = Join-Path $cfg.FullName 'options\jdk.table.xml'
            if (-not (Test-Path -LiteralPath $tbl)) { continue }
            try {
                [xml]$x = Get-Content -LiteralPath $tbl -Raw -Encoding UTF8
                foreach ($n in @($x.SelectNodes('/application/component[@name="ProjectJdkTable"]/jdk/homePath'))) {
                    if ($n -and $n.HasAttribute('value')) { $candidates.Add(($n.GetAttribute('value') -replace '/', '\')) }
                }
            } catch { }
        }
    }

    $patterns = @(
        (Join-Path $env:ProgramFiles 'Eclipse Adoptium\jdk-21*'),
        (Join-Path $env:ProgramFiles 'Java\jdk-21*'),
        (Join-Path $env:ProgramFiles 'Microsoft\jdk-21*'),
        (Join-Path $env:ProgramFiles 'BellSoft\*21*'),
        (Join-Path $env:ProgramFiles 'Zulu\zulu-21*'),
        (Join-Path $env:ProgramFiles 'Amazon Corretto\jdk21*'),
        (Join-Path $env:ProgramFiles 'SapMachine\*21*'),
        (Join-Path $env:ProgramFiles 'Semeru\*21*'),
        (Join-Path $env:ProgramFiles 'OpenJDK\*21*'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Eclipse Adoptium\jdk-21*'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Java\jdk-21*'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Microsoft\jdk-21*'),
        (Join-Path $script:DepsRoot 'jdk-21*'),
        (Join-Path $script:DepsRoot 'jdk21'),
        (Join-Path $env:USERPROFILE 'jdk-21*'),
        (Join-Path $env:USERPROFILE 'java\jdk-21*'),
        'C:\jdk-21*',
        'D:\jdk-21*',
        'C:\Java\jdk-21*',
        'C:\Program Files\Eclipse Adoptium\jdk-21*'
    )
    foreach ($pattern in $patterns) {
        foreach ($hit in @(Get-Item -Path $pattern -ErrorAction SilentlyContinue)) {
            if ($hit -and $hit.PSIsContainer) { $candidates.Add($hit.FullName) }
        }
    }

    # Non-standard folders such as D:\jdk21: look up to two levels deep on every fixed drive
    $skipTop = @('Windows', 'Program Files', 'Program Files (x86)', 'ProgramData', 'Users', '$Recycle.Bin', 'System Volume Information', 'PerfLogs', 'Recovery', 'MSOCache', 'Config.Msi', 'Documents and Settings')
    try {
        foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
            if ($drive.DriveType -ne 'Fixed' -or -not $drive.IsReady) { continue }
            $root = $drive.RootDirectory.FullName
            foreach ($top in @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue)) {
                if (($top.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
                if ($skipTop -contains $top.Name) { continue }
                if ($top.Name -match '(?i)jdk.*21|21.*jdk') { $candidates.Add($top.FullName) }
                foreach ($sub in @(Get-ChildItem -LiteralPath $top.FullName -Directory -ErrorAction SilentlyContinue)) {
                    if (($sub.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
                    if ($sub.Name -match '(?i)jdk.*21|21.*jdk') { $candidates.Add($sub.FullName) }
                }
            }
        }
    } catch { }

    $valid = New-Object System.Collections.ArrayList
    $seen = @{}
    foreach ($cand in $candidates) {
        if (-not $cand) { continue }
        $key = ($cand -replace '/', '\').TrimEnd('\').ToLowerInvariant()
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key] = $true
        $info = Get-JdkInfo $cand
        if ($info -and $info.Major -eq '21') { [void]$valid.Add($info) }
    }
    if ($valid.Count -eq 0) { return $null }
    $sorted = @($valid | Sort-Object @{Expression = { try { [version]$_.Version } catch { [version]'0.0' } }; Descending = $true })
    return $sorted[0]
}

function Install-Jdk21 {
    if (Get-WingetPath) {
        [void](Invoke-WingetInstall 'EclipseAdoptium.Temurin.21.JDK')
        $jdk = Find-Jdk21
        if ($jdk) { return $jdk }
        Write-Note 'winget did not produce a detectable JDK 21; falling back to a direct download.'
    } else {
        Write-Note 'winget is unavailable; using a direct download for JDK 21.'
    }

    $url = 'https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/hotspot/normal/eclipse'
    $zip = Join-Path $script:DepsRoot 'downloads\temurin-21-jdk.zip'
    if (-not (Get-RemoteFile -Url $url -Destination $zip)) { return $null }
    Write-Info 'Extracting JDK 21 (about 190 MB unpacked, please wait)...'
    $extract = Join-Path $script:DepsRoot 'jdk21-extract'
    if (Test-Path -LiteralPath $extract) { Remove-Item -LiteralPath $extract -Recurse -Force -ErrorAction SilentlyContinue }
    try {
        Expand-Zip -ZipPath $zip -Destination $extract
        $javacHit = @(Get-ChildItem -LiteralPath $extract -Recurse -Filter 'javac.exe' -File -ErrorAction SilentlyContinue | Select-Object -First 1)
        if ($javacHit.Count -eq 0) { return $null }
        $jdkDir = $javacHit[0].Directory.Parent.FullName
        $target = Join-Path $script:DepsRoot 'jdk-21'
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue }
        Move-Item -LiteralPath $jdkDir -Destination $target
        Remove-Item -LiteralPath $extract -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
    } catch {
        Write-Note "Direct JDK download/extract failed: $($_.Exception.Message)"
        return $null
    }
    return (Get-JdkInfo $target)
}

# ---------------------------------------------------------------------------
#  IntelliJ IDEA
# ---------------------------------------------------------------------------

function Get-IdeaInfo {
    param([string]$Dir)
    if (-not $Dir) { return $null }
    $clean = $Dir.Trim().Trim('"')
    if (-not (Test-Path -LiteralPath $clean -PathType Container)) { return $null }
    $exe = Join-Path $clean 'bin\idea64.exe'
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { return $null }
    $ver = $null
    $dataDir = $null
    $code = $null
    $pi = Join-Path $clean 'product-info.json'
    if (Test-Path -LiteralPath $pi) {
        try {
            $j = Get-Content -LiteralPath $pi -Raw -Encoding UTF8 | ConvertFrom-Json
            $ver = [string]$j.version
            $dataDir = [string]$j.dataDirectoryName
            $code = [string]$j.productCode
        } catch { }
    }
    return [pscustomobject]@{
        Home        = (Resolve-CleanPath $clean)
        Exe         = (Resolve-CleanPath $exe)
        Version     = $ver
        DataDirName = $dataDir
        ProductCode = $code
    }
}

function Find-Idea {
    $dirs = New-Object System.Collections.ArrayList

    if ($env:IDEA_HOME) { [void]$dirs.Add($env:IDEA_HOME) }

    foreach ($name in @('idea64.exe', 'idea.exe', 'idea.cmd', 'idea.bat')) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source) {
            $binDir = Split-Path -Parent $cmd.Source
            if ($binDir) { [void]$dirs.Add((Split-Path -Parent $binDir)) }
        }
    }

    $globs = @()
    $globs += (Join-Path $env:ProgramFiles 'JetBrains\IntelliJ IDEA*\bin\idea64.exe')
    if (${env:ProgramFiles(x86)}) { $globs += (Join-Path ${env:ProgramFiles(x86)} 'JetBrains\IntelliJ IDEA*\bin\idea64.exe') }
    $globs += (Join-Path $env:LOCALAPPDATA 'Programs\IntelliJ IDEA*\bin\idea64.exe')
    $globs += (Join-Path $env:LOCALAPPDATA 'Programs\JetBrains\IntelliJ IDEA*\bin\idea64.exe')
    $globs += (Join-Path $env:LOCALAPPDATA 'JetBrains\Toolbox\apps\IDEA-*\ch-*\*\bin\idea64.exe')
    $globs += (Join-Path $env:LOCALAPPDATA 'JetBrains\Toolbox\apps\IDEA-*\*\*\bin\idea64.exe')
    $globs += 'D:\intelji\IntelliJ IDEA*\bin\idea64.exe'
    $globs += 'C:\intelji\IntelliJ IDEA*\bin\idea64.exe'
    $globs += 'D:\JetBrains\IntelliJ IDEA*\bin\idea64.exe'
    $globs += 'C:\JetBrains\IntelliJ IDEA*\bin\idea64.exe'
    foreach ($glob in $globs) {
        if (-not $glob) { continue }
        foreach ($hit in @(Get-Item -Path $glob -ErrorAction SilentlyContinue)) {
            if ($hit -and $hit.PSIsContainer) { [void]$dirs.Add($hit.FullName) }
        }
    }

    # Registry (normal installs from the JetBrains installer / winget)
    $regRoots = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($rr in $regRoots) {
        foreach ($key in @(Get-ItemProperty -Path $rr -ErrorAction SilentlyContinue)) {
            $dn = [string]$key.DisplayName
            if ($dn -notmatch '(?i)IntelliJ IDEA') { continue }
            if ($key.InstallLocation) { [void]$dirs.Add(([string]$key.InstallLocation).Trim().Trim('"')) }
            if ($key.DisplayIcon) {
                $ico = ([string]$key.DisplayIcon).Trim().Trim('"')
                $ico = ($ico -split ',')[0].Trim('"')
                if ($ico -match '(?i)\\bin\\idea64\.exe$') {
                    $binDir = Split-Path -Parent $ico
                    if ($binDir) { [void]$dirs.Add((Split-Path -Parent $binDir)) }
                }
            }
        }
    }

    # Non-standard folders on fixed drives (for example D:\intelji\IntelliJ IDEA 2026.2.3)
    $skipTop = @('Windows', 'Program Files', 'Program Files (x86)', 'ProgramData', 'Users', '$Recycle.Bin', 'System Volume Information', 'PerfLogs', 'Recovery', 'MSOCache', 'Config.Msi', 'Documents and Settings')
    try {
        foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
            if ($drive.DriveType -ne 'Fixed' -or -not $drive.IsReady) { continue }
            $root = $drive.RootDirectory.FullName
            foreach ($top in @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue)) {
                if (($top.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
                if ($skipTop -contains $top.Name) { continue }
                $probe = @($top)
                $probe += @(Get-ChildItem -LiteralPath $top.FullName -Directory -ErrorAction SilentlyContinue)
                foreach ($p in $probe) {
                    if (Test-Path -LiteralPath (Join-Path $p.FullName 'bin\idea64.exe') -PathType Leaf) {
                        [void]$dirs.Add($p.FullName)
                    }
                }
            }
        }
    } catch { }

    $results = New-Object System.Collections.ArrayList
    $seen = @{}
    foreach ($d in $dirs) {
        if (-not $d) { continue }
        $info = Get-IdeaInfo $d
        if (-not $info) { continue }
        $k = $info.Home.ToLowerInvariant()
        if ($seen.ContainsKey($k)) { continue }
        $seen[$k] = $true
        [void]$results.Add($info)
    }
    if ($results.Count -eq 0) { return $null }
    $sorted = @($results | Sort-Object @{Expression = { try { [version]$_.Version } catch { [version]'0.0' } }; Descending = $true }, @{Expression = { $_.Home }; Descending = $false })
    return $sorted[0]
}

function Install-Idea {
    $pkg = 'JetBrains.IntelliJIDEA.Community'
    if ($env:FAULTY_IDEA_PACKAGE) { $pkg = $env:FAULTY_IDEA_PACKAGE }
    [void](Invoke-WingetInstall $pkg)
    return (Find-Idea)
}

function Get-IdeaConfigDir([object]$Idea) {
    $base = Join-Path $env:APPDATA 'JetBrains'
    if ($env:FAULTY_IDEA_CONFIG_DIR) { return $env:FAULTY_IDEA_CONFIG_DIR }
    if ($Idea -and $Idea.DataDirName) { return (Join-Path $base $Idea.DataDirName) }
    if ($Idea -and $Idea.Version) {
        $parts = @($Idea.Version -split '\.')
        $mm = $parts[0]
        if ($parts.Count -gt 1) { $mm = $parts[0] + '.' + $parts[1] }
        if ($Idea.ProductCode -eq 'IC') { return (Join-Path $base ("IdeaIC" + $mm)) }
        if ($Idea.ProductCode -eq 'IU') { return (Join-Path $base ("IntelliJIdea" + $mm)) }
    }
    if (Test-Path -LiteralPath $base) {
        $candidates = @(Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^(IntelliJIdea|IdeaIC)' } | Sort-Object LastWriteTime -Descending)
        if ($candidates.Count -gt 0) { return $candidates[0].FullName }
    }
    return (Join-Path $base 'IntelliJIdea')
}

# ---------------------------------------------------------------------------
#  JavaFX 21 SDK
# ---------------------------------------------------------------------------

function Test-JavaFxDir([string]$Dir) {
    if (-not $Dir) { return $null }
    if (-not (Test-Path -LiteralPath $Dir -PathType Container)) { return $null }
    $lib = Join-Path $Dir 'lib'
    if (-not (Test-Path -LiteralPath (Join-Path $lib 'javafx.controls.jar') -PathType Leaf)) { return $null }
    if (-not (Test-Path -LiteralPath (Join-Path $lib 'javafx.base.jar') -PathType Leaf)) { return $null }
    if (-not (Test-Path -LiteralPath (Join-Path $lib 'javafx.graphics.jar') -PathType Leaf)) { return $null }
    $ver = $null
    $props = Join-Path $lib 'javafx.properties'
    if (Test-Path -LiteralPath $props -PathType Leaf) {
        foreach ($line in [System.IO.File]::ReadAllLines($props)) {
            if ($line -match '^javafx\.version=(.+)$') { $ver = $Matches[1].Trim() }
        }
    }
    if (-not $ver) { return $null }
    $major = ($ver -split '[\.\-_]')[0]
    return [pscustomobject]@{
        Home    = (Resolve-CleanPath $Dir)
        Lib     = (Resolve-CleanPath $lib)
        Version = $ver
        Major   = $major
    }
}

function Get-JavaFxFromContainer([string]$Dir) {
    if (-not $Dir) { return $null }
    $direct = Test-JavaFxDir $Dir
    if ($direct) { return $direct }
    if (-not (Test-Path -LiteralPath $Dir -PathType Container)) { return $null }
    foreach ($s in @(Get-ChildItem -LiteralPath $Dir -Directory -Filter 'javafx-sdk*' -ErrorAction SilentlyContinue)) {
        $r = Test-JavaFxDir $s.FullName
        if ($r) { return $r }
    }
    foreach ($s in @(Get-ChildItem -LiteralPath $Dir -Directory -Filter 'openjfx*' -ErrorAction SilentlyContinue)) {
        $r = Test-JavaFxDir $s.FullName
        if ($r) { return $r }
        foreach ($s2 in @(Get-ChildItem -LiteralPath $s.FullName -Directory -Filter 'javafx-sdk*' -ErrorAction SilentlyContinue)) {
            $r = Test-JavaFxDir $s2.FullName
            if ($r) { return $r }
        }
    }
    return $null
}

function Find-JavaFx21 {
    $candDirs = New-Object System.Collections.ArrayList
    if ($env:JAVAFX_HOME) { [void]$candDirs.Add($env:JAVAFX_HOME) }
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'javafx'))
    [void]$candDirs.Add((Join-Path $script:DepsRoot 'javafx'))
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'Downloads'))
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'Desktop'))
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'Documents'))
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'OneDrive\Desktop'))
    [void]$candDirs.Add((Join-Path $env:USERPROFILE 'OneDrive\Documents'))

    foreach ($n in @('javafx-sdk-21*', 'javafx-sdk-*', 'javafx-21*')) {
        foreach ($hit in @(Get-Item -Path (Join-Path $env:USERPROFILE $n) -ErrorAction SilentlyContinue)) { if ($hit) { [void]$candDirs.Add($hit.FullName) } }
        foreach ($hit in @(Get-Item -Path (Join-Path $script:DepsRoot $n) -ErrorAction SilentlyContinue)) { if ($hit) { [void]$candDirs.Add($hit.FullName) } }
    }
    foreach ($pattern in @('C:\javafx*', 'C:\Program Files\javafx*', 'C:\Program Files\JavaFX\*', 'C:\tools\javafx*', 'C:\openjfx*', 'D:\javafx*', 'C:\Program Files\openjfx*')) {
        foreach ($hit in @(Get-Item -Path $pattern -ErrorAction SilentlyContinue)) { if ($hit) { [void]$candDirs.Add($hit.FullName) } }
    }
    # javafx/openjfx* folders on Desktop / Documents / Downloads (a few levels deep)
    foreach ($base in @((Join-Path $env:USERPROFILE 'Desktop'), (Join-Path $env:USERPROFILE 'Documents'), (Join-Path $env:USERPROFILE 'Downloads'), (Join-Path $env:USERPROFILE 'OneDrive\Desktop'), (Join-Path $env:USERPROFILE 'OneDrive\Documents'))) {
        if (-not (Test-Path -LiteralPath $base -PathType Container)) { continue }
        foreach ($hit in @(Get-ChildItem -LiteralPath $base -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '(?i)javafx|openjfx' })) {
            [void]$candDirs.Add($hit.FullName)
        }
    }

    $valid = New-Object System.Collections.ArrayList
    $seen = @{}
    foreach ($c in $candDirs) {
        if (-not $c) { continue }
        $info = Get-JavaFxFromContainer $c
        if (-not $info -or $info.Major -ne '21') { continue }
        $key = $info.Home.ToLowerInvariant()
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key] = $true
        [void]$valid.Add($info)
    }
    if ($valid.Count -eq 0) { return $null }
    $sorted = @($valid | Sort-Object @{Expression = { try { [version]$_.Version } catch { [version]'0.0' } }; Descending = $true })
    return $sorted[0]
}

function Install-JavaFx21 {
    $versions = New-Object System.Collections.Generic.List[string]
    try {
        Write-Info 'Looking up the latest JavaFX 21 release...'
        $meta = (Invoke-WebRequest -Uri 'https://repo1.maven.org/maven2/org/openjfx/javafx-controls/maven-metadata.xml' -UseBasicParsing -TimeoutSec 25).Content
        if ($meta -match '(?s)<versions>(.*?)</versions>') {
            $vs = @([regex]::Matches($Matches[1], '<version>([^<]+)</version>') | ForEach-Object { $_.Groups[1].Value.Trim() } | Where-Object { $_ -match '^21\.\d+(\.\d+)*$' })
            $vs = @($vs | Sort-Object @{Expression = { try { [version]$_ } catch { [version]'0.0' } }; Descending = $true })
            foreach ($v in $vs) { if (-not $versions.Contains($v)) { $versions.Add($v) } }
        }
    } catch {
        Write-Note "Could not read the JavaFX version list: $($_.Exception.Message)"
    }
    foreach ($pinned in @('21.0.13.1', '21.0.12')) {
        if (-not $versions.Contains($pinned)) { $versions.Add($pinned) }
    }

    $fxRoot = Join-Path $env:USERPROFILE 'javafx'
    $dlDir = Join-Path $script:DepsRoot 'downloads'
    foreach ($v in @($versions | Select-Object -First 4)) {
        $url = "https://download2.gluonhq.com/openjfx/$v/openjfx-${v}_windows-x64_bin-sdk.zip"
        $zip = Join-Path $dlDir "openjfx-${v}_windows-x64_bin-sdk.zip"
        if (-not (Get-RemoteFile -Url $url -Destination $zip)) {
            Write-Note "Could not download JavaFX $v; trying another version..."
            continue
        }
        Write-Info "Extracting JavaFX $v SDK..."
        $tmp = Join-Path $fxRoot ('_extract-' + [guid]::NewGuid().ToString('N'))
        try {
            Expand-Zip -ZipPath $zip -Destination $tmp
            $found = $null
            foreach ($d in @(Get-ChildItem -LiteralPath $tmp -Directory -ErrorAction SilentlyContinue)) {
                $inner = $d
                $nested = @(Get-ChildItem -LiteralPath $d.FullName -Directory -Filter 'javafx-sdk*' -ErrorAction SilentlyContinue)
                if ($nested.Count -gt 0) { $inner = $nested[0] }
                if (Test-JavaFxDir $inner.FullName) { $found = $inner.FullName; break }
            }
            if (-not $found) {
                Write-Note "Unexpected archive layout for JavaFX $v."
                continue
            }
            if (-not (Test-Path -LiteralPath $fxRoot)) { New-Item -ItemType Directory -Path $fxRoot -Force | Out-Null }
            $dest = Join-Path $fxRoot ('javafx-sdk-' + $v)
            if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force -ErrorAction SilentlyContinue }
            Move-Item -LiteralPath $found -Destination $dest
            $info = Test-JavaFxDir $dest
            if ($info) {
                Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
                return $info
            }
        } catch {
            Write-Note "JavaFX extraction failed: $($_.Exception.Message)"
        } finally {
            if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
        }
    }
    return $null
}

# ---------------------------------------------------------------------------
#  IntelliJ JDK table (registers JDK 21 so the project SDK name resolves)
# ---------------------------------------------------------------------------

function Get-JdkTableEntries([string]$ConfigDir) {
    $path = Join-Path $ConfigDir 'options\jdk.table.xml'
    $entries = New-Object System.Collections.ArrayList
    if (-not (Test-Path -LiteralPath $path)) { return $entries }
    try {
        [xml]$doc = Get-Content -LiteralPath $path -Raw -Encoding UTF8
    } catch {
        throw "Could not read IntelliJ's JDK table at ${path}: $($_.Exception.Message)"
    }
    foreach ($jdk in @($doc.SelectNodes('/application/component[@name="ProjectJdkTable"]/jdk'))) {
        $nameNode = $jdk.SelectSingleNode('name')
        $homeNode = $jdk.SelectSingleNode('homePath')
        $verNode = $jdk.SelectSingleNode('version')
        $name = ''
        $homeRaw = ''
        $verTxt = ''
        if ($nameNode) { $name = $nameNode.GetAttribute('value') }
        if ($homeNode) { $homeRaw = $homeNode.GetAttribute('value') }
        if ($verNode) { $verTxt = $verNode.GetAttribute('value') }
        [void]$entries.Add([pscustomobject]@{
            Name    = $name
            Home    = ($homeRaw -replace '/', '\')
            RawHome = $homeRaw
            Version = $verTxt
        })
    }
    return $entries
}

function Add-JdkTableEntry {
    param([string]$ConfigDir, [object]$Jdk, [string]$PreferredName)
    $path = Join-Path $ConfigDir 'options\jdk.table.xml'
    if (Test-Path -LiteralPath $path) {
        [xml]$doc = Get-Content -LiteralPath $path -Raw -Encoding UTF8
    } else {
        [xml]$doc = '<application><component name="ProjectJdkTable"></component></application>'
    }
    $comp = $doc.SelectSingleNode('/application/component[@name="ProjectJdkTable"]')
    if (-not $comp) { throw "Unexpected jdk.table.xml layout in $path" }
    if (Test-Path -LiteralPath $path) { Backup-File $path 'jdk.table.xml' }

    $existing = @($comp.SelectNodes('jdk/name') | ForEach-Object { $_.GetAttribute('value') })
    $name = $PreferredName
    if ($existing -contains $name) {
        $baseName = $PreferredName
        $n = 2
        do { $name = "$baseName ($n)"; $n++ } while ($existing -contains $name)
    }

    $homeFwd = ($Jdk.Home -replace '\\', '/')
    $homeAttr = ConvertTo-XmlAttr $homeFwd
    $nameAttr = ConvertTo-XmlAttr $name
    $label = 'JDK ' + $Jdk.Version
    if ($Jdk.Vendor) { $label = $Jdk.Vendor + ' ' + $Jdk.Version }
    $versionAttr = ConvertTo-XmlAttr $label

    $modules = @()
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $modules = @(& $Jdk.Java --list-modules 2>$null | ForEach-Object {
            $s = [string]$_
            if ($s -match '^([A-Za-z0-9\._]+)@') { $Matches[1] } elseif ($s.Trim()) { $s.Trim() }
        } | Where-Object { $_ })
    } catch { } finally { $ErrorActionPreference = $prevEap }
    $classRoots = (@($modules | ForEach-Object { '<root url="' + (ConvertTo-XmlAttr ("jrt://$homeFwd!/" + $_)) + '" type="simple" />' })) -join "`r`n            "
    $sourceRoots = ''
    if (Test-Path -LiteralPath (Join-Path $Jdk.Home 'lib\src.zip')) {
        $sourceRoots = (@($modules | ForEach-Object { '<root url="' + (ConvertTo-XmlAttr ("jar://$homeFwd/lib/src.zip!/" + $_)) + '" type="simple" />' })) -join "`r`n            "
    }

    $xml = @"
<jdk version="2">
      <name value="$nameAttr" />
      <type value="JavaSDK" />
      <version value="$versionAttr" />
      <homePath value="$homeAttr" />
      <roots>
        <annotationsPath>
          <root type="composite">
            <root url="jar://`$APPLICATION_HOME_DIR`$/plugins/java/lib/resources/jdkAnnotations.jar!/" type="simple" />
          </root>
        </annotationsPath>
        <classPath>
          <root type="composite">
            $classRoots
          </root>
        </classPath>
        <javadocPath>
          <root type="composite" />
        </javadocPath>
        <sourcePath>
          <root type="composite">
            $sourceRoots
          </root>
        </sourcePath>
      </roots>
    </jdk>
"@
    $frag = $doc.CreateDocumentFragment()
    $frag.InnerXml = $xml
    [void]$comp.AppendChild($frag)
    Save-XmlDocument -Document $doc -Path $path
    return $name
}

# ---------------------------------------------------------------------------
#  Project configuration (.idea + faulty.iml)
# ---------------------------------------------------------------------------

function Get-IdeaFileUrl([string]$Path) {
    $p = ((Resolve-Path -LiteralPath $Path).Path) -replace '\\', '/'
    $uh = ($env:USERPROFILE -replace '\\', '/').TrimEnd('/')
    if ($p.StartsWith($uh + '/', [System.StringComparison]::OrdinalIgnoreCase)) {
        return 'file://$USER_HOME$/' + $p.Substring($uh.Length + 1)
    }
    return 'file://' + $p
}

function Write-ProjectConfig {
    param([string]$ProjectDir, [string]$SdkName, [object]$Fx)

    $ideaDir = Join-Path $ProjectDir '.idea'
    if (-not (Test-Path -LiteralPath $ideaDir)) { New-Item -ItemType Directory -Path $ideaDir -Force | Out-Null }

    $ideaBackup = Join-Path $script:BackupDir 'idea'
    if (-not (Test-Path -LiteralPath $ideaBackup)) {
        Copy-Item -LiteralPath $ideaDir -Destination $ideaBackup -Recurse -Force
    }

    $wsPath = Join-Path $ideaDir 'workspace.xml'
    $projectId = $null
    if (Test-Path -LiteralPath $wsPath) {
        try {
            $old = Get-Content -LiteralPath $wsPath -Raw -Encoding UTF8
            if ($old -match 'component name="ProjectId" id="([^"]+)"') { $projectId = $Matches[1] }
        } catch { }
    }
    if (-not $projectId) { $projectId = [guid]::NewGuid().ToString('N') }

    $fxLib = $Fx.Lib
    $libUrl = Get-IdeaFileUrl $fxLib
    $libUrlAttr = ConvertTo-XmlAttr $libUrl
    $libName = 'javafx-sdk-' + ($Fx.Version -replace '[^0-9A-Za-z\.\-]', '_')
    $libNameAttr = ConvertTo-XmlAttr $libName
    $libFileName = ($libName -replace '\.', '_') + '.xml'

    $libDir = Join-Path $ideaDir 'libraries'
    if (-not (Test-Path -LiteralPath $libDir)) { New-Item -ItemType Directory -Path $libDir -Force | Out-Null }
    foreach ($f in @(Get-ChildItem -LiteralPath $libDir -Filter '*.xml' -File -ErrorAction SilentlyContinue)) {
        if ($f.Name -match '(?i)^javafx.?sdk' -and $f.Name -ne $libFileName) {
            Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue
        }
    }

    $libXml = @"
<component name="libraryTable">
  <library name="$libNameAttr">
    <CLASSES>
      <root url="$libUrlAttr" />
    </CLASSES>
    <JAVADOC />
    <SOURCES />
    <jarDirectory url="$libUrlAttr" recursive="false" />
  </library>
</component>
"@
    Write-TextFile (Join-Path $libDir $libFileName) ($libXml + "`n")

    $iml = @"
<?xml version="1.0" encoding="UTF-8"?>
<module type="JAVA_MODULE" version="4">
  <component name="NewModuleRootManager" inherit-compiler-output="true">
    <exclude-output />
    <content url="file://`$MODULE_DIR`$">
      <sourceFolder url="file://`$MODULE_DIR`$/src" isTestSource="false" />
    </content>
    <orderEntry type="inheritedJdk" />
    <orderEntry type="sourceFolder" forTests="false" />
    <orderEntry type="library" name="$libNameAttr" level="project" />
  </component>
</module>
"@
    Write-TextFile (Join-Path $ProjectDir 'faulty.iml') ($iml + "`n")

    $modulesXml = @'
<?xml version="1.0" encoding="UTF-8"?>
<project version="4">
  <component name="ProjectModuleManager">
    <modules>
      <module fileurl="file://$PROJECT_DIR$/faulty.iml" filepath="$PROJECT_DIR$/faulty.iml" />
    </modules>
  </component>
</project>
'@
    Write-TextFile (Join-Path $ideaDir 'modules.xml') ($modulesXml + "`n")

    $sdkAttr = ConvertTo-XmlAttr $SdkName
    $miscXml = @"
<?xml version="1.0" encoding="UTF-8"?>
<project version="4">
  <component name="ProjectRootManager" version="2" languageLevel="JDK_21" default="true" project-jdk-name="$sdkAttr" project-jdk-type="JavaSDK">
    <output url="file://`$PROJECT_DIR`$/out" />
  </component>
</project>
"@
    Write-TextFile (Join-Path $ideaDir 'misc.xml') ($miscXml + "`n")

    $vm = '--module-path "' + ($fxLib -replace '\\', '/') + '" --add-modules javafx.controls,javafx.graphics,javafx.base'
    $vmAttr = ConvertTo-XmlAttr $vm
    $wsXml = @"
<?xml version="1.0" encoding="UTF-8"?>
<project version="4">
  <component name="ProjectId" id="$projectId" />
  <component name="ProjectViewState">
    <option name="hideEmptyMiddlePackages" value="true" />
    <option name="showLibraryContents" value="true" />
  </component>
  <component name="PropertiesComponent"><![CDATA[{}]]></component>
  <component name="RunManager">
    <configuration name="FacilityFaultApp" type="Application" factoryName="Application">
      <option name="ALTERNATIVE_JRE_PATH" value="$sdkAttr" />
      <option name="ALTERNATIVE_JRE_PATH_ENABLED" value="true" />
      <option name="MAIN_CLASS_NAME" value="ui.FacilityFaultApp" />
      <option name="VM_PARAMETERS" value="$vmAttr" />
      <module name="faulty" />
      <method v="2">
        <option name="Make" enabled="true" />
      </method>
    </configuration>
  </component>
</project>
"@
    Write-TextFile $wsPath ($wsXml + "`n")
    Write-TextFile (Join-Path $ideaDir '.gitignore') "/shelf/`n/workspace.xml`n/httpRequests/`n/queries/`n/dataSources/`n/dataSources.local.xml`n"

    return [pscustomobject]@{
        VmOptions = $vm
        Library   = $libName
    }
}

function Test-ProjectBuild([string]$ProjectDir, [object]$Jdk, [object]$Fx) {
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ('faulty-build-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp -Force | Out-Null
    try {
        $sources = @(Get-ChildItem -LiteralPath (Join-Path $ProjectDir 'src') -Recurse -File -Filter '*.java' | ForEach-Object { $_.FullName })
        if ($sources.Count -eq 0) { throw 'No .java files found under src.' }
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $output = & $Jdk.Javac '--module-path' $Fx.Lib '--add-modules' 'javafx.controls,javafx.graphics,javafx.base' '-d' $tmp $sources 2>&1
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        if ($code -ne 0) {
            foreach ($line in @($output)) { Write-Host "      $line" -ForegroundColor DarkGray }
            throw "javac exited with code $code."
        }
        return $true
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# ---------------------------------------------------------------------------
#  Main
# ---------------------------------------------------------------------------

function Close-RunningIdea {
    $procs = @(Get-Process -Name 'idea64' -ErrorAction SilentlyContinue)
    if ($procs.Count -eq 0) { return }
    Write-Note 'IntelliJ IDEA is running. It will be closed briefly so its configuration can be updated.'
    Write-Note 'Save any unsaved work now; continuing in 5 seconds (press Ctrl+C to abort)...'
    Start-Sleep -Seconds 5
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & taskkill.exe /IM idea64.exe *> $null
        for ($i = 0; $i -lt 20; $i++) {
            Start-Sleep -Milliseconds 750
            if (-not (Get-Process -Name 'idea64' -ErrorAction SilentlyContinue)) { break }
        }
        if (Get-Process -Name 'idea64' -ErrorAction SilentlyContinue) {
            & taskkill.exe /F /IM idea64.exe *> $null
            Start-Sleep -Seconds 2
        }
    } catch { } finally { $ErrorActionPreference = $prevEap }
    Write-Ok 'IntelliJ IDEA closed.'
}

function Invoke-Main {
    Write-Host ''
    Write-Host '==============================================================' -ForegroundColor DarkCyan
    Write-Host '  Faulty project - one-shot setup for Windows' -ForegroundColor White
    Write-Host '  Checks / installs JDK 21, JavaFX 21 and IntelliJ IDEA,' -ForegroundColor DarkGray
    Write-Host '  wires the project, verifies the build and opens IntelliJ.' -ForegroundColor DarkGray
    Write-Host '==============================================================' -ForegroundColor DarkCyan

    # 1. Project
    Write-Step '1/6  Locating the faulty project'
    $projectDir = Find-FaultyProject $ProjectPath
    if (-not $projectDir) { throw "Could not find the 'faulty' project. Run: setup-faulty.cmd `"C:\path\to\faulty`"" }
    Write-Ok "Project: $projectDir"

    # 2. JDK 21
    Write-Step '2/6  Checking for JDK 21'
    $jdk = Find-Jdk21
    if ($jdk) {
        Write-Ok "JDK 21 found: $($jdk.Home)  (version $($jdk.Version))"
    } else {
        Write-Note 'JDK 21 was not found. Installing it now...'
        $jdk = Install-Jdk21
        if (-not $jdk) { throw 'Could not install JDK 21 automatically. Install it manually from https://adoptium.net/temurin/releases/?version=21 and run this script again.' }
        Write-Ok "JDK 21 installed: $($jdk.Home)  (version $($jdk.Version))"
    }

    # 3. JavaFX 21
    Write-Step '3/6  Checking for the JavaFX 21 SDK'
    $fx = Find-JavaFx21
    if ($fx) {
        Write-Ok "JavaFX 21 found: $($fx.Home)  (version $($fx.Version))"
    } else {
        Write-Note 'JavaFX 21 was not found. Downloading it from GluonHQ...'
        $fx = Install-JavaFx21
        if (-not $fx) { throw 'Could not download JavaFX 21 automatically. Download the Windows x64 SDK from https://openjfx.io/ and run this script again.' }
        Write-Ok "JavaFX 21 installed: $($fx.Home)  (version $($fx.Version))"
    }

    # 4. IntelliJ IDEA
    Write-Step '4/6  Checking for IntelliJ IDEA'
    $idea = Find-Idea
    if ($idea) {
        Write-Ok "IntelliJ IDEA found: $($idea.Home)  (version $($idea.Version))"
    } else {
        Write-Note 'IntelliJ IDEA was not found. Installing IntelliJ IDEA Community Edition...'
        $idea = Install-Idea
        if (-not $idea) { throw 'Could not install IntelliJ IDEA automatically. Install it from https://www.jetbrains.com/idea/download/ and run this script again.' }
        Write-Ok "IntelliJ IDEA installed: $($idea.Home)  (version $($idea.Version))"
    }

    # Optional Visual C++ runtime (JavaFX native libraries need it)
    $vcOk = (Test-Path -LiteralPath (Join-Path $env:SystemRoot 'System32\vcruntime140.dll')) -and (Test-Path -LiteralPath (Join-Path $env:SystemRoot 'System32\msvcp140.dll'))
    if (-not $vcOk) {
        Write-Note 'Visual C++ runtime not found; installing Microsoft.VCRedist.2015+.x64 (JavaFX needs it).'
        [void](Invoke-WingetInstall 'Microsoft.VCRedist.2015+.x64')
    }

    # 5. Register JDK 21 in IntelliJ + configure the project
    Write-Step '5/6  Connecting JavaFX 21 and JDK 21 to the IntelliJ project'
    $ideaConfigDir = Get-IdeaConfigDir $idea
    $sdkName = $null
    $registered = @(Get-JdkTableEntries $ideaConfigDir)
    foreach ($entry in $registered) {
        if (-not $entry.Home) { continue }
        $entryInfo = Get-JdkInfo $entry.Home
        if ($entryInfo -and $entryInfo.Major -eq '21') {
            $jdk = $entryInfo
            $sdkName = $entry.Name
            Write-Ok "Using IntelliJ's registered JDK 21 '$sdkName' ($($jdk.Home))"
            break
        }
    }
    $needRegister = ($null -eq $sdkName)
    Close-RunningIdea
    if ($needRegister) {
        $sdkName = Add-JdkTableEntry -ConfigDir $ideaConfigDir -Jdk $jdk -PreferredName '21'
        Write-Ok "Registered JDK 21 in IntelliJ IDEA as '$sdkName'"
    }

    $cfg = Write-ProjectConfig -ProjectDir $projectDir -SdkName $sdkName -Fx $fx
    Write-Ok "Module 'faulty' now depends on the project library '$($cfg.Library)'"
    Write-Ok "Run configuration 'FacilityFaultApp' created with the JavaFX VM options"
    if (Test-Path -LiteralPath $script:BackupDir) { Write-Ok "Previous .idea files backed up to $($script:BackupDir)" }

    Write-Info 'Running a build check with JDK 21...'
    [void](Test-ProjectBuild -ProjectDir $projectDir -Jdk $jdk -Fx $fx)
    Write-Ok 'Build check passed.'

    # 6. Open IntelliJ IDEA
    Write-Step '6/6  Opening the project in IntelliJ IDEA'
    Start-Process -FilePath $idea.Exe -ArgumentList (ConvertTo-QuotedArg $projectDir)

    Write-Host ''
    Write-Host '==============================================================' -ForegroundColor Green
    Write-Host '  Done! IntelliJ IDEA is starting with the faulty project.' -ForegroundColor Green
    Write-Host '==============================================================' -ForegroundColor Green
    Write-Host ''
    Write-Host '  What to do next:' -ForegroundColor White
    Write-Host '   1. Wait until IntelliJ finishes indexing (progress bar at the bottom).'
    Write-Host '   2. Make sure the run configuration is "FacilityFaultApp" (top toolbar).'
    Write-Host '   3. Click the green Run button (or press Shift+F10).'
    Write-Host '   4. The window "University Campus Facility Fault Reporting & Maintenance'
    Write-Host '      Tracking System" should open.' -ForegroundColor Gray
    Write-Host '      (If you see "JavaFX runtime components are missing", run again - the'
    Write-Host '      Run button next to FacilityFaultApp already includes the VM options.)'
    Write-Host ''
    Write-Host "  JDK 21:      $($jdk.Home)  ($($jdk.Version))"
    Write-Host "  JavaFX 21:   $($fx.Home)  ($($fx.Version))"
    Write-Host "  IntelliJ:    $($idea.Home)  ($($idea.Version))"
    Write-Host "  Run config:  FacilityFaultApp"
    Write-Host "  VM options:  $($cfg.VmOptions)"
    if (Test-Path -LiteralPath $script:BackupDir) { Write-Host "  Backups:     $($script:BackupDir)" -ForegroundColor DarkGray }
    Write-Host ''
}

try {
    Invoke-Main
    exit 0
} catch {
    Write-Host ''
    Write-Problem ("Setup failed: " + $_.Exception.Message)
    Write-Host '    See SETUP-GUIDE.md (Troubleshooting) for manual steps, then run setup-faulty.cmd again.' -ForegroundColor DarkGray
    exit 1
}
