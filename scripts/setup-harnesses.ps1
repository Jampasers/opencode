#Requires -Version 5.1
<#
Cross-harness setup for the shared DANKASTUR agent environment.

Supported harnesses:
  - OpenCode
  - Codex CLI
  - Claude Code
  - Gemini CLI (legacy)
  - Antigravity CLI

The repository remains the source of truth for AGENTS.md, agents/, and skills/.
This script creates host-specific adapters without storing secrets or changing
model/provider credentials.

Examples:
  .\scripts\setup-harnesses.ps1
  .\scripts\setup-harnesses.ps1 -Harnesses opencode,codex -SkillProfile core
  .\scripts\setup-harnesses.ps1 -Harnesses codex,claude,gemini -SkillProfile core
  .\scripts\setup-harnesses.ps1 -Harnesses all -DryRun
  .\scripts\setup-harnesses.ps1 -Scope project -ProjectPath C:\work\my-app
  .\scripts\setup-harnesses.ps1 -SkillProfile core

When -Harnesses is omitted, an interactive multi-select target menu is shown.
The OpenCode target invokes the repository's native scripts/setup.ps1 installer.
#>
[CmdletBinding()]
param(
    [ValidateSet('opencode', 'codex', 'claude', 'gemini', 'antigravity', 'all')]
    [string[]]$Harnesses = @(),
    [ValidateSet('core', 'extended', 'heavy', 'full', 'custom')]
    [string]$SkillProfile = 'full',
    [string[]]$Skills = @(),
    [ValidateSet('user', 'project', 'both')]
    [string]$Scope = 'user',
    [string]$ProjectPath = (Get-Location).Path,
    [switch]$DryRun,
    [switch]$ResolveConflicts
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ProjectRoot = [IO.Path]::GetFullPath($ProjectPath)

function Say([string]$Msg, [string]$Color = 'Gray') { Write-Host $Msg -ForegroundColor $Color }
function Step([string]$Msg) { Say ''; Say "==> $Msg" Cyan }
function Ok([string]$Msg) { Say "    [ok]   $Msg" Green }
function Warn([string]$Msg) { Say "    [warn] $Msg" Yellow }
function Plan([string]$Msg) { Say "    [plan] $Msg" Magenta }

function Resolve-HarnessSelection([string[]]$Requested) {
    $all = @('opencode', 'codex', 'claude', 'gemini', 'antigravity')
    if ($Requested -contains 'all') { return $all }
    if ($Requested.Count -gt 0) { return @($Requested | Select-Object -Unique) }

    if ([Console]::IsInputRedirected) {
        Warn 'No targets supplied in non-interactive mode; defaulting to all harnesses.'
        return $all
    }

    Step 'Select setup targets'
    Say '  [1] OpenCode       - native OpenCode config, tools, plugins and skills'
    Say '  [2] Codex CLI      - shared instructions and skills'
    Say '  [3] Claude Code    - instructions, skills and custom agents'
    Say '  [4] Gemini CLI     - GEMINI.md, shared skills and custom agents'
    Say '  [5] Antigravity    - instructions, skills and custom agents'
    Say '  [0] All targets' Cyan
    Say 'Enter one or more choices separated by commas (example: 1,2).'

    $numberMap = @{
        '1' = 'opencode'
        '2' = 'codex'
        '3' = 'claude'
        '4' = 'gemini'
        '5' = 'antigravity'
    }
    while ($true) {
        $answer = (Read-Host 'Targets').Trim().ToLowerInvariant()
        if (-not $answer) {
            Warn 'Choose at least one target.'
            continue
        }
        $tokens = @($answer -split '[,;\s]+' | Where-Object { $_ })
        if ($tokens -contains '0' -or $tokens -contains 'all') { return $all }

        $picked = New-Object System.Collections.ArrayList
        $invalid = New-Object System.Collections.ArrayList
        foreach ($token in $tokens) {
            $target = if ($numberMap.ContainsKey($token)) { $numberMap[$token] } else { $token }
            if ($target -notin $all) {
                [void]$invalid.Add($token)
            } elseif ($target -notin $picked) {
                [void]$picked.Add($target)
            }
        }
        if ($invalid.Count) {
            Warn "Unknown target(s): $($invalid -join ', '). Use 1-5 or harness names."
            continue
        }
        if ($picked.Count) { return @($picked) }
        Warn 'Choose at least one target.'
    }
}

function Get-SafeFiles([string]$Root) {
    if (-not (Test-Path -LiteralPath $Root)) { return @() }
    $pending = New-Object System.Collections.Stack
    $pending.Push($Root)
    $result = New-Object System.Collections.ArrayList
    while ($pending.Count) {
        $directory = [string]$pending.Pop()
        foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ($item.PSIsContainer) {
                $pending.Push($item.FullName)
            }
            elseif ($item.Name -notin @('.DS_Store', '.opencode-skill-profile.json') -and
                    $item.Extension -notin @('.pyc', '.pyo')) {
                [void]$result.Add($item)
            }
        }
    }
    return @($result)
}

function Test-ReparsePath([string]$Path, [string]$Root) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $full = [IO.Path]::GetFullPath($Path)
    $base = [IO.Path]::GetFullPath($Root).TrimEnd([char[]]"\/")
    $relative = if ($full.Length -gt $base.Length) {
        $full.Substring($base.Length).TrimStart([char[]]"\/")
    } else { '' }
    $current = $base
    foreach ($part in ($relative -split '[\\/]')) {
        if (-not $part) { continue }
        $current = Join-Path $current $part
        if (Test-Path -LiteralPath $current) {
            if ((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                return $true
            }
        }
    }
    return $false
}

function Copy-SafeTree([string]$Source, [string]$Destination) {
    if (-not (Test-Path -LiteralPath $Source)) { throw "source does not exist: $Source" }
    if ((Get-Item -LiteralPath $Source -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "reparse-point source rejected: $Source"
    }
    if ((Test-Path -LiteralPath $Destination) -and
        (Get-Item -LiteralPath $Destination -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "reparse-point destination rejected: $Destination"
    }
    foreach ($file in Get-SafeFiles $Source) {
        $relative = $file.FullName.Substring($Source.TrimEnd([char[]]"\/").Length + 1)
        $target = Join-Path $Destination $relative
        if (Test-ReparsePath $target $Destination) { throw "reparse-point destination path rejected: $target" }
        $parent = Split-Path -Parent $target
        if (-not (Test-Path -LiteralPath $parent)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
        Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    }
}

function Write-SafeText([string]$Path, [string]$Content) {
    if (Test-Path -LiteralPath $Path) {
        if ((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "reparse-point file rejected: $Path"
        }
        if (-not $ResolveConflicts) {
            Warn "conflict skipped: $Path"
            return
        }
    }
    $parent = Split-Path -Parent $Path
    if ($DryRun) {
        Plan "write $Path"
        return
    }
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    [IO.File]::WriteAllText($Path, $Content, (New-Object Text.UTF8Encoding($false)))
    Ok "wrote $Path"
}

function Get-Frontmatter([string]$Content, [string]$Key) {
    $match = [regex]::Match($Content, "(?ms)^---\s*(.*?)\s*---\s*")
    if (-not $match.Success) { return '' }
    $front = $match.Groups[1].Value
    $keyMatch = [regex]::Match($front, "(?m)^" + [regex]::Escape($Key) + ":\s*(.+?)\s*$")
    if (-not $keyMatch.Success) { return '' }
    $value = $keyMatch.Groups[1].Value.Trim()
    return $value.Trim('"', "'")
}

function Convert-AgentForHarness([string]$SourcePath) {
    $content = Get-Content -LiteralPath $SourcePath -Raw
    $name = [IO.Path]::GetFileNameWithoutExtension($SourcePath)
    $description = Get-Frontmatter $content 'description'
    if (-not $description) { $description = "Specialist agent: $name" }
    $mode = Get-Frontmatter $content 'mode'
    $body = [regex]::Replace($content, "(?ms)^---\s*.*?\s*---\s*", '').Trim()
    $descriptionEscaped = $description.Replace('\', '\\').Replace('"', '\"')
    $portability = @"
## Cross-harness metadata

This role is shared from the repository's OpenCode agent catalog.

- Original OpenCode mode: $mode
- Host permissions are **not** portable 1:1. Enforce shell/edit/network permissions using the current harness's own settings.
- The repository owner retains final approval for destructive, irreversible, credential, financial, and production actions.

"@
    $nl = [Environment]::NewLine
    return "---" + $nl + "name: $name" + $nl + "description: " + $descriptionEscaped + $nl + "---" + $nl + $nl + $portability + $nl + $body + $nl
}

function Convert-AgentForGeminiCli([string]$SourcePath) {
    # Gemini CLI's local subagents use Markdown/YAML with kind: local.
    $source = Get-Content -LiteralPath $SourcePath -Raw
    $description = Get-Frontmatter $source 'description'
    if (-not $description) {
        $description = "Specialist agent: $([IO.Path]::GetFileNameWithoutExtension($SourcePath))"
    }
    $descriptionEscaped = $description.Replace('\', '\\').Replace('"', '\"')
    $converted = Convert-AgentForHarness $SourcePath
    $nl = [Environment]::NewLine
    return ($converted -replace '(?m)^description:[^\r\n]*', ('description: "' + $descriptionEscaped + '"' + $nl + 'kind: local'))
}

function Get-AvailableSkills([string]$SkillRoot) {
    return @(Get-ChildItem -LiteralPath $SkillRoot -Directory -Force | Where-Object {
        -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
        (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md'))
    } | ForEach-Object { $_.Name })
}

function Get-SkillDependencies([string]$SkillPath) {
    $content = Get-Content -LiteralPath (Join-Path $SkillPath 'SKILL.md') -Raw
    $match = [regex]::Match($content, '(?m)^dependencies:\s*\[([^]]*)\]')
    if (-not $match.Success) { return @() }
    return @($match.Groups[1].Value -split ',' | ForEach-Object {
        $_.Trim().Trim('"', "'")
    } | Where-Object { $_ })
}

function Resolve-Skills([string]$Profile, [string[]]$Selected) {
    $skillRoot = Join-Path $RepoRoot 'skills'
    $manifestPath = Join-Path $skillRoot 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) { throw "missing skill manifest: $manifestPath" }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $available = Get-AvailableSkills $skillRoot
    switch ($Profile) {
        'full' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $available) { [void]$result.Add($name) }
        }
        'core' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in @($manifest.profiles.core.skills)) { [void]$result.Add([string]$name) }
        }
        'heavy' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in @($manifest.profiles.heavy.skills)) { [void]$result.Add([string]$name) }
        }
        'extended' {
            $excluded = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($profileName in @($manifest.profiles.extended.all_except)) {
                $spec = $manifest.profiles.$profileName
                if ($spec.all) {
                    foreach ($name in $available) { [void]$excluded.Add($name) }
                } else {
                    foreach ($name in @($spec.skills)) { [void]$excluded.Add([string]$name) }
                }
            }
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $available) {
                if (-not $excluded.Contains($name)) { [void]$result.Add($name) }
            }
        }
        'custom' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $Selected) { [void]$result.Add([string]$name) }
        }
    }
    foreach ($name in @($result)) {
        if ($name -notin $available) { throw "profile $Profile references missing skill $name" }
    }

    $changed = $true
    while ($changed) {
        $changed = $false
        foreach ($name in @($result)) {
            foreach ($dependency in Get-SkillDependencies (Join-Path $skillRoot $name)) {
                if ($dependency -and -not $result.Contains($dependency)) {
                    if ($dependency -notin $available) { throw "$name depends on missing skill $dependency" }
                    [void]$result.Add($dependency)
                    $changed = $true
                }
            }
        }
    }
    return @($result | Sort-Object)
}

function Copy-SkillSet([string]$Target, [string[]]$SkillNames) {
    $skillRoot = Join-Path $RepoRoot 'skills'
    if ((Test-Path -LiteralPath $Target) -and
        (Get-Item -LiteralPath $Target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "reparse-point skill target rejected: $Target"
    }
    $marker = Join-Path $Target '.dankastur-harness-skill-profile.json'
    $managed = @()
    if (Test-Path -LiteralPath $marker) {
        try {
            $markerData = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
            if ($markerData.schema_version -eq 1 -and $markerData.skills -is [array]) {
                $managed = @($markerData.skills)
            }
        } catch {
            throw "invalid skill marker: $marker"
        }
    }

    $total = $SkillNames.Count
    $index = 0
    foreach ($skill in $SkillNames) {
        $index++
        if ($total -gt 0) {
            Write-Progress -Activity "Syncing skills to $Target" -Status "$index of $total - $skill" -PercentComplete ([int](100 * $index / $total))
        }
        $source = Join-Path $skillRoot $skill
        $destination = Join-Path $Target $skill
        if (Test-Path -LiteralPath $destination) {
            if ((Get-Item -LiteralPath $destination -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "reparse-point skill destination rejected: $destination"
            }
            if ($skill -notin $managed) {
                Warn "unmanaged skill collision skipped: $destination"
                continue
            }
        }
        if ($DryRun) {
            Plan "sync skill $skill -> $Target"
            continue
        }
        New-Item -ItemType Directory -Path $destination -Force | Out-Null
        Copy-SafeTree $source $destination
        $managed += $skill
    }

    Write-Progress -Activity "Syncing skills to $Target" -Completed
    if (-not $DryRun) {
        $managed = @($managed | Sort-Object -Unique)
        New-Item -ItemType Directory -Path $Target -Force | Out-Null
        $markerJson = @{
            schema_version = 1
            source = 'Jampasers/opencode'
            profile = $SkillProfile
            skills = $managed
        } | ConvertTo-Json -Depth 4
        [IO.File]::WriteAllText($marker, $markerJson + [Environment]::NewLine, (New-Object Text.UTF8Encoding($false)))
    }
}

function Install-OpenCode() {
    $setupScript = Join-Path $RepoRoot 'scripts\setup.ps1'
    if (-not (Test-Path -LiteralPath $setupScript)) { throw "missing native OpenCode setup script: $setupScript" }

    $shell = Get-Command 'powershell.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $shell) { throw 'powershell.exe is required to run the native OpenCode setup script.' }

    $childArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $setupScript, '-SkillProfile', $SkillProfile)
    if ($SkillProfile -eq 'custom') {
        if (-not $Skills.Count) { throw 'SkillProfile custom requires one or more values in -Skills.' }
        $childArgs += '-Skills'
        $childArgs += $Skills
    }
    if ($DryRun) { $childArgs += '-DryRun' }
    if ($ResolveConflicts) { $childArgs += '-ResolveConflicts' }

    Step 'Running native OpenCode setup'
    Say 'OpenCode uses scripts/setup.ps1; this also checks/installs its pinned tooling and plugins.' DarkGray
    $previousCmdMode = $env:OPENCODE_SETUP_FROM_CMD
    try {
        $env:OPENCODE_SETUP_FROM_CMD = '1'
        & $shell.Source @childArgs
        $childExitCode = $LASTEXITCODE
    } finally {
        $env:OPENCODE_SETUP_FROM_CMD = $previousCmdMode
    }
    if ($childExitCode -ne 0) { throw "native OpenCode setup failed (exit $childExitCode)" }
    Ok 'OpenCode: native setup completed'
}

function Install-UserScope([string[]]$SelectedHarnesses, [string[]]$SkillNames) {
    $rootAgents = Get-Content -LiteralPath (Join-Path $RepoRoot 'AGENTS.md') -Raw
    $agentRoot = Join-Path $RepoRoot 'agents'

    if ('codex' -in $SelectedHarnesses) {
        $codexRoot = Join-Path $env:USERPROFILE '.codex'
        Write-SafeText (Join-Path $codexRoot 'AGENTS.md') $rootAgents
        Copy-SkillSet (Join-Path $env:USERPROFILE '.agents\skills') $SkillNames
        Ok 'Codex: AGENTS.md + portable skills'
    }

    if ('claude' -in $SelectedHarnesses) {
        $claudeRoot = Join-Path $env:USERPROFILE '.claude'
        Write-SafeText (Join-Path $claudeRoot 'CLAUDE.md') $rootAgents
        Copy-SkillSet (Join-Path $claudeRoot 'skills') $SkillNames
        $claudeAgents = Join-Path $claudeRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $claudeAgents $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Claude agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Claude agent $target"
            } else {
                New-Item -ItemType Directory -Path $claudeAgents -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
        Ok 'Claude Code: CLAUDE.md + skills + custom agents'
    }

    if ('gemini' -in $SelectedHarnesses) {
        $geminiRoot = Join-Path $env:USERPROFILE '.gemini'
        Write-SafeText (Join-Path $geminiRoot 'GEMINI.md') $rootAgents
        if ('codex' -notin $SelectedHarnesses) {
            Copy-SkillSet (Join-Path $env:USERPROFILE '.agents\skills') $SkillNames
        }
        $geminiAgents = Join-Path $geminiRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $geminiAgents $source.Name
            Write-SafeText $target (Convert-AgentForGeminiCli $source.FullName)
        }
        Ok 'Gemini CLI: GEMINI.md + shared skills + local custom agents'
    }

    if ('antigravity' -in $SelectedHarnesses) {
        $geminiRoot = Join-Path $env:USERPROFILE '.gemini'
        $configRoot = Join-Path $geminiRoot 'config'
        Write-SafeText (Join-Path $geminiRoot 'AGENTS.md') $rootAgents
        Copy-SkillSet (Join-Path $configRoot 'skills') $SkillNames
        $agAgents = Join-Path $configRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $agAgents $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Antigravity agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Antigravity agent $target"
            } else {
                New-Item -ItemType Directory -Path $agAgents -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
        Ok 'Antigravity CLI: AGENTS.md + skills + custom agents'
    }
}

function Install-ProjectScope([string[]]$SelectedHarnesses, [string[]]$SkillNames) {
    if (-not (Test-Path -LiteralPath $ProjectRoot)) { throw "project path does not exist: $ProjectRoot" }

    $sharedSkillTarget = Join-Path $ProjectRoot '.agents\skills'
    $sharedAgentTarget = Join-Path $ProjectRoot '.agents\agents'
    $claudeSkillTarget = Join-Path $ProjectRoot '.claude\skills'
    $claudeAgentTarget = Join-Path $ProjectRoot '.claude\agents'
    $agentRoot = Join-Path $RepoRoot 'agents'

    if ('codex' -in $SelectedHarnesses -or 'gemini' -in $SelectedHarnesses -or 'antigravity' -in $SelectedHarnesses) {
        Copy-SkillSet $sharedSkillTarget $SkillNames
    }
    if ('antigravity' -in $SelectedHarnesses) {
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $sharedAgentTarget $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Antigravity project agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Antigravity project agent $target"
            } else {
                New-Item -ItemType Directory -Path $sharedAgentTarget -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
    }
    if ('gemini' -in $SelectedHarnesses) {
        $rootAgents = Get-Content -LiteralPath (Join-Path $RepoRoot 'AGENTS.md') -Raw
        Write-SafeText (Join-Path $ProjectRoot 'GEMINI.md') $rootAgents
        $geminiAgentTarget = Join-Path $ProjectRoot '.gemini\agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $geminiAgentTarget $source.Name
            Write-SafeText $target (Convert-AgentForGeminiCli $source.FullName)
        }
    }

    if ('claude' -in $SelectedHarnesses) {
        Copy-SkillSet $claudeSkillTarget $SkillNames
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $claudeAgentTarget $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Claude project agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Claude project agent $target"
            } else {
                New-Item -ItemType Directory -Path $claudeAgentTarget -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
    }
}

Say 'DANKASTUR cross-harness setup' Cyan
Say "Repository: $RepoRoot"
Say "Scope: $Scope"
Say "Skill profile: $SkillProfile"

$selectedHarnesses = Resolve-HarnessSelection $Harnesses
if (-not $selectedHarnesses.Count) { throw 'no harness selected' }
if ('opencode' -in $selectedHarnesses -and $Scope -eq 'project') {
    throw 'OpenCode uses the native user/global setup only. Use -Scope user, or -Scope both when also installing project adapters for other harnesses.'
}
$adapterHarnesses = @($selectedHarnesses | Where-Object { $_ -ne 'opencode' })

$requiredAgentDir = Join-Path $RepoRoot 'agents'
$skillRoot = Join-Path $RepoRoot 'skills'
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot 'AGENTS.md'))) { throw 'missing AGENTS.md' }
if (-not (Test-Path -LiteralPath $requiredAgentDir)) { throw 'missing agents directory' }
if (-not (Test-Path -LiteralPath $skillRoot)) { throw 'missing skills directory' }

$skillNames = Resolve-Skills $SkillProfile $Skills
Ok "resolved $($skillNames.Count) skills"

Step 'Harness availability'
foreach ($harness in $selectedHarnesses) {
    $commandName = switch ($harness) {
        'opencode' { 'opencode' }
        'codex' { 'codex' }
        'claude' { 'claude' }
        'gemini' { 'gemini' }
        'antigravity' { 'agy' }
    }
    $command = Get-Command $commandName -ErrorAction SilentlyContinue
    if ($command) {
        Ok "$harness CLI detected: $($command.Source)"
    } elseif ($harness -eq 'opencode') {
        Warn 'OpenCode CLI not detected; the selected native setup will install it.'
    } else {
        Warn "$harness CLI not detected; installer only prepares configuration and skills"
    }
}

if ($Scope -in @('user', 'both') -and $adapterHarnesses.Count) {
    Step 'Installing user-scope adapters'
    Install-UserScope $adapterHarnesses $skillNames
}
if ($Scope -in @('project', 'both') -and $adapterHarnesses.Count) {
    Step "Installing project-scope adapters: $ProjectRoot"
    Install-ProjectScope $adapterHarnesses $skillNames
}
if ('opencode' -in $selectedHarnesses) {
    Install-OpenCode
}

Say ''
Say '======================================================================' Cyan
Say 'CROSS-HARNESS SETUP COMPLETE' Cyan
Say '======================================================================' Cyan
Say "Harnesses : $($selectedHarnesses -join ', ')"
if ('opencode' -in $selectedHarnesses) { Say 'OpenCode  : native user/global setup' DarkGray }
Say "Skills    : $($skillNames.Count) ($SkillProfile)"
Say "User scope: $($Scope -in @('user', 'both'))"
Say "Project scope: $($Scope -in @('project', 'both'))"
if ($DryRun) { Say 'Dry run only; no files were changed.' Magenta }
else { Say 'No secrets or provider credentials were written.' Green }
, ('description: "' + $descriptionEscaped + '"' + $nl + 'kind: local'))
}

function Get-AvailableSkills([string]$SkillRoot) {
    return @(Get-ChildItem -LiteralPath $SkillRoot -Directory -Force | Where-Object {
        -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
        (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md'))
    } | ForEach-Object { $_.Name })
}

function Get-SkillDependencies([string]$SkillPath) {
    $content = Get-Content -LiteralPath (Join-Path $SkillPath 'SKILL.md') -Raw
    $match = [regex]::Match($content, '(?m)^dependencies:\s*\[([^]]*)\]')
    if (-not $match.Success) { return @() }
    return @($match.Groups[1].Value -split ',' | ForEach-Object {
        $_.Trim().Trim('"', "'")
    } | Where-Object { $_ })
}

function Resolve-Skills([string]$Profile, [string[]]$Selected) {
    $skillRoot = Join-Path $RepoRoot 'skills'
    $manifestPath = Join-Path $skillRoot 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) { throw "missing skill manifest: $manifestPath" }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $available = Get-AvailableSkills $skillRoot
    switch ($Profile) {
        'full' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $available) { [void]$result.Add($name) }
        }
        'core' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in @($manifest.profiles.core.skills)) { [void]$result.Add([string]$name) }
        }
        'heavy' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in @($manifest.profiles.heavy.skills)) { [void]$result.Add([string]$name) }
        }
        'extended' {
            $excluded = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($profileName in @($manifest.profiles.extended.all_except)) {
                $spec = $manifest.profiles.$profileName
                if ($spec.all) {
                    foreach ($name in $available) { [void]$excluded.Add($name) }
                } else {
                    foreach ($name in @($spec.skills)) { [void]$excluded.Add([string]$name) }
                }
            }
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $available) {
                if (-not $excluded.Contains($name)) { [void]$result.Add($name) }
            }
        }
        'custom' {
            $result = New-Object 'System.Collections.Generic.HashSet[string]'
            foreach ($name in $Selected) { [void]$result.Add([string]$name) }
        }
    }
    foreach ($name in @($result)) {
        if ($name -notin $available) { throw "profile $Profile references missing skill $name" }
    }

    $changed = $true
    while ($changed) {
        $changed = $false
        foreach ($name in @($result)) {
            foreach ($dependency in Get-SkillDependencies (Join-Path $skillRoot $name)) {
                if ($dependency -and -not $result.Contains($dependency)) {
                    if ($dependency -notin $available) { throw "$name depends on missing skill $dependency" }
                    [void]$result.Add($dependency)
                    $changed = $true
                }
            }
        }
    }
    return @($result | Sort-Object)
}

function Copy-SkillSet([string]$Target, [string[]]$SkillNames) {
    $skillRoot = Join-Path $RepoRoot 'skills'
    if ((Test-Path -LiteralPath $Target) -and
        (Get-Item -LiteralPath $Target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "reparse-point skill target rejected: $Target"
    }
    $marker = Join-Path $Target '.dankastur-harness-skill-profile.json'
    $managed = @()
    if (Test-Path -LiteralPath $marker) {
        try {
            $markerData = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
            if ($markerData.schema_version -eq 1 -and $markerData.skills -is [array]) {
                $managed = @($markerData.skills)
            }
        } catch {
            throw "invalid skill marker: $marker"
        }
    }

    $total = $SkillNames.Count
    $index = 0
    foreach ($skill in $SkillNames) {
        $index++
        if ($total -gt 0) {
            Write-Progress -Activity "Syncing skills to $Target" -Status "$index of $total - $skill" -PercentComplete ([int](100 * $index / $total))
        }
        $source = Join-Path $skillRoot $skill
        $destination = Join-Path $Target $skill
        if (Test-Path -LiteralPath $destination) {
            if ((Get-Item -LiteralPath $destination -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "reparse-point skill destination rejected: $destination"
            }
            if ($skill -notin $managed) {
                Warn "unmanaged skill collision skipped: $destination"
                continue
            }
        }
        if ($DryRun) {
            Plan "sync skill $skill -> $Target"
            continue
        }
        New-Item -ItemType Directory -Path $destination -Force | Out-Null
        Copy-SafeTree $source $destination
        $managed += $skill
    }

    Write-Progress -Activity "Syncing skills to $Target" -Completed
    if (-not $DryRun) {
        $managed = @($managed | Sort-Object -Unique)
        New-Item -ItemType Directory -Path $Target -Force | Out-Null
        $markerJson = @{
            schema_version = 1
            source = 'Jampasers/opencode'
            profile = $SkillProfile
            skills = $managed
        } | ConvertTo-Json -Depth 4
        [IO.File]::WriteAllText($marker, $markerJson + [Environment]::NewLine, (New-Object Text.UTF8Encoding($false)))
    }
}

function Install-OpenCode() {
    $setupScript = Join-Path $RepoRoot 'scripts\setup.ps1'
    if (-not (Test-Path -LiteralPath $setupScript)) { throw "missing native OpenCode setup script: $setupScript" }

    $shell = Get-Command 'powershell.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $shell) { throw 'powershell.exe is required to run the native OpenCode setup script.' }

    $childArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $setupScript, '-SkillProfile', $SkillProfile)
    if ($SkillProfile -eq 'custom') {
        if (-not $Skills.Count) { throw 'SkillProfile custom requires one or more values in -Skills.' }
        $childArgs += '-Skills'
        $childArgs += $Skills
    }
    if ($DryRun) { $childArgs += '-DryRun' }
    if ($ResolveConflicts) { $childArgs += '-ResolveConflicts' }

    Step 'Running native OpenCode setup'
    Say 'OpenCode uses scripts/setup.ps1; this also checks/installs its pinned tooling and plugins.' DarkGray
    $previousCmdMode = $env:OPENCODE_SETUP_FROM_CMD
    try {
        $env:OPENCODE_SETUP_FROM_CMD = '1'
        & $shell.Source @childArgs
        $childExitCode = $LASTEXITCODE
    } finally {
        $env:OPENCODE_SETUP_FROM_CMD = $previousCmdMode
    }
    if ($childExitCode -ne 0) { throw "native OpenCode setup failed (exit $childExitCode)" }
    Ok 'OpenCode: native setup completed'
}

function Install-UserScope([string[]]$SelectedHarnesses, [string[]]$SkillNames) {
    $rootAgents = Get-Content -LiteralPath (Join-Path $RepoRoot 'AGENTS.md') -Raw
    $agentRoot = Join-Path $RepoRoot 'agents'

    if ('codex' -in $SelectedHarnesses) {
        $codexRoot = Join-Path $env:USERPROFILE '.codex'
        Write-SafeText (Join-Path $codexRoot 'AGENTS.md') $rootAgents
        Copy-SkillSet (Join-Path $env:USERPROFILE '.agents\skills') $SkillNames
        Ok 'Codex: AGENTS.md + portable skills'
    }

    if ('claude' -in $SelectedHarnesses) {
        $claudeRoot = Join-Path $env:USERPROFILE '.claude'
        Write-SafeText (Join-Path $claudeRoot 'CLAUDE.md') $rootAgents
        Copy-SkillSet (Join-Path $claudeRoot 'skills') $SkillNames
        $claudeAgents = Join-Path $claudeRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $claudeAgents $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Claude agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Claude agent $target"
            } else {
                New-Item -ItemType Directory -Path $claudeAgents -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
        Ok 'Claude Code: CLAUDE.md + skills + custom agents'

    }

    if ('gemini' -in $SelectedHarnesses) {
        $geminiRoot = Join-Path $env:USERPROFILE '.gemini'
        Write-SafeText (Join-Path $geminiRoot 'GEMINI.md') $rootAgents
        if ('codex' -notin $SelectedHarnesses) {
            Copy-SkillSet (Join-Path $env:USERPROFILE '.agents\skills') $SkillNames
        }
        $geminiAgents = Join-Path $geminiRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $geminiAgents $source.Name
            Write-SafeText $target (Convert-AgentForGeminiCli $source.FullName)
        }
        Ok 'Gemini CLI: GEMINI.md + shared skills + local custom agents'
    }


    if ('antigravity' -in $SelectedHarnesses) {
        $geminiRoot = Join-Path $env:USERPROFILE '.gemini'
        $configRoot = Join-Path $geminiRoot 'config'
        Write-SafeText (Join-Path $geminiRoot 'AGENTS.md') $rootAgents
        Copy-SkillSet (Join-Path $configRoot 'skills') $SkillNames
        $agAgents = Join-Path $configRoot 'agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $agAgents $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Antigravity agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Antigravity agent $target"
            } else {
                New-Item -ItemType Directory -Path $agAgents -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
        Ok 'Antigravity CLI: AGENTS.md + skills + custom agents'
    }
}

function Install-ProjectScope([string[]]$SelectedHarnesses, [string[]]$SkillNames) {
    if (-not (Test-Path -LiteralPath $ProjectRoot)) { throw "project path does not exist: $ProjectRoot" }

    $sharedSkillTarget = Join-Path $ProjectRoot '.agents\skills'
    $sharedAgentTarget = Join-Path $ProjectRoot '.agents\agents'
    $claudeSkillTarget = Join-Path $ProjectRoot '.claude\skills'
    $claudeAgentTarget = Join-Path $ProjectRoot '.claude\agents'
    $agentRoot = Join-Path $RepoRoot 'agents'

    if ('codex' -in $SelectedHarnesses -or 'gemini' -in $SelectedHarnesses -or 'antigravity' -in $SelectedHarnesses) {
        Copy-SkillSet $sharedSkillTarget $SkillNames
    }
    if ('antigravity' -in $SelectedHarnesses) {
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $sharedAgentTarget $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Antigravity project agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Antigravity project agent $target"
            } else {
                New-Item -ItemType Directory -Path $sharedAgentTarget -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
    }
    if ('gemini' -in $SelectedHarnesses) {
        $rootAgents = Get-Content -LiteralPath (Join-Path $RepoRoot 'AGENTS.md') -Raw
        Write-SafeText (Join-Path $ProjectRoot 'GEMINI.md') $rootAgents
        $geminiAgentTarget = Join-Path $ProjectRoot '.gemini\agents'
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $geminiAgentTarget $source.Name
            Write-SafeText $target (Convert-AgentForGeminiCli $source.FullName)
        }
    }

    if ('claude' -in $SelectedHarnesses) {
        Copy-SkillSet $claudeSkillTarget $SkillNames
        foreach ($source in Get-ChildItem -LiteralPath $agentRoot -Filter '*.md') {
            $target = Join-Path $claudeAgentTarget $source.Name
            if ((Test-Path -LiteralPath $target) -and -not $ResolveConflicts) {
                Warn "Claude project agent collision skipped: $target"
                continue
            }
            if ($DryRun) {
                Plan "write Claude project agent $target"
            } else {
                New-Item -ItemType Directory -Path $claudeAgentTarget -Force | Out-Null
                [IO.File]::WriteAllText($target, (Convert-AgentForHarness $source.FullName), (New-Object Text.UTF8Encoding($false)))
            }
        }
    }
}

Say 'DANKASTUR cross-harness setup' Cyan
Say "Repository: $RepoRoot"
Say "Scope: $Scope"
Say "Skill profile: $SkillProfile"

$selectedHarnesses = Resolve-HarnessSelection $Harnesses
if (-not $selectedHarnesses.Count) { throw 'no harness selected' }
if ('opencode' -in $selectedHarnesses -and $Scope -eq 'project') {
    throw 'OpenCode uses the native user/global setup only. Use -Scope user, or -Scope both when also installing project adapters for other harnesses.'
}
$adapterHarnesses = @($selectedHarnesses | Where-Object { $_ -ne 'opencode' })

$requiredAgentDir = Join-Path $RepoRoot 'agents'
$skillRoot = Join-Path $RepoRoot 'skills'
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot 'AGENTS.md'))) { throw 'missing AGENTS.md' }
if (-not (Test-Path -LiteralPath $requiredAgentDir)) { throw 'missing agents directory' }
if (-not (Test-Path -LiteralPath $skillRoot)) { throw 'missing skills directory' }

$skillNames = Resolve-Skills $SkillProfile $Skills
Ok "resolved $($skillNames.Count) skills"

Step 'Harness availability'
foreach ($harness in $selectedHarnesses) {
    $commandName = switch ($harness) {
        'opencode' { 'opencode' }
        'codex' { 'codex' }
        'claude' { 'claude' }
        'gemini' { 'gemini' }
        'antigravity' { 'agy' }
    }
    $command = Get-Command $commandName -ErrorAction SilentlyContinue
    if ($command) {
        Ok "$harness CLI detected: $($command.Source)"
    } elseif ($harness -eq 'opencode') {
        Warn 'OpenCode CLI not detected; the selected native setup will install it.'
    } else {
        Warn "$harness CLI not detected; installer only prepares configuration and skills"
    }
}

if ($Scope -in @('user', 'both') -and $adapterHarnesses.Count) {
    Step 'Installing user-scope adapters'
    Install-UserScope $adapterHarnesses $skillNames
}
if ($Scope -in @('project', 'both') -and $adapterHarnesses.Count) {
    Step "Installing project-scope adapters: $ProjectRoot"
    Install-ProjectScope $adapterHarnesses $skillNames
}
if ('opencode' -in $selectedHarnesses) {
    Install-OpenCode
}

Say ''
Say '======================================================================' Cyan
Say 'CROSS-HARNESS SETUP COMPLETE' Cyan
Say '======================================================================' Cyan
Say "Harnesses : $($selectedHarnesses -join ', ')"
if ('opencode' -in $selectedHarnesses) { Say 'OpenCode  : native user/global setup' DarkGray }
Say "Skills    : $($skillNames.Count) ($SkillProfile)"
Say "User scope: $($Scope -in @('user', 'both'))"
Say "Project scope: $($Scope -in @('project', 'both'))"
if ($DryRun) { Say 'Dry run only; no files were changed.' Magenta }
else { Say 'No secrets or provider credentials were written.' Green }
