#!/usr/bin/env python3
"""
multi-ai-debug 設定工具
用法:
  python config_set.py                        # 顯示目前設定
  python config_set.py <key> <value>          # 修改單一設定
  python config_set.py participants gemini codex copilot  # 修改順序

可設定的 key:
  gemini_model    gemini-3-flash-preview | gemini-3-pro-preview | gemini-2.5-flash
  copilot_model   claude-sonnet-4.5 | claude-haiku-4.5 | claude-opus-4.5 |
                  gpt-5 | gpt-5-mini | gpt-5.2 | gpt-5.2-codex | gemini-3-pro-preview
  codex_model     o3 | o4-mini | gpt-4.1 | (空白=預設)
  max_words       數字，每輪回答字數上限
  participants    AI 順序，可用: gemini codex copilot
"""

import sys
import json
import os

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SKILL_DIR, "config.json")

VALID = {
    "gemini_model": ["", "gemini-2.0-flash", "gemini-2.5-flash", "gemini-3-flash-preview", "gemini-3-pro-preview"],
    "copilot_model": ["claude-sonnet-4.6", "claude-sonnet-4.5", "claude-haiku-4.5",
                      "claude-opus-4.5", "claude-opus-4.7", "claude-sonnet-4",
                      "gpt-5", "gpt-5-mini", "gpt-5.2", "gpt-5.4",
                      "gpt-5.2-codex", "gpt-5.1", "gpt-4.1",
                      "gemini-3-pro-preview", "gemini-3.1-pro"],
    "codex_model": ["gpt-5.5 high", "gpt-5.5 medium", "gpt-5.5 low",
                    "o3", "o4-mini", "gpt-4.1", ""],
    "participants": ["gemini", "codex", "copilot"],
}

COMMENTS = {
    "gemini_model": "gemini-3-flash-preview | gemini-3-pro-preview | gemini-2.5-flash",
    "copilot_model": "claude-sonnet-4.5 | claude-haiku-4.5 | claude-opus-4.5 | gpt-5 | gpt-5-mini | gpt-5.2 | gemini-3-pro-preview",
    "codex_model": "gpt-5.5 high | gpt-5.5 medium | gpt-5.5 low | o3 | o4-mini | gpt-4.1 | (空白=預設)",
}

def load():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}

def save(cfg):
    # 只保留非 _comment 的 key，再重新加入 comment
    clean = {k: v for k, v in cfg.items() if not k.startswith("_comment")}
    output = {}
    for key, val in clean.items():
        if key in COMMENTS:
            output[f"_comment_{key}"] = COMMENTS[key]
        output[key] = val
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

def show(cfg):
    print("\n目前設定：\n")
    keys = ["gemini_model", "copilot_model", "codex_model", "max_words_per_round", "participants"]
    labels = {
        "gemini_model":      "Gemini 模型  ",
        "copilot_model":     "Copilot 模型 ",
        "codex_model":       "Codex 模型   ",
        "max_words_per_round": "每輪字數上限",
        "participants":      "AI 討論順序  ",
    }
    for key in keys:
        val = cfg.get(key, "(未設定)")
        if key == "codex_model" and val == "":
            val = "(預設)"
        if isinstance(val, list):
            val = " → ".join(val)
        print(f"  {labels[key]} : {val}")

    print("\n可選模型：")
    for key, choices in VALID.items():
        if key == "participants":
            continue
        label = labels.get(key, key)
        choices_str = " | ".join(c if c else "(空白=預設)" for c in choices)
        print(f"  {label} : {choices_str}")

    print("\n改法範例：")
    print("  python config_set.py copilot_model gpt-5")
    print("  python config_set.py gemini_model gemini-3-pro-preview")
    print("  python config_set.py codex_model o3")
    print("  python config_set.py max_words 500")
    print("  python config_set.py participants gemini copilot  (只用兩個AI)")
    print("  python config_set.py max_rounds 3               (最多額外幾輪，預設2)")
    print()

def main():
    cfg = load()

    if len(sys.argv) < 2:
        show(cfg)
        return

    key = sys.argv[1]
    args = sys.argv[2:]

    # 別名
    if key == "max_words":
        key = "max_words_per_round"

    if key == "participants":
        allowed = set(VALID["participants"])
        chosen = [a for a in args if a in allowed]
        unknown = [a for a in args if a not in allowed]
        if unknown:
            print(f"不認識的 AI: {unknown}，可用: {VALID['participants']}")
            sys.exit(1)
        if not chosen:
            print(f"至少要選一個 AI，可用: {VALID['participants']}")
            sys.exit(1)
        cfg["participants"] = chosen
        save(cfg)
        print(f"✓ participants = {' → '.join(chosen)}")
        return

    if key in ("max_rounds", "max_extra_rounds"):
        key = "max_extra_rounds"
        if not args or not args[0].isdigit():
            print("max_rounds 需要填數字，例如: python config_set.py max_rounds 3")
            sys.exit(1)
        cfg["max_extra_rounds"] = int(args[0])
        save(cfg)
        print(f"OK max_extra_rounds = {args[0]}")
        return

    if key == "max_words_per_round":
        if not args or not args[0].isdigit():
            print("max_words 需要填數字，例如: python config_set.py max_words 500")
            sys.exit(1)
        cfg["max_words_per_round"] = int(args[0])
        save(cfg)
        print(f"✓ max_words_per_round = {args[0]}")
        return

    if key not in VALID:
        print(f"不認識的設定: {key}")
        print(f"可用的 key: {list(VALID.keys()) + ['max_words']}")
        sys.exit(1)

    if not args:
        print(f"請提供值，例如: python config_set.py {key} {VALID[key][0]}")
        sys.exit(1)

    value = args[0]
    if VALID[key] and value not in VALID[key]:
        print(f"不支援的值: {value}")
        print(f"  {key} 可選: {' | '.join(c if c else '(空白)' for c in VALID[key])}")
        sys.exit(1)

    cfg[key] = value
    save(cfg)
    label = "(預設)" if value == "" else value
    print(f"✓ {key} = {label}")

if __name__ == "__main__":
    main()
