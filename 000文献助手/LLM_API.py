
"""
运行代码的时候前18个paper可能有截短，记得检查一下
"""
"""
LLM论文分析脚本
==============
扫描 paper/ 目录下所有论文，读取 info.md(标题+摘要) 和 paper.md(正文)，
调用大模型API进行结构化分析，结果保存为 analysis.json。

全工程 LLM 统一调度：配置集中在 llm_config.json（服务商/地址/模型/密钥），
环境变量 LLM_API_KEY / LLM_API_BASE / LLM_MODEL / LLM_PROVIDER 仍可临时覆盖。

支持任意 OpenAI 兼容服务商（DeepSeek / 火山方舟 / Moonshot / 通义 / OpenAI 等）：
    - LLM_PROVIDER   服务商预设名（deepseek/ark/moonshot/qwen/openai/custom）
    - LLM_API_BASE   自定义 API 地址（优先级高于预设，如火山方舟 https://ark.cn-beijing.volces.com/api/v3）
    - LLM_MODEL      模型名（火山方舟填接入点 ID ep-xxx 或模型名）
    - LLM_API_KEY    对应服务商的 API Key
"""

import os
import json
import re
import time
import requests

# ============================
# API 配置
# ============================

# ============================
# 全工程 LLM 统一调度（llm_config.json）
# 服务商 / 地址 / 模型 / 密钥集中配置在 llm_config.json；
# 环境变量 LLM_PROVIDER / LLM_API_BASE / LLM_MODEL / LLM_API_KEY 可临时覆盖。
# 历史实验备注：方舟 key <REDACTED>；方舟 coding 接口地址
#   https://ark.cn-beijing.volces.com/api/coding/v3
# ============================
import llm_config  # noqa: E402

_cfg = llm_config.resolve(task="paper_analysis")
default_API = _cfg["api_key"]  # 向后兼容保留
API_BASE = _cfg["base_url"]    # 向后兼容保留
MODEL = _cfg["model"]          # 向后兼容保留

def resolve_llm_config(base_url="", model=""):
    """向后兼容包装：走全工程统一调度 llm_config.resolve。"""
    cfg = llm_config.resolve(
        task="paper_analysis",
        base_url=base_url or None,
        model=model or None,
    )
    return cfg["base_url"], cfg["model"]

# ============================
# 路径配置
# ============================

PAPER_ROOT = "paper"
OUTPUT_FILE = "analysis.json"

# ============================
# Prompt
# ============================

SYSTEM_PROMPT = """
你是一名资深AI科研助手和论文分析专家，擅长阅读计算机科学、人工智能、机器学习、通信系统等领域的学术论文。

你的任务不是简单总结论文，而是深入理解论文的研究问题、技术方法、模型结构、数学公式和实验结果，并提取适合科研人员阅读和检索的结构化信息。

请：
1. 仔细阅读论文标题、摘要和正文；
2. 分析论文核心思想，而不是复述原文；
3. 重点关注创新方法、关键技术模块、实验验证和不足；
4. 如果论文信息不足，不要编造。
"""

USER_PROMPT = """
请深度分析以下论文，并输出JSON格式结果。

## 标题

{title}

## 摘要

{abstract}

## 正文

{body}


请严格按照以下JSON格式输出：

{{
    "基本信息": {{
        "标题": "",
        "研究方向": "",
        "关键词": []
    }},

    "论文概述": {{
        "一句话总结": "",
        "研究背景": "",
        "核心问题": ""
    }},

    "方法分析": {{
        "整体框架": "",
        "核心方法": "",
        "关键技术模块": [
            {{
                "模块名称": "",
                "作用": "",
                "技术原理": "",
                "创新点": ""
            }}
        ]
    }},

    "理论分析": {{
        "关键公式": [
            {{
                "公式": "",
                "变量解释": "",
                "公式作用": ""
            }}
        ],
        "优化目标": ""
    }},

    "创新点": [
        {{
            "创新": "",
            "详细解释": "",
            "相比已有方法改进": ""
        }}
    ],

    "实验分析": {{
        "数据集": "",
        "实验设置": "",
        "评价指标": "",
        "主要结果": "",
        "实验结论": ""
    }},

    "不足与局限": [
        ""
    ],

    "可迁移思想": [
        ""
    ],

    "复现信息": {{
        "难度": "",
        "需要资源": "",
        "实现步骤": []
    }},

    "科研价值评价": {{
        "技术贡献": "",
        "工程价值": "",
        "未来方向": []
    }}
}}

要求：

1. 只输出JSON，严格遵守JSON文件格式，避免保存的文件出现乱码，不要输出Markdown。
2. 所有字段必须存在，即使论文没有相关内容，也填写"未提及"。
3. 内容必须基于论文正文，不允许编造。
4. 对算法、模型结构、公式进行解释。
5. 重点突出论文真正创新，而不是简单罗列方法名称。
6. 输出语言使用中文。
"""

def parse_info_md(path):
    """从 info.md 中提取标题和摘要"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    title = ""
    abstract = ""

    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        title = m.group(1).strip()

    m = re.search(r"## Abstract\s*\n+(.+?)(?=\n##|\Z)", text, re.DOTALL)
    if m:
        abstract = m.group(1).strip()

    return title, abstract


def read_paper_md(path, max_chars=12000):
    """读取 paper.md，超出则截断首尾保留"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    if len(text) <= max_chars:
        return text

    half = max_chars // 2
    return text[:half] + "\n\n...[中间内容已截断]...\n\n" + text[-half:]


def call_llm(title, abstract, body, API_KEY, base_url=None, model=None):
    """调用 LLM API（base_url/model 缺省时使用模块级配置，保持原有行为）"""
    base_url = (base_url or API_BASE).rstrip("/")
    model = model or MODEL
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT.format(
                title=title, abstract=abstract, body=body
            )},
        ],
        "temperature": 0.3,
        "max_tokens": 8192,
    }

    resp = requests.post(
        f"{base_url}/chat/completions",
        headers=headers,
        json=payload,
        timeout=180,
    )

    if resp.status_code != 200:
        raise RuntimeError(f"API {resp.status_code}: {resp.text[:300]}")

    return resp.json()["choices"][0]["message"]["content"]


def parse_json(text):
    """从 LLM 回复中提取 JSON"""
    text = text.strip().lstrip("﻿")  # 去除空白和 BOM

    # 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 提取 ```json ... ``` 代码块
    m = re.search(r"```(?:json)?\s*\n?(.+?)\n?```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    # 用括号计数找最外层 { ... }
    start = text.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        pass
                    break

    # 尝试修复常见 JSON 语法问题后再解析
    m = re.search(r"\{.+\}", text, re.DOTALL)
    if m:
        candidate = m.group(0)
        # 移除尾部多余逗号（如 "], }"）
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    return {"raw": text}


def scan_papers(root):
    """扫描所有包含 info.md + paper.md 的论文目录"""
    papers = []
    if not os.path.isdir(root):
        return papers
    for dirpath, dirnames, filenames in os.walk(root):
        if "info.md" not in filenames or "paper.md" not in filenames:
            continue
        info = os.path.join(dirpath, "info.md")
        md = os.path.join(dirpath, "paper.md")
        out = os.path.join(dirpath, OUTPUT_FILE)
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        keyword = rel.rsplit("/", 1)[0] if "/" in rel else ""
        name = os.path.basename(dirpath)
        papers.append({
            "keyword": keyword,
            "name": name,
            "dir": dirpath,
            "info": info,
            "md": md,
            "out": out,
        })
    return papers


def clear_analysis(choice):
    if not choice:
        return None
    """逐论文文件夹删除已有的 analysis.json"""
    papers = scan_papers(PAPER_ROOT)
    deleted = 0
    not_found = 0

    for p in papers:
        if os.path.exists(p["out"]):
            os.remove(p["out"])
            print(f"  已删除: {p['keyword']}/{p['name'][:60]}")
            deleted += 1
        else:
            not_found += 1

    print(f"\n删除 {deleted} 个 analysis.json，{not_found} 篇论文无此文件")


def func(API="", base_url="", model=""):
    # 统一走 llm_config.json 调度；显式参数 / 环境变量仍可临时覆盖
    _cfg = llm_config.resolve(
        task="paper_analysis",
        base_url=base_url or None,
        model=model or None,
        api_key=API or None,
    )
    API_KEY = os.environ.get("LLM_API_KEY") or _cfg["api_key"]
    base_url, model = _cfg["base_url"], _cfg["model"]
    print(f"[LLM] provider = {_cfg['provider']}  base_url = {base_url}")
    print(f"[LLM] model    = {model}")
    if not API_KEY or API_KEY == "your-api-key-here":
        print("未找到 LLM API 密钥，请任选其一：")
        print("  1) 在 llm_config.json 的 providers.<服务商>.api_key 中填写")
        print("  2) 设置环境变量 LLM_API_KEY")
        print("  3) 调用 func(API='sk-xxx') 传入")
        return

    papers = scan_papers(PAPER_ROOT)
    print(f"扫描到 {len(papers)} 篇论文\n")

    ok = skip = fail = 0

    for i, p in enumerate(papers):
        tag = f"[{i+1}/{len(papers)}]"
        print(f"{tag} {p['keyword']}/{p['name'][:70]}")

        if os.path.exists(p["out"]):
            print("  → 已有 analysis.json，跳过\n")
            skip += 1
            continue

        try:
            title, abstract = parse_info_md(p["info"])
            if not title:
                print("  ✗ 无法解析标题，跳过\n")
                fail += 1
                continue

            body = read_paper_md(p["md"])
            print(f"  标题: {title[:80]}")
            print(f"  正文: {len(body)} 字符")
            print("  调用 LLM ...")

            raw = call_llm(title, abstract, body, API_KEY, base_url=base_url, model=model)
            analysis = parse_json(raw)

            with open(p["out"], "w", encoding="utf-8") as f:
                json.dump(analysis, f, ensure_ascii=False, indent=2)

            print(f"  ✓ 完成 → {p['out']}\n")
            ok += 1
            time.sleep(1)

        except Exception as e:
            print(f"  ✗ 失败: {e}\n")
            fail += 1

    print(f"{'='*50}")
    print(f"完成: 成功 {ok} | 跳过 {skip} | 失败 {fail}")


if __name__ == "__main__":
    choice = False # 是否删除所有旧json
    clear_analysis(choice) # 逐论文删除之前的analysis.json
    func(API=default_API) # API调用与处理
