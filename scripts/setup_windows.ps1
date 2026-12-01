<#
.SYNOPSIS
    One-command Windows setup for PSU Volunteer Hub.

.DESCRIPTION
    Creates .venv, installs requirements.txt, builds the React assets when
    Node.js is available, seeds a fresh 2026 SQLite database and starts the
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

& $venvPython -m pip --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Bootstrapping pip ..."
    & $venvPython -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) {
        Stop-Setup "pip could not be installed in .venv."
    }
}

# --- Python dependencies --------------------------------------------------
Write-Host "Installing Python dependencies ..."
& $venvPython -m pip install --disable-pip-version-check -r (Join-Path $root "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    Stop-Setup "Python dependencies failed to install. Check the network connection and retry."
}

# --- Front-end assets -----------------------------------------------------
if (-not $SkipFrontend) {
    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $npm) {
        Write-Host ""
        Write-Host "WARNING: Node.js/npm was not found." -ForegroundColor Yellow
        Write-Host "The server will start, but staff React pages need the built assets."
        Write-Host "Install Node.js 20.19+ (or 22.12+) and run this script again."
        Write-Host ""
    } else {
        $nodeVersion = ""
        try { $nodeVersion = (& node --version).Trim() } catch { $nodeVersion = "unknown" }
        Write-Host "Installing and building front-end assets (Node $nodeVersion) ..."
        if (Test-Path (Join-Path $root "package-lock.json")) {
            & $npm.Source ci
        } else {
            & $npm.Source install
        }
        if ($LASTEXITCODE -ne 0) {
            Stop-Setup "npm could not install the front-end dependencies."
        }
        & $npm.Source run build:react
        if ($LASTEXITCODE -ne 0) {
            Stop-Setup "The Vite build failed; the React workspaces would return 503."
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
        Stop-Setup "Database already exists: $dbPath`nRe-run with -Reset to move it aside and seed a fresh one, or pass -Database <path>."
    }
}

$env:DATABASE_URL = "sqlite:///" + ($dbPath -replace "\\", "/")
Write-Host "Seeding 2026 data into $dbPath ..."
& $venvPython -m flask --app app.py seed-2026 --database $dbPath --yes
if ($LASTEXITCODE -ne 0) {
    Stop-Setup "Seeding failed. Delete the new database file and retry."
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

& $venvPython -m flask --app app.py run --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
