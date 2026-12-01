import json
import os
import queue
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory


BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"
DEFAULT_MARKDOWN = Path(r"D:\Desktop\秋招目录\投递记录.md")
STAGES = ["待投", "已投", "测评", "AI面", "笔试", "面试", "Offer", "已挂"]
TRACKER_PATTERN = re.compile(r"<!--\s*job-tracker\s+(.*?)\s*-->", re.DOTALL)
HEADING_PATTERN = re.compile(r"^###\s*(.+?)\s*$")
LINK_PATTERN = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")

app = Flask(__name__, static_folder=str(BASE_DIR / "frontend" / "dist"), static_url_path="/")
file_lock = threading.RLock()
subscribers = set()


def load_config():
    config = {}
    if CONFIG_PATH.exists():
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            config = {}
    path = Path(config.get("markdown_path") or DEFAULT_MARKDOWN)
    config["markdown_path"] = str(path)
    config["exists"] = path.exists()
    config["stages"] = STAGES
    return config


def save_config(markdown_path):
    config = {"markdown_path": str(Path(markdown_path))}
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return load_config()


def notify_change():
    for event_queue in list(subscribers):
        try:
            event_queue.put_nowait("changed")
        except queue.Full:
            pass


def infer_status(text):
    value = text.lower()
    if "~~" in text:
        return "已挂"
    if "offer" in value:
        return "Offer"
    if "ai面" in text or "ai 面" in text:
        return "AI面"
    if "测评" in text:
        return "测评"
    if "笔试" in text:
        return "笔试"
    if "面" in text:
        return "面试"
    if "已投" in text or "投完" in text or "投递" in text:
        return "已投"
    return "待投"


def clean_company(value):
    value = re.sub(r"~~+", "", value).strip()
    return value or "未命名公司"


def stable_id(path, company, position, url, occurrence):
    identity = f"{Path(path).resolve()}|{company}|{position}|{url}|{occurrence}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, identity))


def parse_markdown(path):
    markdown_path = Path(path)
    if not markdown_path.exists():
        return []

    text = markdown_path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    applications = []
    identity_counts = {}
    heading_indexes = [index for index, line in enumerate(lines) if HEADING_PATTERN.match(line)]

    for heading_index in heading_indexes:
        next_index = next((index for index in heading_indexes if index > heading_index), len(lines))
        heading_match = HEADING_PATTERN.match(lines[heading_index])
        heading = heading_match.group(1)
        block = "\n".join(lines[heading_index:next_index])
        tracker_match = TRACKER_PATTERN.search(block)
        link_match = LINK_PATTERN.search(heading)
        bracket_match = re.search(r"\[([^\]]+)\]", heading)

        item = {
            "id": "",
            "company": clean_company(heading),
            "position": "",
            "status": "待投",
            "apply_date": "",
            "url": "",
            "notes": "",
            "deadline": "",
            "completed": False,
            "order": str(len(applications) + 1),
        }

        if link_match:
            title = link_match.group(1)
            if "/" in title:
                company, position = title.split("/", 1)
                item["company"] = clean_company(company)
                item["position"] = position.strip()
            else:
                item["company"] = clean_company(title)
            url = link_match.group(2).strip()
            item["url"] = url if url.startswith(("http://", "https://")) else ""
            item["status"] = "已投"
        elif bracket_match:
            item["company"] = clean_company(bracket_match.group(1))

        raw_title = link_match.group(1) if link_match else bracket_match.group(1) if bracket_match else heading
        if not re.sub(r"[\[\]\d.]", "", raw_title).strip():
            continue

        suffix = LINK_PATTERN.sub("", heading).strip()
        if not link_match:
            suffix = re.sub(r"\[[^\]]*\]", "", suffix, count=1).strip()
        suffix = re.sub(r"^[\d.]+\s*", "", suffix).strip()
        heading_status = None
        if suffix:
            if "/" in suffix and not tracker_match:
                company, position = suffix.split("/", 1)
                item["company"] = clean_company(company)
                item["position"] = position.strip()
            heading_status = infer_status(suffix)
            item["status"] = heading_status

        if not item["company"] or item["company"] == "未命名公司":
            continue

        if tracker_match:
            try:
                stored = json.loads(tracker_match.group(1))
                item["id"] = str(stored.get("id") or item["id"])
                for key in ["company", "position", "url"]:
                    if not item[key]:
                        item[key] = str(stored.get(key, "") or "")
                item["apply_date"] = str(stored.get("apply_date", "") or "")
                item["deadline"] = str(stored.get("deadline", "") or "")
                item["completed"] = stored.get("completed") is True
                if heading_status is None:
                    item["status"] = str(stored.get("status", "待投") or "待投")
            except json.JSONDecodeError:
                pass
        else:
            identity = f"{item['company']}|{item['position']}|{item['url']}"
            identity_counts[identity] = identity_counts.get(identity, 0) + 1
            item["id"] = stable_id(
                markdown_path, item["company"], item["position"], item["url"], identity_counts[identity]
            )

        body_text = TRACKER_PATTERN.sub("", block).strip()
        body_text = re.sub(r"^###.*$", "", body_text, flags=re.MULTILINE).strip()
        if body_text:
            item["notes"] = body_text
        elif tracker_match:
            try:
                item["notes"] = str(json.loads(tracker_match.group(1)).get("notes", "") or "")
            except json.JSONDecodeError:
                pass

        item["status"] = item["status"] if item["status"] in STAGES else infer_status(item["status"])
        item["block_start"] = heading_index
        item["block_end"] = next_index
        applications.append(item)

    return applications


def public_application(item):
    return {
        key: item.get(key, "" if key != "completed" else False)
        for key in ["id", "company", "position", "status", "apply_date", "url", "notes", "deadline", "completed"]
    }


def render_application(item, body_lines):
    title = item["company"] + (f" / {item['position']}" if item["position"] else "")
    heading = f"### [{title}]({item['url']})" if item["url"] else f"### [{title}]"
    metadata = {
        key: item.get(key, "")
        for key in ["id", "company", "position", "status", "apply_date", "url", "notes", "deadline", "completed"]
    }
    lines = [heading, "", f"<!-- job-tracker {json.dumps(metadata, ensure_ascii=False)} -->"]
    if item.get("notes") and not body_lines:
        lines.extend(["", item["notes"]])
    if body_lines:
        lines.extend(["", *body_lines])
    return lines


def normalize_application(data, item=None):
    source = item or {}
    return {
        "id": str(data.get("id") or source.get("id") or uuid.uuid4()),
        "company": str(data.get("company") or source.get("company") or "").strip(),
        "position": str(data.get("position") or source.get("position") or "").strip(),
        "status": data.get("status", source.get("status", "待投")),
        "apply_date": str(data.get("apply_date") or source.get("apply_date") or "").strip(),
        "url": str(data.get("url") or source.get("url") or "").strip(),
        "notes": str(data.get("notes") or source.get("notes") or "").strip(),
        "deadline": str(data.get("deadline") or source.get("deadline") or "").strip(),
        "completed": bool(data.get("completed", source.get("completed", False))),
    }


def write_application(markdown_path, application_id, data):
    markdown_path = Path(markdown_path)
    with file_lock:
        applications = parse_markdown(markdown_path)
        target = next((item for item in applications if item["id"] == application_id), None)
        if not target:
            return None
        updated = normalize_application(data, target)
        updated["id"] = application_id
        if updated["status"] not in STAGES:
            return None

        lines = markdown_path.read_text(encoding="utf-8-sig").splitlines() if markdown_path.exists() else []
        replacement = render_application(updated, [])
        lines[target["block_start"]:target["block_end"]] = replacement
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    notify_change()
    return updated


def append_application(markdown_path, data):
    item = normalize_application(data)
    if not item["company"]:
        raise ValueError("公司名称不能为空")
    if item["status"] not in STAGES:
        raise ValueError("无效状态")
    markdown_path = Path(markdown_path)
    with file_lock:
        existing = markdown_path.read_text(encoding="utf-8-sig") if markdown_path.exists() else ""
        lines = existing.splitlines() if existing else []
        if lines:
            lines.extend(["", ""])
        lines.extend(render_application(item, []))
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    notify_change()
    return item


def delete_application(markdown_path, application_id):
    markdown_path = Path(markdown_path)
    with file_lock:
        applications = parse_markdown(markdown_path)
        target = next((item for item in applications if item["id"] == application_id), None)
        if not target:
            return False
        lines = markdown_path.read_text(encoding="utf-8-sig").splitlines()
        del lines[target["block_start"]:target["block_end"]]
        markdown_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    notify_change()
    return True


def markdown_watcher():
    last_signature = None
    while True:
        path = Path(load_config()["markdown_path"])
        try:
            signature = (str(path), path.stat().st_mtime_ns, path.stat().st_size)
        except OSError:
            signature = (str(path), None, None)
        if last_signature is not None and signature != last_signature:
            notify_change()
        last_signature = signature
        time.sleep(1)


threading.Thread(target=markdown_watcher, daemon=True).start()


@app.get("/api/config")
def get_config():
    return jsonify(load_config())


@app.post("/api/config")
def update_config():
    data = request.get_json(silent=True) or {}
    path = str(data.get("markdown_path", "")).strip().strip('"')
    if not path:
        return jsonify({"error": "请填写 Markdown 路径"}), 400
    markdown_path = Path(path)
    if not markdown_path.exists():
        return jsonify({"error": "文件不存在"}), 400
    return jsonify(save_config(markdown_path))


@app.get("/api/applications")
def list_applications():
    items = [public_application(item) for item in parse_markdown(load_config()["markdown_path"])]
    return jsonify(items)


@app.post("/api/applications")
def create_application():
    data = request.get_json(silent=True) or {}
    try:
        item = append_application(load_config()["markdown_path"], data)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    return jsonify(public_application(item)), 201


@app.put("/api/applications/<application_id>")
def update_application(application_id):
    data = request.get_json(silent=True) or {}
    item = write_application(load_config()["markdown_path"], application_id, data)
    if not item:
        return jsonify({"error": "记录不存在或状态无效"}), 404
    return jsonify(item)


@app.delete("/api/applications/<application_id>")
def remove_application(application_id):
    if not delete_application(load_config()["markdown_path"], application_id):
        return jsonify({"error": "记录不存在"}), 404
    return jsonify({"ok": True})


@app.post("/api/select-markdown")
def select_markdown():
    current_path = Path(load_config()["markdown_path"])
    initial_dir = current_path.parent if current_path.exists() else Path.home() / "Desktop"
    environment = os.environ.copy()
    environment["JOB_TRACKER_INITIAL_DIR"] = str(initial_dir)
    script = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.ShowInTaskbar = $false
$owner.StartPosition = 'Manual'
$owner.Location = New-Object System.Drawing.Point(-32000, -32000)
$dialog = New-Object System.Windows.Forms.OpenFileDialog
$dialog.Title = '选择投递记录 Markdown'
$dialog.Filter = 'Markdown (*.md)|*.md|所有文件 (*.*)|*.*'
$dialog.InitialDirectory = $env:JOB_TRACKER_INITIAL_DIR
$dialog.RestoreDirectory = $true
$result = $dialog.ShowDialog($owner)
$owner.Dispose()
if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
    [Console]::Out.Write($dialog.FileName)
}
'''
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-STA", "-Command", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env=environment,
    )
    if result.returncode != 0:
        return jsonify({"error": result.stderr.strip() or "无法打开文件选择窗口"}), 500
    path = result.stdout.strip()
    if not path:
        return jsonify({"cancelled": True})
    return jsonify(save_config(path))


@app.get("/api/events")
def events():
    event_queue = queue.Queue(maxsize=10)
    subscribers.add(event_queue)

    def stream():
        try:
            yield "retry: 2000\n\n"
            while True:
                try:
                    event_queue.get(timeout=15)
                    yield "event: markdown-changed\ndata: {}\n\n"
                except queue.Empty:
                    yield ": ping\n\n"
        finally:
            subscribers.discard(event_queue)

    return Response(stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=6174, debug=False, threaded=True)
