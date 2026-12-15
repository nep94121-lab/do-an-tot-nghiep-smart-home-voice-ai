function Initialize-HeadlessEnvironment {
    <#
    .SYNOPSIS
        Initializes PATH (and optionally refreshes Machine/User env vars) for headless service scripts.
    #>
    param(
        [switch]$IncludeRegistryEnv
    )

    if ($IncludeRegistryEnv) {
        foreach ($scope in @("Machine", "User")) {
            $scopeVars = [Environment]::GetEnvironmentVariables($scope)
            if ($null -eq $scopeVars) { continue }
            foreach ($entry in $scopeVars.GetEnumerator()) {
                $k = if ($null -eq $entry.Key) { "" } else { [string]$entry.Key }
                if ([string]::IsNullOrWhiteSpace($k) -or ($k -ieq "PATH") -or ($null -eq $entry.Value)) { continue }
                [Environment]::SetEnvironmentVariable($k, [string]$entry.Value, "Process")
            }
        }
    }

    $pf = if ($env:ProgramFiles) { $env:ProgramFiles } else { "C:\Program Files" }
    $extraPaths = @(
        $(if ($env:USERPROFILE) { Join-Path $env:USERPROFILE ".local\bin" }),
        (Join-Path $pf "GitHub CLI"),
        (Join-Path $pf "Tailscale"),
        (Join-Path $pf "WinGet\Links"),
        $(if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links" }),
        $(if ($env:APPDATA) { Join-Path $env:APPDATA "npm" })
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

    $rawPathItems = New-Object "System.Collections.Generic.List[string]"
    foreach ($p in $extraPaths) { $rawPathItems.Add([string]$p) }
    if ($IncludeRegistryEnv) {
        foreach ($scope in @("Machine", "User")) {
            $scopePath = [Environment]::GetEnvironmentVariable("PATH", $scope)
            if ($scopePath) {
                foreach ($p in ($scopePath -split ";")) { $rawPathItems.Add($p) }
            }
        }
    }
    if ($env:PATH) {
        foreach ($p in ($env:PATH -split ";")) { $rawPathItems.Add($p) }
    }

    $pathEntries = New-Object "System.Collections.Generic.List[string]"
    $seenPath = New-Object "System.Collections.Generic.HashSet[string]" ([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($p in $rawPathItems) {
        if ([string]::IsNullOrWhiteSpace($p)) { continue }
        $clean = $p.Trim()
        $norm = if ($clean -match "^[A-Za-z]:\\$") { $clean } else { $clean.TrimEnd("\") }
        if (-not [string]::IsNullOrWhiteSpace($norm) -and $seenPath.Add($norm)) {
            $pathEntries.Add($clean)
        }
    }
    $env:PATH = $pathEntries -join ";"
}

function Import-EnvProduction {
    <#
    .SYNOPSIS
        Loads key=value pairs from an env file into Process scope, skipping [SENSITIVE] placeholders.
    #>
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path) -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    foreach ($raw in Get-Content -Path $Path -Encoding UTF8) {
        $line = $raw.Trim()
        if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) { continue }
        $idx = $line.IndexOf("=")
        if ($idx -lt 1) { continue }
        $k = $line.Substring(0, $idx).Trim()
        $v = $line.Substring($idx + 1).Trim().Trim('"').Trim("'")
        if ($v -eq "[SENSITIVE]") { continue }
        if (-not [string]::IsNullOrWhiteSpace($k)) {
            [Environment]::SetEnvironmentVariable($k, $v, "Process")
        }
    }
}
