# multi-ai-debug 安裝腳本 (Windows PowerShell)
# 用法：在 repo 根目錄執行 .\install.ps1

$ErrorActionPreference = "Stop"
$SKILL_NAME = "multi-ai-debug"
$SKILL_DIR = "$env:USERPROFILE\.claude\skills\$SKILL_NAME"

Write-Host ""
Write-Host "=== multi-ai-debug 安裝程式 ===" -ForegroundColor Cyan
Write-Host ""

# ── 1. 確認前置工具 ──────────────────────────────────────────
Write-Host "[ 1/4 ] 檢查前置工具..." -ForegroundColor Yellow

$missing = @()

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    $missing += "Python 3  (https://www.python.org/downloads/)"
}
if (-not (Get-Command gemini -ErrorAction SilentlyContinue) -and
    -not (Get-Command gemini.cmd -ErrorAction SilentlyContinue)) {
    $missing += "Gemini CLI  (npm install -g @google/gemini-cli)"
}
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    $missing += "GitHub CLI  (https://cli.github.com/)"
}
if (-not (Get-Command codex -ErrorAction SilentlyContinue)) {
    Write-Host "  [!] Codex CLI 未安裝，Codex 參與者將無法使用（可選）" -ForegroundColor DarkYellow
}

if ($missing.Count -gt 0) {
    Write-Host ""
    Write-Host "  [X] 缺少以下必要工具，請先安裝：" -ForegroundColor Red
    foreach ($m in $missing) {
        Write-Host "      - $m" -ForegroundColor Red
    }
    Write-Host ""
    exit 1
}

Write-Host "  [OK] Python、Gemini CLI、GitHub CLI 都已安裝" -ForegroundColor Green

# ── 2. 複製 skill 檔案 ───────────────────────────────────────
Write-Host ""
Write-Host "[ 2/4 ] 安裝 skill 到 $SKILL_DIR ..." -ForegroundColor Yellow

New-Item -ItemType Directory -Force -Path $SKILL_DIR | Out-Null
New-Item -ItemType Directory -Force -Path "$SKILL_DIR\discussions" | Out-Null

$files = @("SKILL.md", "run.py", "config_set.py", "config.json")
foreach ($f in $files) {
    if (Test-Path ".\$f") {
        Copy-Item ".\$f" -Destination "$SKILL_DIR\$f" -Force
        Write-Host "  -> $f" -ForegroundColor DarkGray
    }
}

Write-Host "  [OK] Skill 檔案已複製" -ForegroundColor Green

# ── 3. 確認 Gemini CLI 已登入 ────────────────────────────────
Write-Host ""
Write-Host "[ 3/4 ] 確認 Gemini CLI 登入狀態..." -ForegroundColor Yellow

$geminiTest = echo "hi" | gemini.cmd 2>&1
if ($geminiTest -match "Error|auth|login|unauthorized" -and $geminiTest -notmatch "Warning") {
    Write-Host "  [!] Gemini CLI 可能尚未登入，請執行：gemini auth login" -ForegroundColor DarkYellow
} else {
    Write-Host "  [OK] Gemini CLI 正常" -ForegroundColor Green
}

# ── 4. 確認 GitHub Copilot 已登入 ────────────────────────────
Write-Host ""
Write-Host "[ 4/4 ] 確認 GitHub Copilot 登入狀態..." -ForegroundColor Yellow

$ghStatus = gh auth status 2>&1
if ($ghStatus -match "not logged in|not authenticated") {
    Write-Host "  [!] GitHub CLI 尚未登入，請執行：gh auth login" -ForegroundColor DarkYellow
} else {
    Write-Host "  [OK] GitHub CLI 已登入" -ForegroundColor Green
}

# ── 完成 ─────────────────────────────────────────────────────
Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host " 安裝完成！" -ForegroundColor Green
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""
Write-Host " 使用方式（在 Claude Code 裡）：" -ForegroundColor White
Write-Host "   /multi-ai-debug 你的問題" -ForegroundColor Yellow
Write-Host ""
Write-Host " 查看和修改設定：" -ForegroundColor White
Write-Host "   python -X utf8 $SKILL_DIR\config_set.py" -ForegroundColor Yellow
Write-Host ""
Write-Host " 討論記錄位置：" -ForegroundColor White
Write-Host "   $SKILL_DIR\discussions\" -ForegroundColor Yellow
Write-Host ""
