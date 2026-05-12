#!/usr/bin/env python3
"""
multi-ai-debug — 多 AI 輪流討論程式問題
Usage: python -X utf8 run.py "你的問題" [檔案路徑]

設定檔：config.json（同目錄）
"""

import sys
import subprocess
import os
import tempfile
import datetime
import json
import re
import shutil
import base64

# Windows UTF-8 輸出
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))

# ── 讀取設定檔 ─────────────────────────────────────────────
def load_config() -> dict:
    config_path = os.path.join(SKILL_DIR, "config.json")
    defaults = {
        "gemini_model": "auto-gemini-3",
        "copilot_model": "claude-sonnet-4.6",
        "claude_model": "claude-sonnet-4-6",
        "codex_model": "gpt-5.5 high",
        "max_words_per_round": 300,
        "rounds": 2,
        "participants": ["gemini", "codex", "claude", "copilot"]
    }
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            user_cfg = json.load(f)
        defaults.update(user_cfg)
    return defaults

# ── 顏色輸出 ───────────────────────────────────────────────
def p(color, text):
    codes = {"cyan": "\033[96m", "yellow": "\033[93m", "orange": "\033[33m",
             "magenta": "\033[95m",
             "green": "\033[92m", "dim": "\033[2m", "reset": "\033[0m"}
    print(f"{codes.get(color,'')}{text}{codes['reset']}", flush=True)

# ── Gemini CLI ─────────────────────────────────────────────
def call_gemini(prompt: str, cfg: dict) -> str:
    p("cyan", "\n[Gemini] 思考中...")
    cmd = ["gemini.cmd"] if sys.platform == "win32" else ["gemini"]
    env = {**os.environ, "NO_COLOR": "1"}
    # 如果設定了 model，加入 --model flag
    model = cfg.get("gemini_model", "")
    if model and model not in ("default", "auto"):
        cmd += ["-m", model]
    result = subprocess.run(
        cmd,
        input=prompt.encode("utf-8"),
        capture_output=True,
        env=env
    )
    output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    lines = [l for l in output.splitlines()
             if not l.startswith("Warning:") and not l.startswith("Ripgrep")
             and not l.startswith("Using model:")]
    return "\n".join(lines).strip()

# ── GitHub Copilot CLI ─────────────────────────────────────
def call_copilot(prompt: str, cfg: dict) -> str:
    p("yellow", "\n[Copilot] 回應中...")
    model = cfg.get("copilot_model", "")
    # 用暫存檔 + PowerShell 繞過 Windows 命令列長度限制
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(prompt)
        prompt_file = f.name
    try:
        if sys.platform == "win32":
            prompt_file_ps = prompt_file.replace("'", "''")
            model_ps = model.replace("'", "''")
            model_arg = f", '--model', '{model_ps}'" if model else ""
            ps1_lines = [
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8",
                f"$p = [System.IO.File]::ReadAllText('{prompt_file_ps}', [System.Text.Encoding]::UTF8)",
                f"$copilotArgs = @('-p', $p, '--silent'{model_arg})",
                "& copilot @copilotArgs",
            ]
            ps1_content = "\r\n".join(ps1_lines) + "\r\n"
            ps1_file = prompt_file.replace(".txt", ".ps1")
            with open(ps1_file, "w", encoding="utf-8-sig", newline="") as ps1f:
                ps1f.write(ps1_content)
            result = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1_file],
                capture_output=True,
                env={**os.environ, "NO_COLOR": "1"}
            )
            try:
                os.unlink(ps1_file)
            except Exception:
                pass
        else:
            extra = ["--model", model] if model else []
            result = subprocess.run(
                ["gh", "copilot", "-p", prompt] + extra,
                capture_output=True,
                env={**os.environ, "NO_COLOR": "1"}
            )
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    finally:
        try:
            os.unlink(prompt_file)
        except Exception:
            pass
    # 過濾 usage stats
    lines = [l for l in output.splitlines()
             if not re.match(r"^(Total|API|Breakdown|Session|\s+claude|\s+gemini|\s+gpt)", l)]
    return "\n".join(lines).strip()

# ── Codex CLI ───────────────────────────────────────────────
def call_claude(prompt: str, cfg: dict) -> str:
    p("magenta", "\n[Claude Code] 回應中...")
    model = cfg.get("claude_model", "")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(prompt)
        prompt_file = f.name
    ps1_file = None
    try:
        claude_bin = shutil.which("claude.cmd") if sys.platform == "win32" else None
        claude_bin = claude_bin or shutil.which("claude") or "claude"
        if sys.platform == "win32":
            cmd = [claude_bin, "-p"]
            if model:
                cmd += ["--model", model]
            cmd += ["--output-format", "text", prompt]
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=60,
                env={**os.environ, "NO_COLOR": "1"}
            )
        else:
            if model:
                cmd = [
                    claude_bin, "-p", "--model", model,
                    "--output-format", "text", prompt
                ]
            else:
                cmd = [
                    claude_bin, "-p",
                    "--output-format", "text", prompt
                ]
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=60,
                env={**os.environ, "NO_COLOR": "1"}
            )
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace").strip()
        if result.returncode != 0:
            return f"[Claude Code 無法回應] {output}".strip()
        return output or "[Claude Code 無法回應]"
    except subprocess.TimeoutExpired:
        return "[Claude Code 無法回應] timeout"
    except Exception as exc:
        return f"[Claude Code 無法回應] {exc}"
    finally:
        for path in (prompt_file, ps1_file):
            try:
                if path:
                    os.unlink(path)
            except Exception:
                pass

def find_codex_workdir() -> tuple[str, bool]:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=os.getcwd(),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            root = result.stdout.strip()
            if root:
                return root, True
    except Exception:
        pass
    return os.getcwd(), False

def filter_codex_output(output: str) -> str:
    lines = []
    for line in output.splitlines():
        clean = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line).strip()
        if not clean:
            continue
        if re.match(r"^(codex|thinking|working|running|exec|tokens used|session)", clean, re.I):
            continue
        if clean in {"-", "\\", "|", "/"}:
            continue
        lines.append(clean)
    return "\n".join(lines).strip()

def extract_codex_error(output: str) -> str:
    match = re.search(r'"message"\s*:\s*"([^"]+)"', output)
    if match:
        return match.group(1)
    for line in output.splitlines():
        clean = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line).strip()
        if clean.startswith("ERROR:"):
            return clean
    return ""

def participant_identity(speaker: str, cfg: dict) -> str:
    if speaker == "gemini":
        return f"Gemini CLI，工具設定模型/模式：{cfg.get('gemini_model', '') or 'default'}"
    if speaker == "codex":
        return f"Codex CLI，工具設定模型/模式：{cfg.get('codex_model', '') or 'default'}"
    if speaker == "claude":
        model = cfg.get("claude_model", "") or "default"
        return f"Claude Code，工具設定模型/模式：{model} (Claude Sonnet 4.6)"
    if speaker == "copilot":
        return f"GitHub Copilot CLI，工具設定模型/模式：{cfg.get('copilot_model', '') or 'default'}"
    return f"{speaker}，工具設定模型/模式：default"

def participant_identity_answer(speaker: str, cfg: dict) -> str:
    if speaker == "gemini":
        return f"我是 Gemini CLI，使用的模型/模式是 {cfg.get('gemini_model', '') or 'default'}。"
    if speaker == "codex":
        return f"我是 Codex CLI，使用的模型/模式是 {cfg.get('codex_model', '') or 'default'}。"
    if speaker == "claude":
        model = cfg.get("claude_model", "") or "default"
        return f"我是 Claude Code，使用的模型/模式是 {model} (Claude Sonnet 4.6)。"
    if speaker == "copilot":
        return f"我是 GitHub Copilot CLI，使用的模型/模式是 {cfg.get('copilot_model', '') or 'default'}。"
    return f"我是 {speaker}，使用的模型/模式是 default。"

def call_codex(prompt: str, cfg: dict) -> str:
    p("green", "\n[Codex] 分析中...")
    model = cfg.get("codex_model", "")
    workdir, is_repo = find_codex_workdir()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", prefix=".multi-ai-debug-", dir=workdir,
                                     delete=False, encoding="utf-8") as f:
        f.write(prompt)
        prompt_file = f.name
    response_file = tempfile.NamedTemporaryFile(suffix=".txt", prefix=".multi-ai-debug-", dir=workdir,
                                                delete=False).name
    ps1_file = None
    try:
        def run_codex(model_name: str):
            try:
                open(response_file, "w", encoding="utf-8").close()
            except Exception:
                pass
            model_parts = model_name.split()
            codex_model = model_parts[0] if model_parts else ""
            reasoning_effort = model_parts[1] if len(model_parts) > 1 else ""
            codex_bin = shutil.which("codex.exe") if sys.platform == "win32" else None
            codex_bin = codex_bin or shutil.which("codex") or "codex"
            cmd = [
                codex_bin, "exec", "-s", "read-only", "--color", "never",
                "--output-last-message", response_file,
            ]
            if codex_model:
                cmd += ["-m", codex_model]
            if reasoning_effort:
                cmd += ["-c", f'model_reasoning_effort="{reasoning_effort}"']
            if not is_repo:
                cmd.append("--skip-git-repo-check")
            cmd.append(prompt)
            if sys.platform == "win32":
                nonlocal ps1_file
                prompt_file_ps = prompt_file.replace("'", "''")
                response_file_ps = response_file.replace("'", "''")
                codex_bin_ps = codex_bin.replace("'", "''")
                ps1_file = prompt_file.replace(".txt", ".ps1")
                args = ["'exec'", "'-s'", "'read-only'", "'--color'", "'never'",
                        "'--output-last-message'", f"'{response_file_ps}'"]
                if codex_model:
                    args += ["'-m'", f"'{codex_model.replace(chr(39), chr(39) + chr(39))}'"]
                if reasoning_effort:
                    escaped_effort = reasoning_effort.replace("'", "''")
                    args += ["'-c'", f"'model_reasoning_effort=\"{escaped_effort}\"'"]
                if not is_repo:
                    args.append("'--skip-git-repo-check'")
                args.append("$p")
                ps1_lines = [
                    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8",
                    f"$p = [System.IO.File]::ReadAllText('{prompt_file_ps}', [System.Text.Encoding]::UTF8)",
                    f"$codexArgs = @({', '.join(args)})",
                    f"& '{codex_bin_ps}' @codexArgs",
                ]
                with open(ps1_file, "w", encoding="utf-8-sig", newline="") as ps1f:
                    ps1f.write("\r\n".join(ps1_lines) + "\r\n")
                return subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1_file],
                    cwd=workdir,
                    capture_output=True,
                    timeout=60,
                    env={**os.environ, "NO_COLOR": "1"}
                )
            return subprocess.run(
                cmd,
                cwd=workdir,
                capture_output=True,
                timeout=60,
                env={**os.environ, "NO_COLOR": "1"}
            )

        result = run_codex(model)
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
        if not model and "requires a newer version of Codex" in output:
            result = run_codex("gpt-5.2")
            output = (result.stdout + result.stderr).decode("utf-8", errors="replace")

        response = ""
        if os.path.exists(response_file):
            with open(response_file, encoding="utf-8", errors="replace") as f:
                response = f.read().strip()
        if not response:
            response = filter_codex_output(output)
        if result.returncode != 0:
            error = extract_codex_error(output)
            return f"[Codex 無法回應] {error}".strip()
        return response or "[Codex 無法回應]"
    except subprocess.TimeoutExpired:
        return "[Codex 無法回應] timeout"
    except Exception as exc:
        return f"[Codex 無法回應] {exc}"
    finally:
        for path in (prompt_file, ps1_file, response_file):
            try:
                if path:
                    os.unlink(path)
            except Exception:
                pass

# ── HTML 生成 ──────────────────────────────────────────────
def build_html(question: str, context_file: str,
               conversation: list, claude_verdict: str, cfg: dict) -> str:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cf_line = f'<div class="context-file">File: {context_file}</div>' if context_file else ""

    # 每個 AI 的樣式
    styles = {
        "gemini":  ("G", "gemini",  "#58a6ff", "#1a3a5c", "#1f6feb"),
        "codex":   ("X", "codex",   "#3fb950", "#1a2f1a", "#2ea043"),
        "claude":  ("C", "claude",  "#ffb86b", "#3a2416", "#d97745"),
        "copilot": ("P", "copilot", "#a371f7", "#2d1b69", "#6e40c9"),
    }

    bubbles_html = ""
    current_round = 0
    for i, entry in enumerate(conversation):
        # 相容新格式 (speaker, round, text) 和舊格式 (speaker, text)
        if len(entry) == 3:
            speaker, round_num, text = entry
        else:
            speaker, text = entry
            round_num = 1

        s = styles.get(speaker, ("?", "unknown", "#aaa", "#222", "#555"))
        abbr, css_class, color, bg, border = s

        # 輪次分隔標題
        if round_num != current_round:
            current_round = round_num
            label = f"第 {round_num} 輪" if round_num == 1 else f"第 {round_num} 輪（自動延伸）"
            bubbles_html += f"""
  <div class="round-header">{label}</div>"""

        prev = f'<div class="responding-to">回應上一輪討論...</div>' if round_num > 1 else (
            f'<div class="responding-to">回應 {conversation[i-1][0].title() if len(conversation[i-1])==2 else conversation[i-1][0].title()} 的分析...</div>' if i > 0 and round_num == 1 else ""
        )
        bubbles_html += f"""
  <div class="message">
    <div class="avatar" style="background:{bg};color:{color};border:2px solid {border}">{abbr}</div>
    <div class="bubble">
      <div class="name" style="color:{color}">{speaker.title()}</div>
      {prev}
      <div class="text">{text}</div>
    </div>
  </div>"""

    codex_model_label = cfg.get('codex_model','') or 'default'
    model_info = (
        f"Gemini: {cfg.get('gemini_model','default')} | "
        f"Codex: {codex_model_label} | "
        f"Claude Code: {cfg.get('claude_model','default')} | "
        f"Copilot: {cfg.get('copilot_model','default')}"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI 多模型討論 — {ts}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #0d1117; color: #e6edf3; min-height: 100vh;
         padding: 28px 32px; max-width: 860px; margin: 0 auto; }}
  h1 {{ font-size: 15px; color: #7d8590; margin-bottom: 6px; font-weight: 400; }}
  .model-info {{ font-size: 11px; color: #484f58; margin-bottom: 24px; font-family: monospace; }}
  .question-box {{ background: #161b22; border: 1px solid #30363d; border-radius: 12px;
                   padding: 16px 20px; margin-bottom: 28px; }}
  .qlabel {{ font-size: 11px; color: #7d8590; text-transform: uppercase;
             letter-spacing: 0.5px; margin-bottom: 8px; }}
  .context-file {{ font-size: 12px; color: #484f58; margin-top: 8px; font-family: monospace; }}
  .thread {{ display: flex; flex-direction: column; gap: 18px; }}
  .message {{ display: flex; gap: 14px; }}
  .avatar {{ width: 40px; height: 40px; border-radius: 50%; display: flex;
             align-items: center; justify-content: center; font-weight: 700;
             font-size: 14px; flex-shrink: 0; margin-top: 2px; }}
  .bubble {{ background: #161b22; border: 1px solid #30363d; border-radius: 12px;
             padding: 14px 18px; flex: 1; }}
  .name {{ font-size: 13px; font-weight: 600; margin-bottom: 8px; }}
  .responding-to {{ font-size: 12px; color: #7d8590; margin-bottom: 10px;
                    padding: 6px 10px; background: #0d1117; border-radius: 6px;
                    border-left: 3px solid #30363d; }}
  .text {{ font-size: 14px; line-height: 1.75; white-space: pre-wrap; }}
  .verdict {{ margin-top: 28px; background: #161b22;
              border: 1px solid rgba(240,136,62,0.35); border-radius: 12px;
              padding: 20px 24px; }}
  .verdict-label {{ font-size: 11px; color: #f0883e; text-transform: uppercase;
                    letter-spacing: 0.5px; margin-bottom: 14px; display: flex;
                    align-items: center; gap: 8px; }}
  .verdict-label::after {{ content: ''; flex: 1; height: 1px; background: rgba(240,136,62,0.3); }}
  .verdict .text {{ font-size: 14px; line-height: 1.75; white-space: pre-wrap; }}
  code {{ background: #0d1117; padding: 2px 6px; border-radius: 4px;
          font-family: monospace; font-size: 13px; color: #79c0ff; }}
  strong {{ color: #e6edf3; }}
  .round-header {{ font-size: 11px; color: #7d8590; text-transform: uppercase;
                   letter-spacing: 0.8px; padding: 8px 0 4px; margin-top: 8px;
                   border-top: 1px solid #21262d; }}
</style>
</head>
<body>
<h1>AI 多模型討論 · {ts}</h1>
<div class="model-info">{model_info}</div>

<div class="question-box">
  <div class="qlabel">問題</div>
  <div style="font-size:15px;line-height:1.6">{question}</div>
  {cf_line}
</div>

<div class="thread">
{bubbles_html}
</div>

<div class="verdict">
  <div class="verdict-label">Claude 仲裁結論</div>
  <div class="text">{claude_verdict}</div>
</div>

</body>
</html>"""

BOARD_SHELL = (
'<!DOCTYPE html>\n'
'<html lang="zh-TW">\n'
'<head>\n'
'<meta charset="UTF-8">\n'
'<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
'<title>AI 多模型討論版</title>\n'
'<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>\n'
'<style>\n'
'* { box-sizing: border-box; margin: 0; padding: 0; }\n'
'body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;\n'
'       background: #0d1117; color: #e6edf3; min-height: 100vh; }\n'
'.board-header { background: #161b22; border-bottom: 1px solid #30363d;\n'
'                padding: 14px 32px; position: sticky; top: 0; z-index: 10;\n'
'                display: flex; align-items: center; justify-content: space-between; }\n'
'.board-title { font-size: 15px; font-weight: 600; color: #e6edf3; }\n'
'.board-subtitle { font-size: 12px; color: #7d8590; margin-top: 2px; }\n'
'.board-body { max-width: 900px; margin: 0 auto; padding: 28px 32px; }\n'
'.thread { border: 1px solid #30363d; border-radius: 12px; margin-bottom: 28px; overflow: hidden; }\n'
'.thread-header { background: #161b22; padding: 14px 20px;\n'
'                 border-bottom: 1px solid #30363d;\n'
'                 display: flex; align-items: baseline; gap: 12px; }\n'
'.thread-q { font-size: 15px; font-weight: 600; flex: 1; }\n'
'.thread-meta { font-size: 11px; color: #7d8590; white-space: nowrap; }\n'
'.thread-models { font-size: 11px; color: #484f58; font-family: monospace;\n'
'                 padding: 6px 20px; background: #0d1117;\n'
'                 border-bottom: 1px solid #21262d; }\n'
'.thread-body { padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; }\n'
'.round-header { font-size: 11px; color: #7d8590; text-transform: uppercase;\n'
'                letter-spacing: 0.8px; padding: 8px 0 2px;\n'
'                border-top: 1px solid #21262d; margin-top: 4px; }\n'
'.round-header:first-child { border-top: none; margin-top: 0; }\n'
'.message { display: flex; gap: 12px; }\n'
'.avatar { width: 36px; height: 36px; border-radius: 50%; display: flex;\n'
'          align-items: center; justify-content: center; font-weight: 700;\n'
'          font-size: 13px; flex-shrink: 0; margin-top: 2px; }\n'
'.bubble { background: #0d1117; border: 1px solid #21262d; border-radius: 10px;\n'
'          padding: 12px 16px; flex: 1; min-width: 0; }\n'
'.name { font-size: 12px; font-weight: 600; margin-bottom: 6px; }\n'
'.responding-to { font-size: 11px; color: #7d8590; margin-bottom: 8px;\n'
'                 padding: 4px 8px; background: #161b22; border-radius: 4px;\n'
'                 border-left: 2px solid #30363d; }\n'
'.md { font-size: 13px; line-height: 1.75; }\n'
'.md p { margin-bottom: 8px; }\n'
'.md p:last-child { margin-bottom: 0; }\n'
'.md h1,.md h2,.md h3 { color: #e6edf3; font-size: 13px; font-weight: 600;\n'
'                        margin: 10px 0 4px; }\n'
'.md ul,.md ol { padding-left: 20px; margin-bottom: 8px; }\n'
'.md li { margin-bottom: 3px; }\n'
'.md code { background: #161b22; padding: 1px 5px; border-radius: 3px;\n'
'           font-family: monospace; font-size: 12px; color: #79c0ff; }\n'
'.md pre { background: #161b22; border: 1px solid #30363d; border-radius: 6px;\n'
'          padding: 10px 14px; overflow-x: auto; margin: 8px 0; }\n'
'.md pre code { background: none; padding: 0; color: #e6edf3; font-size: 12px; }\n'
'.md strong { color: #e6edf3; font-weight: 600; }\n'
'.md em { color: #a5d6ff; }\n'
'.md blockquote { border-left: 3px solid #30363d; padding-left: 12px; color: #8b949e; margin: 8px 0; }\n'
'.md table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 12px; }\n'
'.md th,.md td { border: 1px solid #30363d; padding: 5px 10px; }\n'
'.md th { background: #161b22; }\n'
'.md hr { border: none; border-top: 1px solid #30363d; margin: 10px 0; }\n'
'.verdict-block { background: #161b22; border-top: 1px solid rgba(240,136,62,0.3);\n'
'                 padding: 14px 20px; }\n'
'.verdict-label { font-size: 11px; color: #f0883e; text-transform: uppercase;\n'
'                 letter-spacing: 0.5px; margin-bottom: 8px; }\n'
'.context-file { font-size: 11px; color: #484f58; font-family: monospace; margin-top: 4px; }\n'
'</style>\n'
'</head>\n'
'<body>\n'
'<div class="board-header">\n'
'  <div>\n'
'    <div class="board-title">AI 多模型討論版</div>\n'
'    <div class="board-subtitle">Gemini · Codex · Copilot · Claude</div>\n'
'  </div>\n'
'</div>\n'
'<div class="board-body" id="board">\n'
'<!-- THREADS -->\n'
'</div>\n'
'<script>\n'
'document.querySelectorAll(".md").forEach(el => {\n'
'  el.innerHTML = marked.parse(el.textContent);\n'
'});\n'
'</script>\n'
'</body>\n'
'</html>'
)

def build_thread_html(question: str, context_file: str,
                      conversation: list, claude_verdict: str, cfg: dict) -> str:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    styles = {
        "gemini":  ("G", "#58a6ff", "#1a3a5c", "#1f6feb"),
        "codex":   ("X", "#3fb950", "#1a2f1a", "#2ea043"),
        "copilot": ("P", "#a371f7", "#2d1b69", "#6e40c9"),
        "claude":  ("C", "#f0883e", "#3d1f00", "#d4720b"),
    }
    codex_label = cfg.get('codex_model','') or 'default'
    model_info = (
        f"Gemini: {cfg.get('gemini_model','default') or 'default'} | "
        f"Codex: {codex_label} | "
        f"Copilot: {cfg.get('copilot_model','default')}"
    )
    cf_line = f'<div class="context-file">File: {context_file}</div>' if context_file else ""

    bubbles = ""
    current_round = 0
    for i, entry in enumerate(conversation):
        speaker, rnd, text = (entry if len(entry) == 3 else (entry[0], 1, entry[1]))
        s = styles.get(speaker, ("?", "#aaa", "#222", "#555"))
        abbr, color, bg, border = s
        if rnd != current_round:
            current_round = rnd
            label = f"第 {rnd} 輪" if rnd == 1 else f"第 {rnd} 輪（自動延伸）"
            bubbles += f'<div class="round-header">{label}</div>\n'
        prev = '<div class="responding-to">回應上一輪討論...</div>' if rnd > 1 else (
            f'<div class="responding-to">回應 {conversation[i-1][0].title()} 的分析...</div>'
            if i > 0 and rnd == 1 else ""
        )
        bubbles += f"""<div class="message">
  <div class="avatar" style="background:{bg};color:{color};border:2px solid {border}">{abbr}</div>
  <div class="bubble">
    <div class="name" style="color:{color}">{speaker.title()}</div>
    {prev}
    <div class="md">{text}</div>
  </div>
</div>
"""

    verdict_html = ""
    if claude_verdict and claude_verdict != "（未填入仲裁結論）":
        verdict_html = f"""<div class="verdict-block">
  <div class="verdict-label">Claude 仲裁結論</div>
  <div class="md">{claude_verdict}</div>
</div>"""

    return f"""<div class="thread">
  <div class="thread-header">
    <div class="thread-q">{question}</div>
    <div class="thread-meta">{ts}</div>
  </div>
  <div class="thread-models">{model_info}{cf_line}</div>
  <div class="thread-body">
{bubbles}  </div>
{verdict_html}
</div>
"""

def write_discussion(out_path: str, question: str, context_file: str,
                     conversation: list, claude_verdict: str, cfg: dict):
    thread = build_thread_html(question, context_file, conversation, claude_verdict, cfg)
    html = (
        BOARD_SHELL
        .replace("AI 多模型討論版", question[:60])
        .replace("<!-- THREADS -->", thread)
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

def append_to_board(board_path: str, question: str, context_file: str,
                    conversation: list, claude_verdict: str, cfg: dict):
    thread_html = build_thread_html(question, context_file, conversation, claude_verdict, cfg)

    if not os.path.exists(board_path):
        # 第一次：建立完整 HTML
        html = BOARD_SHELL.replace("<!-- THREADS -->", thread_html)
        with open(board_path, "w", encoding="utf-8") as f:
            f.write(html)
    else:
        # 之後：把新 thread 插在 <!-- THREADS --> 前（最新在最上面）
        with open(board_path, "r", encoding="utf-8") as f:
            content = f.read()
        # 找插入點：在舊的第一個 <div class="thread"> 前面插入
        marker = '<div class="thread">'
        if marker in content:
            content = content.replace(marker, thread_html + marker, 1)
        else:
            # 退路：插在 board div 後面
            content = content.replace('<div class="board-body" id="board">\n',
                                      f'<div class="board-body" id="board">\n{thread_html}')
        with open(board_path, "w", encoding="utf-8") as f:
            f.write(content)

def open_browser(path: str):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", path])
    else:
        subprocess.run(["xdg-open", path])

# ── 主流程 ─────────────────────────────────────────────────
def main():
    cfg = load_config()

    if len(sys.argv) < 2:
        print("用法: python -X utf8 run.py \"你的問題\" [檔案路徑]")
        print(f"\n目前設定 (config.json):")
        print(f"  gemini_model    : {cfg['gemini_model']}")
        print(f"  codex_model     : {cfg['codex_model']}")
        print(f"  claude_model    : {cfg['claude_model']}")
        print(f"  copilot_model   : {cfg['copilot_model']}")
        print(f"  max_words/round : {cfg['max_words_per_round']}")
        print(f"  participants    : {cfg['participants']}")
        sys.exit(1)

    question = sys.argv[1]
    file_path = sys.argv[2] if len(sys.argv) > 2 else None
    max_words = cfg.get("max_words_per_round", 300)
    identity_probe = bool(re.search(
        r"(自我介紹|你是哪個\s*AI|請問你是|你叫什麼|what are you|who are you)",
        question,
        re.IGNORECASE
    ))

    # 讀取檔案 context
    file_content = ""
    if file_path and os.path.exists(file_path):
        with open(file_path, encoding="utf-8", errors="replace") as f:
            file_content = f.read()
        p("dim", f"載入：{file_path}")

    context_block = ""
    if file_content:
        context_block = f"\n\n[程式碼]\n```\n{file_content}\n```"

    participants = cfg.get("participants", ["gemini", "codex", "claude", "copilot"])
    max_extra_rounds = cfg.get("max_extra_rounds", 2)  # 最多額外幾輪
    if identity_probe:
        max_extra_rounds = 0
    conversation = []  # [(speaker, round_num, text), ...]

    # ── 偵測是否有未解決疑問 ──────────────────────────────────
    QUESTION_PATTERNS = re.compile(
        r"(不確定|不清楚|需要更多|待確認|不知道|尚未|無法確認|"
        r"perhaps|unclear|not sure|uncertain|need more|unknown|"
        r"？{1,}|\?{1,})",
        re.IGNORECASE
    )

    def has_open_questions(text: str) -> bool:
        # 排除自問自答型（問號後面同一段就有答案）
        matches = QUESTION_PATTERNS.findall(text)
        return len(matches) >= 2  # 至少兩個疑問訊號才觸發

    def build_prompt(speaker_idx: int, round_num: int) -> str:
        speaker = participants[speaker_idx]
        identity = participant_identity(speaker, cfg)
        identity_answer = participant_identity_answer(speaker, cfg)
        prior = ""
        if conversation:
            prior_parts = "\n\n".join(
                f"--- {s.title()}（第{r}輪）說 ---\n{t}\n---"
                for s, r, t in conversation
            )
            if round_num == 1:
                prior = (
                    f"\n\n前面的工程師討論如下：\n{prior_parts}\n\n"
                    f"請針對上面的討論，指出你同意哪些點、不同意哪些點，並補充你的觀點。"
                )
            else:
                # 額外輪：針對疑問深入討論
                open_qs = [
                    f"- {s.title()}: {t[-200:]}"
                    for s, r, t in conversation
                    if r == round_num - 1 and has_open_questions(t)
                ]
                open_qs_str = "\n".join(open_qs) if open_qs else "（見上方討論）"
                prior = (
                    f"\n\n完整討論記錄：\n{prior_parts}\n\n"
                    f"以下是前一輪尚未解決的疑問：\n{open_qs_str}\n\n"
                    f"請針對這些疑問提出你的看法，或補充新的發現。"
                )
        if identity_probe:
            return (
                f"CLI 和模型設定：{identity}\n\n"
                f"使用者問題：{question}{context_block}\n\n"
                f"Output exactly this sentence and nothing else: {identity_answer}"
            )
        return (
            f"你是一個資深工程師。請分析以下程式問題：\n\n"
            f"{question}{context_block}{prior}\n\n"
            f"請給出：\n"
            f"1. 問題診斷\n2. 解決方案\n3. 最不確定的地方\n\n"
            f"回答請控制在 {max_words} 字以內。"
        )

    def call_speaker(speaker: str, prompt: str) -> str:
        if speaker == "gemini":
            return call_gemini(prompt, cfg)
        elif speaker == "codex":
            return call_codex(prompt, cfg)
        elif speaker == "claude":
            return call_claude(prompt, cfg)
        elif speaker == "copilot":
            return call_copilot(prompt, cfg)
        return ""

    # ── 第 1 輪：所有 participants 依序發言 ──────────────────
    p("orange", f"\n=== 第 1 輪 ===")
    for speaker in participants:
        prompt = build_prompt(participants.index(speaker), 1)
        resp = call_speaker(speaker, prompt)
        if not resp:
            p("dim", f"  {speaker} 跳過")
            continue
        conversation.append((speaker, 1, resp))
        preview = resp[:120].replace("\n", " ")
        p("dim", f"  → {preview}...")

    # ── 額外輪：有疑問就繼續 ─────────────────────────────────
    for extra_round in range(2, max_extra_rounds + 2):
        # 檢查上一輪是否有任何 AI 提出疑問
        last_round_texts = [t for _, r, t in conversation if r == extra_round - 1]
        if not any(has_open_questions(t) for t in last_round_texts):
            p("dim", f"\n  （無未解疑問，討論收斂，共 {extra_round - 1} 輪）")
            break

        p("orange", f"\n=== 第 {extra_round} 輪（自動延伸）===")
        for speaker in participants:
            prompt = build_prompt(participants.index(speaker), extra_round)
            resp = call_speaker(speaker, prompt)
            if not resp:
                continue
            conversation.append((speaker, extra_round, resp))
            preview = resp[:120].replace("\n", " ")
            p("dim", f"  → {preview}...")

    # 顯示完整對話記錄供 Claude 仲裁
    p("orange", "\n\n══════════════════════════════════════")
    p("orange", "完整對話記錄（Claude 仲裁用）：")
    p("orange", "══════════════════════════════════════")
    print(f"\n問題：{question}")
    cur_r = 0
    for entry in conversation:
        if len(entry) == 3:
            speaker, rnd, text = entry
        else:
            speaker, text = entry
            rnd = 1
        if rnd != cur_r:
            cur_r = rnd
            print(f"\n--- 第 {rnd} 輪 ---")
        print(f"\n[{speaker.title()}]\n{text}")
    p("orange", "\n══════════════════════════════════════")
    print("\nClaude 請在此輸入仲裁結論（輸入完按 END 結束）：")

    verdict_lines = []
    try:
        while True:
            line = input()
            if line.strip() == "END":
                break
            verdict_lines.append(line)
    except EOFError:
        pass
    claude_verdict = "\n".join(verdict_lines) if verdict_lines else "（未填入仲裁結論）"

    # ── 每個問題獨立 HTML ─────────────────────────────────────
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    # 用問題前20字作為檔名（移除非法字元）
    safe_q = re.sub(r'[\\/:*?"<>|]', '', question[:20]).strip()
    out_path = os.path.join(SKILL_DIR, "discussions", f"{ts_str}_{safe_q}.html")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    write_discussion(out_path, question, file_path, conversation, claude_verdict, cfg)

    p("green", f"\n已生成：{out_path}")
    open_browser(out_path)
    p("green", "已在瀏覽器開啟")

if __name__ == "__main__":
    main()
