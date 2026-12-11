#Requires -Version 5.1
<#
Install the optional YouTube Studio MCP and prepare its private Claude Web bridge.
- Installs uv and a managed Python runtime.
- Installs youtube-studio-mcp for local OpenCode STDIO use.
- Registers a global OpenCode MCP entry when OpenCode is installed.
- Creates a random remote Bearer secret outside the repository.
No Google credentials, OAuth tokens, or API keys are downloaded or committed.
#>
[CmdletBinding()]
param(
    [switch]$SkipOpenCode
)

$ErrorActionPreference = 'Stop'
$PackageVersion = '0.3.1'
$McpHome = Join-Path $env:USERPROFILE '.youtube-mcp'
$RemoteEnvPath = Join-Path $McpHome 'remote.env'
$ClientSecretPath = Join-Path $McpHome 'client_secret.json'

function Say([string]$Message, [string]$Color = 'Gray') {
    Write-Host $Message -ForegroundColor $Color
}

function Get-CommandPath([string]$Name) {
    $command = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    return $null
}

if ($env:OS -ne 'Windows_NT') {
    throw 'This installer targets Windows 10/11 and PowerShell 5.1.'
}

Say 'YouTube Studio MCP setup' Cyan

# uv is the Python tool manager used to install and run the upstream package.
$uvPath = Get-CommandPath 'uv'
if (-not $uvPath) {
    $wingetPath = Get-CommandPath 'winget'
    if (-not $wingetPath) {
        throw 'uv is not installed and winget is unavailable. Install uv from https://docs.astral.sh/uv/getting-started/installation/ then rerun this script.'
    }

    Say 'Installing uv with Windows Package Manager...' Cyan
    & $wingetPath install --exact --id astral-sh.uv --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
        throw "uv installation failed (exit $LASTEXITCODE). Install it manually and rerun this script."
    }
    $uvPath = Get-CommandPath 'uv'
}

if (-not $uvPath) {
    $candidates = @(
        (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\uv\uv.exe')
    )
    $uvPath = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $uvPath) {
    throw 'uv was installed but is not on PATH. Open a new PowerShell window and rerun this script.'
}

Say "Using $uvPath" DarkGray
& $uvPath python install 3.11
if ($LASTEXITCODE -ne 0) { throw "Could not install/find Python 3.11 (exit $LASTEXITCODE)." }

Say "Installing youtube-studio-mcp==$PackageVersion..." Cyan
& $uvPath tool install --python 3.11 --upgrade "youtube-studio-mcp==$PackageVersion"
if ($LASTEXITCODE -ne 0) { throw "YouTube MCP package installation failed (exit $LASTEXITCODE)." }

# Add uv's tool executable directory to this process and the user's PATH.
$toolBinOutput = & $uvPath tool dir --bin
if ($LASTEXITCODE -ne 0) { throw 'Could not locate uv tool executable directory.' }
$toolBin = ([string]($toolBinOutput | Select-Object -Last 1)).Trim()
if (-not $toolBin) { throw 'uv returned an empty tool executable directory.' }

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$pathParts = @($userPath -split ';' | Where-Object { $_ })
if ($toolBin -notin $pathParts) {
    $newUserPath = if ($userPath) { "$toolBin;$userPath" } else { $toolBin }
    [Environment]::SetEnvironmentVariable('Path', $newUserPath, 'User')
}
$env:Path = "$toolBin;$env:Path"

$executable = Join-Path $toolBin 'youtube-studio-mcp.exe'
if (-not (Test-Path -LiteralPath $executable)) {
    $executable = Join-Path $toolBin 'youtube-studio-mcp'
}
if (-not (Test-Path -LiteralPath $executable)) {
    throw "The package installed, but youtube-studio-mcp was not found in $toolBin."
}

# Register the local STDIO server in OpenCode's user/global configuration.
if (-not $SkipOpenCode) {
    $opencodePath = Get-CommandPath 'opencode'
    if ($opencodePath) {
        $mcpList = (& $opencodePath mcp list 2>&1 | Out-String)
        if ($mcpList -match '(?im)youtube-studio') {
            Say 'OpenCode already has a youtube-studio MCP entry; leaving it unchanged.' Yellow
        }
        else {
            Say 'Registering youtube-studio in OpenCode global MCP configuration...' Cyan
            & $opencodePath mcp add youtube-studio --global -- youtube-studio-mcp
            if ($LASTEXITCODE -ne 0) {
                Say 'Automatic OpenCode registration failed. Add it manually using the command in docs/youtube-studio-mcp.md.' Yellow
            }
        }
    }
    else {
        Say 'OpenCode CLI was not found; skipping its optional local MCP registration.' Yellow
    }
}

# Create the remote connector secret once. Re-running setup preserves the key
# so an existing Claude connector does not silently stop working.
New-Item -ItemType Directory -Path $McpHome -Force | Out-Null
if (-not (Test-Path -LiteralPath $RemoteEnvPath)) {
    $random = New-Object byte[] 48
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($random)
    }
    finally {
        $generator.Dispose()
    }
    $token = [Convert]::ToBase64String($random).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    $envContent = "YOUTUBE_MCP_ACCESS_TOKEN=$token" + [Environment]::NewLine
    [IO.File]::WriteAllText($RemoteEnvPath, $envContent, [Text.UTF8Encoding]::new($false))
    Say 'Created a private remote Bearer token.' Green
}
else {
    $existing = Get-Content -LiteralPath $RemoteEnvPath -Raw
    if ($existing -notmatch '(?m)^YOUTUBE_MCP_ACCESS_TOKEN=([A-Za-z0-9_-]{40,})\s*$') {
        throw "Existing $RemoteEnvPath does not contain a valid YOUTUBE_MCP_ACCESS_TOKEN. Fix it manually; this script will not overwrite it."
    }
    Say 'Existing remote Bearer token preserved.' DarkGray
}

Say ''
if (-not (Test-Path -LiteralPath $ClientSecretPath)) {
    Say 'NEXT: create a Google OAuth Desktop App client and save it here:' Yellow
    Say "  $ClientSecretPath" Yellow
}
else {
    Say 'Google OAuth client_secret.json is present.' Green
}

Say ''
Say 'Setup complete.' Green
Say 'Next steps:' Cyan
Say '  1. Follow docs/youtube-studio-mcp.md to enable the YouTube APIs and add the OAuth client.'
Say '  2. Restart OpenCode and call youtube_auth once to authorize the channel owner account.'
Say '  3. For Claude Web, run scripts/start-youtube-remote.ps1 and expose localhost:8000 with Cloudflare Tunnel.'
Say ('  4. Read the Claude connector secret locally with: Get-Content "' + $RemoteEnvPath + '"')
Say 'Never paste client_secret.json or token.json into chat or commit them to Git.'
