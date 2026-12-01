"""Convert raw-format analysis.json files to direct readable format.

Raw format: {"raw": "{\"基本信息\": {...}, ...}"}  (content stored as an escaped
JSON string under the `raw` key).

Direct format: {"基本信息": {...}, ...}

Some raw strings are truncated (the generation was cut off), so this script
repairs the truncated JSON by closing open strings/brackets before parsing.
"""
import json
import glob
import os

PAPER_DIR = "paper"


def repair_truncated_json(text):
    """Best-effort repair of a JSON string that was cut off at the end."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Walk the string tracking string state and open brackets.
    stack = []
    in_str = False
    escape = False
    for ch in text:
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch in "{[":
                stack.append(ch)
            elif ch in "}]":
                if stack:
                    stack.pop()

    # Close a half-written string.
    if in_str:
        text += '"'

    # Drop a trailing comma / colon left dangling by the cut.
    text = text.rstrip()
    while text and text[-1] in ",:":
        text = text[:-1].rstrip()

    # Close remaining open brackets in reverse order.
    for open_ch in reversed(stack):
        text += "}" if open_ch == "{" else "]"

    return json.loads(text)


def convert_file(path):
    """Convert a single analysis.json. Returns (status, message)."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict) or "raw" not in data:
        return "skip", "already direct"

    raw = data["raw"]
    if not isinstance(raw, str):
        return "skip", "raw is not a string"

    try:
        parsed = repair_truncated_json(raw)
    except json.JSONDecodeError as e:
        return "fail", str(e)

    if not isinstance(parsed, dict):
        return "fail", f"repaired to {type(parsed).__name__}, not dict"

    with open(path, "w", encoding="utf-8") as f:
        json.dump(parsed, f, ensure_ascii=False, indent=2)
        f.write("\n")

    return "converted", f"{len(parsed)} sections"


def func():
    files = sorted(glob.glob(os.path.join(PAPER_DIR, "**", "analysis.json"), recursive=True))
    converted = 0
    skipped = 0
    failed = 0
    for path in files:
        try:
            status, msg = convert_file(path)
        except Exception as e:
            status, msg = "fail", str(e)
        if status == "converted":
            converted += 1
            print(f"[{status}] {path} -> {msg}")
        elif status == "skip":
            skipped += 1
        else:
            failed += 1
            print(f"[{status}] {path} -> {msg}")
    print(f"\nDone. converted={converted}, skipped={skipped}, failed={failed}")


if __name__ == "__main__":
    func()
