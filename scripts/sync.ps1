#Requires -Version 5.1
# Pull live configuration edits back into this repository.
#
# Direction: live -> repo (setup.ps1 goes the other way). Edits made directly
# in %USERPROFILE%\.config\opencode and %USERPROFILE%\.agents\skills are copied
# into the repo, so `git status` shows exactly what needs committing.
#
#   .\scripts\sync.ps1           copy new/changed live files into the repo
#   .\scripts\sync.ps1 -DryRun   report differences only, change nothing
#
# New and modified files are copied. Files that exist only in the repo are
# never deleted - remove those manually if they were intentionally dropped.
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$ResolveConflicts,
    [string]$RepoRootPath,
    [string]$ConfigDirPath,
    [string]$SkillsDirPath
)

$ErrorActionPreference = 'Stop'

$RepoRoot = if ($RepoRootPath) { [IO.Path]::GetFullPath($RepoRootPath) } else { Split-Path -Parent $PSScriptRoot }
$ConfigDir = if ($ConfigDirPath) { [IO.Path]::GetFullPath($ConfigDirPath) } else { Join-Path $env:USERPROFILE '.config\opencode' }
$SkillsDir = if ($SkillsDirPath) { [IO.Path]::GetFullPath($SkillsDirPath) } else { Join-Path $env:USERPROFILE '.agents\skills' }
$repoPrefix = $RepoRoot.TrimEnd([char[]]"\/") + [IO.Path]::DirectorySeparatorChar

function Test-UnderRepo([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    return $full.StartsWith($repoPrefix, [StringComparison]::OrdinalIgnoreCase)
}

function Test-ReparsePath([string]$Path, [string]$Root) {
    $full = [IO.Path]::GetFullPath($Path)
    $relative = $full.Substring($Root.TrimEnd([char[]]"\/").Length).TrimStart([char[]]"\/")
    $current = $Root.TrimEnd([char[]]"\/")
    foreach ($part in ($relative -split '[\\/]')) {
        if (-not $part) { continue }
        $current = Join-Path $current $part
        if (Test-Path -LiteralPath $current) {
            if ((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { return $true }
        }
    }
    return $false
}

function Say([string]$Msg, [string]$Color = 'Gray') { Write-Host $Msg -ForegroundColor $Color }

function Get-SafeFiles([string]$Root) {
    $pending = New-Object System.Collections.Stack
    $pending.Push($Root)
    while ($pending.Count) {
        $directory = [string]$pending.Pop()
        foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ($item.PSIsContainer) { $pending.Push($item.FullName) }
            else { $item }
        }
    }
}

function Get-CompareHash([string]$Path) {
    # Text files compare line-ending-insensitively: with git's core.autocrlf=true
    # the checked-out repo copy is CRLF while tools write LF into the live dirs,
    # which would otherwise report every file as changed forever. Binary files
    # (any NUL byte) compare byte-exact.
    $bytes = [IO.File]::ReadAllBytes($Path)
    if (-not ($bytes -contains 0)) {
        $text = [Text.Encoding]::UTF8.GetString($bytes)
        $text = $text.Replace("`r`n", "`n").Replace("`r", "`n")
        $bytes = [Text.Encoding]::UTF8.GetBytes($text)
    }
    $md5 = [System.Security.Cryptography.MD5]::Create()
    try { return ([BitConverter]::ToString($md5.ComputeHash($bytes)) -replace '-', '') }
    finally { $md5.Dispose() }
}

$pairs = @(
    @{ From = $SkillsDir; To = (Join-Path $RepoRoot 'skills') },
    @{ From = (Join-Path $ConfigDir 'agents'); To = (Join-Path $RepoRoot 'agents') },
    @{ From = (Join-Path $ConfigDir 'plugins'); To = (Join-Path $RepoRoot 'plugins') }
)
$singleFiles = @('opencode.jsonc', 'AGENTS.md', 'tui.json')

if (-not (Test-Path -LiteralPath $RepoRoot) -or (Get-Item -LiteralPath $RepoRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "repository root is missing or a reparse point: $RepoRoot" }
foreach ($pair in $pairs) {
    if (-not (Test-UnderRepo $pair.To)) { throw "sync destination is outside repository: $($pair.To)" }
    if ((Test-Path -LiteralPath $pair.From) -and ((Get-Item -LiteralPath $pair.From -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "live source is a reparse point: $($pair.From)" }
}
if (-not (Test-Path -LiteralPath $SkillsDir)) { throw "live skills dir not found: $SkillsDir (run setup first)" }
if (-not (Test-Path -LiteralPath $ConfigDir)) { throw "live config dir not found: $ConfigDir (run setup first)" }

Say "Sync live -> repo" Cyan
Say "  live : $ConfigDir"
Say "  live : $SkillsDir"
Say "  repo : $RepoRoot"
if ($DryRun) { Say "  (dry run: differences only, nothing is copied)" Magenta }
Say ""

$added   = New-Object System.Collections.ArrayList
$updated = New-Object System.Collections.ArrayList
$skipped = New-Object System.Collections.ArrayList
$conflicts = New-Object System.Collections.ArrayList
$seenSkillPaths = @{}

foreach ($pair in $pairs) {
    if (-not (Test-Path -LiteralPath $pair.From)) { continue }
    $files = Get-SafeFiles $pair.From | Where-Object {
        $_.FullName -notmatch '[\\/](node_modules|\.playwright-mcp|\.git|__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache)[\\/]' -and
        $_.Extension -notin @('.pyc', '.pyo') -and $_.Name -notin @('.DS_Store', '.opencode-skill-profile.json', '.npmrc', '.netrc', '.pypirc') -and
        $_.Name -notmatch '^\.env($|\.)' -and $_.Extension -notin @('.pem', '.key', '.p12', '.pfx')
    }
    foreach ($file in $files) {
        if ((Get-Item -LiteralPath $file.FullName -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { [void]$skipped.Add($file.FullName); continue }
        $rel = $file.FullName.Substring($pair.From.TrimEnd([char[]]"\/").Length + 1)
        if ($pair.From -eq $SkillsDir) {
            $relativeSkill = $rel -replace '\\', '/'
            if ($seenSkillPaths.ContainsKey($relativeSkill)) { [void]$conflicts.Add($rel); continue }
            $seenSkillPaths[$relativeSkill] = $true
        }
        $target = Join-Path $pair.To $rel
        if (-not (Test-UnderRepo $target) -or (Test-ReparsePath $target $RepoRoot)) { [void]$skipped.Add($target); continue }
        if (-not (Test-Path -LiteralPath $target)) {
            [void]$added.Add($rel)
            if (-not $DryRun) {
                New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
                Copy-Item -LiteralPath $file.FullName -Destination $target
            }
        }
        elseif ((Get-CompareHash $file.FullName) -ne (Get-CompareHash $target)) {
            if ($ResolveConflicts) {
                [void]$updated.Add($rel)
                if (-not $DryRun) { Copy-Item -LiteralPath $file.FullName -Destination $target -Force }
            }
            else { [void]$conflicts.Add($rel) }
        }
    }
}

foreach ($f in $singleFiles) {
    $src = Join-Path $ConfigDir $f
    $dst = Join-Path $RepoRoot $f
    if (-not (Test-Path -LiteralPath $src)) { continue }
    if ((Get-Item -LiteralPath $src -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { [void]$skipped.Add($src); continue }
    if (-not (Test-UnderRepo $dst) -or (Test-ReparsePath $dst $RepoRoot)) { [void]$skipped.Add($dst); continue }
    if (-not (Test-Path -LiteralPath $dst)) {
        [void]$added.Add($f)
        if (-not $DryRun) { Copy-Item -LiteralPath $src -Destination $dst }
    }
    elseif ((Get-CompareHash $src) -ne (Get-CompareHash $dst)) {
        if ($ResolveConflicts) {
            [void]$updated.Add($f)
            if (-not $DryRun) { Copy-Item -LiteralPath $src -Destination $dst -Force }
        }
        else { [void]$conflicts.Add($f) }
    }
}

if ($added.Count)   { Say "New in live (copied to repo):" Green;     $added   | ForEach-Object { Say "  + $_" Green } }
if ($updated.Count) { Say "Changed in live (updated in repo):" Yellow; $updated | ForEach-Object { Say "  ~ $_" Yellow } }
if ($conflicts.Count) { Say "Conflicts skipped (use -ResolveConflicts only after review):" Yellow; $conflicts | ForEach-Object { Say "  ! $_" Yellow } }
if ($skipped.Count) { Say "Unsafe or excluded paths skipped:" DarkGray; $skipped | ForEach-Object { Say "  - $_" DarkGray } }
if (-not $added.Count -and -not $updated.Count) { Say "Nothing to sync - repo already matches live." Green }

Say ""
if ($DryRun) {
    Say "Dry run only. Re-run without -DryRun to copy." Magenta
}
else {
    Say "Review the result, then commit:" Cyan
    Say "  git status --short"
    Say "  git add -A; git commit -m `"...`"; git push"
}

exit 0
