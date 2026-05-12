# /multi-ai-debug

讓 Gemini CLI、GitHub Copilot CLI（可選 Codex CLI）針對你的程式問題進行多輪討論。
每個問題產生一個獨立的 HTML 討論頁面，最後由 Claude 做總結。

## 使用方式

在 Claude Code 中輸入：

```
/multi-ai-debug 你的問題
/multi-ai-debug 這段程式碼為什麼回傳 undefined？
/multi-ai-debug 幫我分析這個 async function 的效能問題
```

也可以帶檔案：

```
/multi-ai-debug 這個函數有什麼問題？ src/utils.py
```

## Skill 執行步驟

當使用者輸入 `/multi-ai-debug <問題>` 時，執行以下步驟：

### Step 1: 擷取問題和檔案路徑

從使用者輸入中取得：
- `QUESTION`：問題文字（`/multi-ai-debug` 後面的內容）
- `FILE`：如果有提到檔案路徑，一起帶入

### Step 2: 執行討論

```bash
cd "$(pwd)" && python -X utf8 ~/.claude/skills/multi-ai-debug/run.py "QUESTION"
```

如果有檔案：
```bash
cd "$(pwd)" && python -X utf8 ~/.claude/skills/multi-ai-debug/run.py "QUESTION" "FILE"
```

### Step 3: Claude 仲裁總結

當 terminal 出現「Claude 請在此輸入仲裁結論」時，Claude 根據上方的完整對話記錄，輸入一段總結，格式：

```
## 仲裁結論

**各方共識：** [列出 AI 們都同意的點]

**主要分歧：** [列出不同意見]

**建議採用：** [給出最終建議，說明原因]

**行動項目：**
- [ ] 具體步驟 1
- [ ] 具體步驟 2
END
```

### Step 4: 完成

瀏覽器會自動開啟該次討論的 HTML 頁面。告知使用者檔案位置。

## 設定管理

查看和修改設定：
```bash
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py
```

常用設定：
```bash
# 切換 Copilot 模型
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py copilot_model gpt-5

# 移除 Codex（沒額度時）
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py participants gemini copilot

# 加回 Codex
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py participants gemini codex copilot

# 調整每輪字數
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py max_words 500
```

## 討論記錄位置

每次討論產生獨立 HTML：
```
~/.claude/skills/multi-ai-debug/discussions/YYYYMMDD_HHMMSS_問題前20字.html
```
