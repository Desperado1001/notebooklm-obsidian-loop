param(
    [string]$SkillName = "notebooklm-obsidian-loop",
    [string]$VaultPath = "",
    [string]$DefaultNotebook = "My Research",
    [switch]$InstallDeps,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

function Write-Step($msg) {
    Write-Host ">> $msg" -ForegroundColor Cyan
}

function Set-Or-ShowEnv([string]$Name, [string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) {
        $current = [Environment]::GetEnvironmentVariable($Name, "User")
        if ($current) {
            Write-Host "  $Name already set to: $current" -ForegroundColor Yellow
        } else {
            Write-Host "  $Name not set" -ForegroundColor Yellow
        }
        return
    }
    [Environment]::SetEnvironmentVariable($Name, $Value, "User")
    Write-Host "  set $Name" -ForegroundColor Green
}

$target = Join-Path $HOME ".claude\skills\$SkillName"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bridgePath = Join-Path $target "scripts\notebooklm_bridge.py"

Write-Step "Installing skill files"
New-Item -ItemType Directory -Force -Path $target | Out-Null
Copy-Item -Recurse -Force "$scriptDir\*" $target
Write-Host "  installed to $target" -ForegroundColor Green

if ($InstallDeps) {
    Write-Step "Installing Python dependencies"
    python -m pip install "notebooklm-py[browser]"
    python -m pip install pypinyin
    python -m playwright install chromium
    Write-Host "  dependencies installed" -ForegroundColor Green
}

Write-Step "Configuring environment variables"
if ($VaultPath) {
    $resolvedVault = (Resolve-Path -LiteralPath $VaultPath).Path
    Set-Or-ShowEnv "OBSIDIAN_VAULT_PATH" $resolvedVault
} else {
    Set-Or-ShowEnv "OBSIDIAN_VAULT_PATH" ""
}

Set-Or-ShowEnv "NOTEBOOKLM_DEFAULT_NOTEBOOK" $DefaultNotebook
Set-Or-ShowEnv "OBSIDIAN_DAILY_FOLDER" "Daily"
Set-Or-ShowEnv "OBSIDIAN_CONCEPTS_FOLDER" "Concepts"
Set-Or-ShowEnv "OBSIDIAN_PROJECTS_FOLDER" "Projects"

$askCmd = "python `"${bridgePath}`" ask --notebook `"{notebook}`" --question `"{question}`""
$importCmd = "python `"${bridgePath}`" import --notebook `"{notebook}`" --file `"{file}`""
Set-Or-ShowEnv "NOTEBOOKLM_ASK_CMD" $askCmd
Set-Or-ShowEnv "NOTEBOOKLM_IMPORT_CMD" $importCmd

Write-Step "Writing local env example"
$envExample = @"
OBSIDIAN_VAULT_PATH=$VaultPath
NOTEBOOKLM_DEFAULT_NOTEBOOK=$DefaultNotebook
NOTEBOOKLM_ASK_CMD=$askCmd
NOTEBOOKLM_IMPORT_CMD=$importCmd
OBSIDIAN_DAILY_FOLDER=Daily
OBSIDIAN_CONCEPTS_FOLDER=Concepts
OBSIDIAN_PROJECTS_FOLDER=Projects
"@
$envExamplePath = Join-Path $target ".env.example"
Set-Content -Path $envExamplePath -Value $envExample -Encoding UTF8
Write-Host "  wrote $envExamplePath" -ForegroundColor Green

Write-Step "Next steps"
Write-Host "  1. Restart your terminal or Claude Code so user env vars refresh." -ForegroundColor White
Write-Host "  2. Run: notebooklm login" -ForegroundColor White
Write-Host "  3. Test: python `"${bridgePath}`" list-notebooks" -ForegroundColor White
Write-Host "  4. Test: python `"${target}\scripts\obsidian_loop.py`" preflight" -ForegroundColor White
