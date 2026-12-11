#Requires -Version 5.1
<#
Run the authenticated YouTube MCP Streamable HTTP bridge on loopback only.
Open a second terminal for:
  cloudflared tunnel --url http://127.0.0.1:8000
The bridge must not be bound to 0.0.0.0 or exposed without its Bearer token.
#>
$ErrorActionPreference = 'Stop'
$McpHome = Join-Path $env:USERPROFILE '.youtube-mcp'
$RemoteEnvPath = Join-Path $McpHome 'remote.env'
$ClientSecretPath = Join-Path $McpHome 'client_secret.json'

$uv = Get-Command uv -ErrorAction SilentlyContinue | Select-Object -First 1
if ($uv) {
    $uvPath = $uv.Source
}
else {
    $candidates = @(
        (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\uv\uv.exe')
    )
    $uvPath = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $uvPath) {
        throw 'uv was not found. Run scripts/setup-youtube-mcp.ps1 first, then reopen PowerShell.'
    }
}

if (-not (Test-Path -LiteralPath $RemoteEnvPath)) {
    throw "Missing $RemoteEnvPath. Run scripts/setup-youtube-mcp.ps1 first."
}
if (-not (Test-Path -LiteralPath $ClientSecretPath)) {
    throw "Missing $ClientSecretPath. Complete the Google OAuth setup in docs/youtube-studio-mcp.md first."
}

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    Write-Host 'Starting YouTube MCP remote bridge at http://127.0.0.1:8000/mcp' -ForegroundColor Cyan
    Write-Host 'Keep this window open. Start Cloudflare Tunnel in a second window.' -ForegroundColor Yellow
    & $uvPath run --python 3.11 --no-project --with 'youtube-studio-mcp==0.3.1' --with uvicorn --with python-dotenv -- python -m uvicorn youtube_remote_mcp:app --host 127.0.0.1 --port 8000 --no-access-log
    if ($LASTEXITCODE -ne 0) {
        throw "YouTube MCP remote bridge stopped with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
