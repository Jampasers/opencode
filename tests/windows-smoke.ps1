#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$repo = Join-Path $env:TEMP ([guid]::NewGuid().ToString('N'))
$live = Join-Path $env:TEMP ([guid]::NewGuid().ToString('N'))
$outside = Join-Path $env:TEMP ([guid]::NewGuid().ToString('N'))
$config = Join-Path $live 'config'
$skills = Join-Path $live 'skills'
try {
    foreach ($path in @((Join-Path $repo 'skills'), (Join-Path $repo 'agents'), (Join-Path $repo 'plugins'), (Join-Path $config 'agents'), (Join-Path $config 'plugins'), $skills)) {
        New-Item -ItemType Directory -Path $path -Force | Out-Null
    }
    New-Item -ItemType Directory -Path (Join-Path $repo 'skills\nested'), (Join-Path $repo 'skills\one'), (Join-Path $repo 'skills\two'), $outside -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $repo 'skills\nested\SKILL.md') -Value 'repo version'
    New-Item -ItemType Directory -Path (Join-Path $skills 'nested'), (Join-Path $skills 'one'), (Join-Path $skills 'two') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $skills 'one\same.txt') -Value 'one'
    Set-Content -LiteralPath (Join-Path $skills 'two\same.txt') -Value 'two'
    Set-Content -LiteralPath (Join-Path $outside 'outside.txt') -Value 'outside'
    try { New-Item -ItemType SymbolicLink -Path (Join-Path $skills 'escape') -Target $outside -ErrorAction Stop | Out-Null } catch { }
    Set-Content -LiteralPath (Join-Path $skills 'nested\SKILL.md') -Value 'live version'
    Set-Content -LiteralPath (Join-Path $skills 'nested\user-only.txt') -Value 'live addition'
    New-Item -ItemType Directory -Path (Join-Path $skills 'nested\__pycache__') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $skills 'nested\__pycache__\x.pyc') -Value 'cache'
    Set-Content -LiteralPath (Join-Path $repo 'skills\repo-only.txt') -Value 'keep'
    foreach ($name in @('opencode.jsonc', 'AGENTS.md', 'tui.json')) {
        Set-Content -LiteralPath (Join-Path $config $name) -Value 'live'
        Set-Content -LiteralPath (Join-Path $repo $name) -Value 'repo'
    }
    Set-Content -LiteralPath (Join-Path $skills 'nested\.env.local') -Value 'secret'
    Set-Content -LiteralPath (Join-Path $skills 'nested\private.pem') -Value 'secret'
    foreach ($name in @('.npmrc', '.netrc', '.pypirc', 'private.p12', 'private.pfx')) {
        Set-Content -LiteralPath (Join-Path $skills "nested\$name") -Value 'credential'
    }
    $script = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts\sync.ps1'
    & $script -DryRun -RepoRootPath $repo -ConfigDirPath $config -SkillsDirPath $skills | Out-Null
    if ((Get-Content -LiteralPath (Join-Path $repo 'skills\nested\SKILL.md') -Raw) -ne "repo version`r`n") { throw 'dry run modified conflict' }
    & $script -RepoRootPath $repo -ConfigDirPath $config -SkillsDirPath $skills | Out-Null
    if ((Get-Content -LiteralPath (Join-Path $repo 'skills\nested\SKILL.md') -Raw) -ne "repo version`r`n") { throw 'default sync overwrote conflict' }
    if (-not (Test-Path -LiteralPath (Join-Path $repo 'skills\nested\user-only.txt'))) { throw 'new nested file was not copied' }
    if ((Get-Content -LiteralPath (Join-Path $repo 'skills\one\same.txt') -Raw).Trim() -ne 'one' -or
        (Get-Content -LiteralPath (Join-Path $repo 'skills\two\same.txt') -Raw).Trim() -ne 'two') { throw 'duplicate basenames were flattened' }
    if (Test-Path -LiteralPath (Join-Path $repo 'skills\escape\outside.txt')) { throw 'symlink target was copied' }
    if (Test-Path -LiteralPath (Join-Path $repo 'skills\nested\.env.local')) { throw 'environment secret was copied' }
    if (Test-Path -LiteralPath (Join-Path $repo 'skills\nested\private.pem')) { throw 'key file was copied' }
    foreach ($name in @('.npmrc', '.netrc', '.pypirc', 'private.p12', 'private.pfx')) {
        if (Test-Path -LiteralPath (Join-Path $repo "skills\nested\$name")) { throw "credential file was copied: $name" }
    }
    if (Test-Path -LiteralPath (Join-Path $repo 'skills\nested\__pycache__')) { throw 'cache file was copied' }
    if (-not (Test-Path -LiteralPath (Join-Path $repo 'skills\repo-only.txt'))) { throw 'repo-only file was deleted' }
    & $script -ResolveConflicts -RepoRootPath $repo -ConfigDirPath $config -SkillsDirPath $skills | Out-Null
    if ((Get-Content -LiteralPath (Join-Path $repo 'skills\nested\SKILL.md') -Raw) -ne "live version`r`n") { throw 'explicit conflict resolution failed' }

    $setupRoot = Join-Path $env:TEMP ([guid]::NewGuid().ToString('N'))
    $fakeBin = Join-Path $setupRoot 'bin'
    New-Item -ItemType Directory -Path $fakeBin -Force | Out-Null
    [IO.File]::WriteAllLines((Join-Path $fakeBin 'npm.cmd'), @('@echo off', 'echo 12.18.0'))
    $oldEnvironment = @{};
    foreach ($name in @('USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TEMP', 'PATH', 'OPENCODE_SETUP_FROM_CMD')) { $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
    try {
        $env:OPENCODE_SETUP_FROM_CMD = '1'
        $env:USERPROFILE = Join-Path $setupRoot 'user'
        $env:APPDATA = Join-Path $setupRoot 'appdata'
        $env:LOCALAPPDATA = Join-Path $setupRoot 'localappdata'
        $env:TEMP = Join-Path $setupRoot 'temp'
        $env:PATH = $fakeBin + ';' + (Join-Path $env:SystemRoot 'System32')
        New-Item -ItemType Directory -Path $env:USERPROFILE, $env:APPDATA, $env:LOCALAPPDATA, $env:TEMP -Force | Out-Null
        $setup = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts\setup.ps1'
        & $setup -DryRun -SkillProfile core | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'setup dry-run failed' }
        if (Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.config\opencode')) { throw 'setup dry-run wrote config' }
        if (Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.agents\skills')) { throw 'setup dry-run wrote skills' }
    }
    finally {
        foreach ($name in $oldEnvironment.Keys) { [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], 'Process') }
        Remove-Item -LiteralPath $setupRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    'Windows setup/sync smoke: PASS'
}
finally {
    Remove-Item -LiteralPath $repo, $live, $outside -Recurse -Force -ErrorAction SilentlyContinue
}
