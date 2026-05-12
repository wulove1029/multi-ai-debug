#!/bin/bash
# multi-ai-debug 安裝腳本 (macOS / Linux)
# 用法：在 repo 根目錄執行 bash install.sh

set -e
SKILL_NAME="multi-ai-debug"
SKILL_DIR="$HOME/.claude/skills/$SKILL_NAME"

echo ""
echo "=== multi-ai-debug 安裝程式 ==="
echo ""

# ── 1. 確認前置工具 ──────────────────────────────────────────
echo "[ 1/4 ] 檢查前置工具..."

MISSING=()
command -v python3 &>/dev/null || MISSING+=("Python 3  (https://www.python.org/downloads/)")
command -v gemini  &>/dev/null || MISSING+=("Gemini CLI  (npm install -g @google/gemini-cli)")
command -v gh      &>/dev/null || MISSING+=("GitHub CLI  (https://cli.github.com/)")
command -v codex   &>/dev/null || echo "  [!] Codex CLI 未安裝，Codex 參與者將無法使用（可選）"

if [ ${#MISSING[@]} -gt 0 ]; then
    echo ""
    echo "  [X] 缺少以下必要工具，請先安裝："
    for m in "${MISSING[@]}"; do echo "      - $m"; done
    echo ""
    exit 1
fi
echo "  [OK] Python、Gemini CLI、GitHub CLI 都已安裝"

# ── 2. 複製 skill 檔案 ───────────────────────────────────────
echo ""
echo "[ 2/4 ] 安裝 skill 到 $SKILL_DIR ..."

mkdir -p "$SKILL_DIR/discussions"
for f in SKILL.md run.py config_set.py config.json; do
    [ -f "./$f" ] && cp "./$f" "$SKILL_DIR/$f" && echo "  -> $f"
done
echo "  [OK] Skill 檔案已複製"

# ── 3. 確認 Gemini CLI 已登入 ────────────────────────────────
echo ""
echo "[ 3/4 ] 確認 Gemini CLI 登入狀態..."
if echo "hi" | gemini 2>&1 | grep -qi "auth\|login\|unauthorized"; then
    echo "  [!] Gemini CLI 可能尚未登入，請執行：gemini auth login"
else
    echo "  [OK] Gemini CLI 正常"
fi

# ── 4. 確認 GitHub Copilot 已登入 ────────────────────────────
echo ""
echo "[ 4/4 ] 確認 GitHub Copilot 登入狀態..."
if gh auth status 2>&1 | grep -qi "not logged\|not authenticated"; then
    echo "  [!] GitHub CLI 尚未登入，請執行：gh auth login"
else
    echo "  [OK] GitHub CLI 已登入"
fi

# ── 完成 ─────────────────────────────────────────────────────
echo ""
echo "======================================"
echo " 安裝完成！"
echo "======================================"
echo ""
echo " 使用方式（在 Claude Code 裡）："
echo "   /multi-ai-debug 你的問題"
echo ""
echo " 查看和修改設定："
echo "   python3 -X utf8 $SKILL_DIR/config_set.py"
echo ""
echo " 討論記錄位置："
echo "   $SKILL_DIR/discussions/"
echo ""
