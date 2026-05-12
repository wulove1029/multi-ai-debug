# multi-ai-debug

讓 **Gemini**、**Copilot**、**Codex** 針對你的程式問題進行多輪討論，
每個 AI 看到前一個的回答後針對性回應，最後由 Claude 做仲裁總結。
每個問題產生一個獨立的 HTML 討論頁面。

## 快速安裝

### Windows
```powershell
git clone https://github.com/你的帳號/multi-ai-debug
cd multi-ai-debug
.\install.ps1
```

### macOS / Linux
```bash
git clone https://github.com/你的帳號/multi-ai-debug
cd multi-ai-debug
bash install.sh
```

## 前置需求

| 工具 | 安裝指令 | 必要？ |
|------|---------|--------|
| Python 3 | [python.org](https://www.python.org/downloads/) | 必要 |
| Gemini CLI | `npm install -g @google/gemini-cli` | 必要 |
| GitHub CLI + Copilot | [cli.github.com](https://cli.github.com/) | 必要 |
| Codex CLI | [OpenAI Codex](https://github.com/openai/codex) | 可選 |

安裝後需要登入：
```bash
gemini auth login   # Gemini
gh auth login       # GitHub Copilot
```

## 使用方式

在 Claude Code 裡輸入：
```
/multi-ai-debug 你的問題
/multi-ai-debug 這段程式碼為什麼回傳 undefined？
/multi-ai-debug 幫我分析這個 async function 的效能問題
```

帶程式碼檔案：
```
/multi-ai-debug 這個函數有什麼問題？ src/utils.py
```

## 設定

查看目前設定：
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

# 調整每輪字數上限
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py max_words 500

# 調整最多幾輪
python -X utf8 ~/.claude/skills/multi-ai-debug/config_set.py max_rounds 3
```

### config.json 欄位說明

```json
{
  "gemini_model": "",              // 空白 = Gemini 預設
  "copilot_model": "claude-sonnet-4.5",
  "codex_model": "",               // 空白 = Codex 預設
  "max_words_per_round": 300,      // 每輪回答字數上限
  "max_extra_rounds": 2,           // 最多自動延伸幾輪
  "participants": ["gemini", "copilot"]  // 參與的 AI
}
```

**Copilot 可選模型：**
`claude-sonnet-4.5` · `claude-haiku-4.5` · `claude-opus-4.5` · `gpt-5` · `gpt-5-mini` · `gpt-5.2` · `gemini-3-pro-preview`

## 討論記錄

每次討論產生獨立 HTML 檔案：
```
~/.claude/skills/multi-ai-debug/discussions/
  20260512_133416_JavaScript 的 var 和 l.html
  20260512_140000_async function 回傳 undefin.html
  ...
```

## 運作原理

1. Gemini 先分析問題
2. 下一個 AI 讀到 Gemini 的回答，針對性補充或反駁
3. 自動偵測未解疑問，決定是否再跑一輪（最多 `max_extra_rounds` 輪）
4. Claude 輸入仲裁總結
5. 生成 HTML，瀏覽器自動開啟
