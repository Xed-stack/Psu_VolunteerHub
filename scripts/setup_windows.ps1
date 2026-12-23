<#
.SYNOPSIS
    One-command Windows setup for PSU Volunteer Hub.

.DESCRIPTION
    Creates .venv, installs requirements.txt, builds the React assets,
    seeds the 2026 SQLite database on first use and starts the
    development server on http://127.0.0.1:5000.

.PARAMETER Port
    Port for the development server. Default: 5000.

.PARAMETER Database
    SQLite file to create. Relative paths resolve against the project root.
    Default: instance\seed-2026.db.

.PARAMETER Reset
    Move an existing database file aside before seeding a fresh one.

.PARAMETER SkipFrontend
    Skip npm install and the Vite build.

.PARAMETER SkipServer
    Prepare the database and dependencies without starting the server.
#>
[CmdletBinding()]
param(
    [int]$Port = 5000,
    [string]$Database = "",
    [switch]$Reset,
    [switch]$SkipFrontend,
    [switch]$SkipServer
)

$resetWasRequested = $Reset
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Stop-Setup([string]$Message) {
    Write-Host ""
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

Write-Host "PSU Volunteer Hub - Windows setup" -ForegroundColor Cyan
Write-Host "Project: $root"
Write-Host ""

# --- Python ---------------------------------------------------------------
$launcher = Get-Command py -ErrorAction SilentlyContinue
if ($launcher) {
    $pythonExe = "py"
    $pythonArgs = @("-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonExe = "python"
    $pythonArgs = @()
} else {
    Stop-Setup "Python 3.10+ was not found. Install it from https://www.python.org/downloads/ and tick 'Add python.exe to PATH'."
}

$versionText = ""
try {
    $versionText = (& $pythonExe @pythonArgs -c "import sys; print(str(sys.version_info[0]) + '.' + str(sys.version_info[1]))" 2>$null).Trim()
} catch {
    $versionText = ""
}
if (-not $versionText) {
    Stop-Setup "Python could not be started. If 'python' opens the Microsoft Store, install Python from python.org or use the 'py' launcher."
}
$versionParts = $versionText.Split(".")
$pyMajor = [int]$versionParts[0]
$pyMinor = [int]$versionParts[1]
if ($pyMajor -lt 3 -or ($pyMajor -eq 3 -and $pyMinor -lt 10)) {
    Stop-Setup "Python 3.10+ is required; found $versionText."
}
Write-Host "Python $versionText found."

# --- Port availability ----------------------------------------------------
if (-not $SkipServer) {
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        Stop-Setup "Port $Port is already in use. Stop that server or pass -Port <port>."
    }
}

# --- Virtual environment --------------------------------------------------
$venv = Join-Path $root ".venv"
$venvPython = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating .venv ..."
    & $pythonExe @pythonArgs -m venv $venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) {
        Stop-Setup "The virtual environment could not be created."
    }
} else {
    Write-Host "Reusing existing .venv."
}

$pipAvailable = $false
try {
    $pipAvailable = (& $venvPython -c "import importlib.util; print(importlib.util.find_spec('pip') is not None)").Trim() -eq "True"
} catch {
    $pipAvailable = $false
}
if (-not $pipAvailable) {
    Write-Host "Bootstrapping pip ..."
    & $venvPython -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) {
        Stop-Setup "pip could not be installed in .venv. Recreate the environment with 'py -3 -m venv .venv' and retry."
    }
}

# --- Python dependencies --------------------------------------------------
$requirements = Join-Path $root "requirements.txt"
try {
    & $venvPython -c "import flask, flask_sqlalchemy, flask_wtf, pymysql, dotenv" *> $null
    $pythonDependenciesReady = $LASTEXITCODE -eq 0
} catch {
    $pythonDependenciesReady = $false
}
if (-not $pythonDependenciesReady) {
    Write-Host "Installing Python dependencies (internet access is needed on first setup) ..."
    & $venvPython -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) {
        Stop-Setup "Python dependencies are missing and could not be downloaded. Connect to the internet and retry, or install requirements.txt into .venv first. The app does not need the hosted service."
    }
} else {
    Write-Host "Python dependencies are already available."
}

# --- Front-end assets -----------------------------------------------------
if (-not $SkipFrontend) {
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) {
        Stop-Setup "Node.js/npm was not found. The staff React workspaces require Node.js 20.19+ (or 22.12+). Install Node.js, reopen this window, and run setup-windows.cmd again."
    } else {
        $nodeVersion = ""
        try { $nodeVersion = (& node --version).Trim() } catch { $nodeVersion = "unknown" }
        if ($nodeVersion -notmatch '^v(\d+)\.(\d+)\.\d+$' -or
            -not (([int]$Matches[1] -eq 20 -and [int]$Matches[2] -ge 19) -or
                  ([int]$Matches[1] -eq 22 -and [int]$Matches[2] -ge 12) -or
                  [int]$Matches[1] -gt 22)) {
            Stop-Setup "Node.js $nodeVersion found. The staff React workspaces require Node.js 20.19+ or 22.12+. Install a supported version and run setup-windows.cmd again."
        }
        $vite = Join-Path $root "node_modules\.bin\vite.cmd"
        $nodeDependenciesReady = $false
        if (Test-Path $vite) {
            & node -e "require('vite'); require('react'); require('react-dom')" *> $null
            $nodeDependenciesReady = $LASTEXITCODE -eq 0
        }
        if (-not $nodeDependenciesReady) {
            Write-Host "Installing front-end dependencies (internet access is needed on first setup) ..."
            if (Test-Path (Join-Path $root "package-lock.json")) {
                & $npm.Source ci --prefer-offline
            } else {
                & $npm.Source install --prefer-offline
            }
            if ($LASTEXITCODE -ne 0) {
                Stop-Setup "Front-end dependencies are missing and could not be downloaded. Connect to the internet and retry, or install package-lock.json dependencies first. The app does not need the hosted service."
            }
        } else {
            Write-Host "Reusing installed front-end dependencies."
        }
        & $npm.Source run build:react
        if ($LASTEXITCODE -ne 0) {
            Stop-Setup "The Vite build failed; the React workspaces would return 503."
        }

        $manifestPath = Join-Path $root "static\build\.vite\manifest.json"
        if (-not (Test-Path $manifestPath)) {
            Stop-Setup "The React build completed without creating its Vite manifest. Check the build output and run setup again."
        }
        $manifest = Get-Content -Raw $manifestPath | ConvertFrom-Json
        foreach ($entry in @("ui/overview/main.tsx", "ui/proposals/main.tsx", "ui/activities/main.tsx", "ui/reports/main.tsx", "ui/analytics/main.tsx", "ui/calendar/main.tsx", "ui/staff/main.tsx")) {
            if (-not $manifest.PSObject.Properties[$entry]) {
                Stop-Setup "The React build is missing workspace entry '$entry'. Run npm run build:react and check for build errors."
            }
        }
    }
}

# --- Database -------------------------------------------------------------
if ($Database) {
    if ([IO.Path]::IsPathRooted($Database)) {
        $dbPath = $Database
    } else {
        $dbPath = Join-Path $root $Database
    }
} else {
    $dbPath = Join-Path $root "instance\seed-2026.db"
}
$dbPath = [IO.Path]::GetFullPath($dbPath)
$dbDirectory = Split-Path -Parent $dbPath
if (-not (Test-Path $dbDirectory)) {
    New-Item -ItemType Directory -Force -Path $dbDirectory | Out-Null
}

if (Test-Path $dbPath) {
    if ($Reset) {
        $backupPath = "$dbPath.backup-" + (Get-Date -Format "yyyyMMdd-HHmmss")
        try {
            Move-Item -LiteralPath $dbPath -Destination $backupPath
        } catch {
            Stop-Setup "The existing database could not be moved aside. Stop any server using it and retry."
        }
        Write-Host "Existing database moved to $backupPath"
    } else {
        $existingHas2026Data = $false
        try {
            $checkDatabase = @'
import sqlite3, sys
try:
    connection = sqlite3.connect('file:' + sys.argv[1].replace('\\', '/') + '?mode=ro', uri=True)
    tables = {row[0] for row in connection.execute('SELECT name FROM sqlite_master WHERE type=?', ('table',))}
    if {'hub_call_memoranda', 'hub_reports'} & tables:
        existingHas2026Data = any(
            connection.execute('SELECT 1 FROM [' + table + '] LIMIT 1').fetchone()
            for table in ('hub_call_memoranda', 'hub_reports') if table in tables)
        print('seeded' if existingHas2026Data else 'empty')
    else:
        print('other')
    connection.close()
except sqlite3.Error:
    print('other')
'@
            $databaseState = & $venvPython -c $checkDatabase $dbPath
            $existingHas2026Data = $LASTEXITCODE -eq 0 -and $databaseState -contains 'seeded'
        } catch {
            $existingHas2026Data = $false
        }
        if ($existingHas2026Data) {
            Write-Host "Using the existing 2026 local database; no data was reseeded."
        } else {
            Stop-Setup "Database already exists but does not contain the 2026 laptop dataset: $dbPath`nUse -Reset to move it aside and create a fresh laptop database, or pass -Database <new path>."
        }
    }
}

$env:DATABASE_URL = "sqlite:///" + ($dbPath -replace "\\", "/")
$env:APP_ENV = "development"
if (-not (Test-Path $dbPath) -or $resetWasRequested) {
    Write-Host "Seeding 2026 data into $dbPath ..."
    & $venvPython -m flask --app app:create_app seed-2026 --database $dbPath --yes
    if ($LASTEXITCODE -ne 0) {
        Stop-Setup "Seeding failed. The database file was preserved; use -Reset to move it aside before trying a fresh seed."
    }
}

# --- Server ---------------------------------------------------------------
Write-Host ""
Write-Host "Ready." -ForegroundColor Green
Write-Host "  Database: $dbPath"
Write-Host "  Sign in:  director@psu.edu / password"
Write-Host "  URL:      http://127.0.0.1:$Port"
Write-Host ""

if ($SkipServer) {
    Write-Host "Server start skipped (-SkipServer)."
    exit 0
}

& $venvPython -m flask --app app:create_app run --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
