param(
    [string]$RepoRoot = "",
    [string]$EnvFile = (Join-Path $env:USERPROFILE ".smarthome_server\.env.production")
)

$ErrorActionPreference = "Continue"
if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
}

. (Join-Path $PSScriptRoot "common_headless.ps1")
Initialize-HeadlessEnvironment
Import-EnvProduction -Path $EnvFile

$logDir = Join-Path $env:USERPROFILE ".smarthome_server\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$backupLog = Join-Path $logDir "backup.log"

$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"
$out = & python (Join-Path $RepoRoot "scripts\backup_sqlite.py") 2>&1 | Out-String
Add-Content -Path $backupLog -Value "[$ts] $out" -Encoding UTF8
