"""
LLM最终论文打标
==============
扫描 paper/ 目录下所有论文，读取 rule_filter.json（规则初筛结果）和 analysis.json（深度分析结果），
调用大模型API综合两个结果进行最终科研标签判断，结果保存为 final_label.json。

不读取 paper.md，不重新进行论文全文分析。
"""

import os
import json
import re
import time
import argparse
import requests

# ============================
# API 配置
# ============================

# 全工程 LLM 统一调度：配置集中在 llm_config.json；环境变量仍可临时覆盖
import llm_config  # noqa: E402

_cfg = llm_config.resolve(task="final_label")
default_API = _cfg["api_key"]  # 向后兼容保留
API_BASE = _cfg["base_url"]    # 向后兼容保留
MODEL = _cfg["model"]          # 向后兼容保留

# ============================
# 路径配置
# ============================

PAPER_ROOT = "paper"

# ============================
# Prompt
# ============================

SYSTEM_PROMPT = """你是一名资深AI科研方向分析专家。你的任务是综合"规则初筛结果"和"论文深度分析结果"，对论文进行最终科研标签判断。

你需要输出：
1. 论文所属研究方向（可以是多个）
2. 是否属于AI Infra
3. AI Infra相关度
4. AI Infra具体子方向
5. 论文的重要程度
6. 是否推荐阅读
7. 推荐阅读等级
8. 论文与当前科研方向的匹配原因
9. 最终标签

====================================
AI Infra的判断标准（非常重要）
====================================

"使用AI技术"不等于"AI Infra"。

以下情况通常不属于AI Infra：
- 使用GNN解决无线通信资源分配问题
- 使用Transformer做图像分类
- 研究一个新的神经网络模型结构
- 使用CNN进行目标检测
- 使用扩散模型生成图像
- 使用深度学习做科学计算
- 使用强化学习玩游戏

以下方向通常属于AI Infra：
- LLM训练系统 / LLM推理系统 / LLM Serving
- KV Cache / PagedAttention
- GPU/NPU / AI加速器 / CUDA / Kernel / AI算子
- 模型量化 / 模型压缩 / 模型部署
- 模型并行（Tensor Parallelism / Pipeline Parallelism）
- 分布式训练 / 分布式推理
- AI资源调度 / AI集群 / AI数据中心
- AI存储 / AI网络 / AI计算基础设施

判断的核心不是论文"用了什么AI模型"，而是：
"论文主要解决的问题是不是AI基础设施相关问题"。

====================================
如何综合两种信息
====================================

规则初筛结果提供：
- 关键词层面的初步判断
- 分类信息
- 关键词命中情况

论文深度分析结果提供：
- 研究方向
- 方法
- 创新点
- 实验
- 工程价值
- 科研价值

你必须综合两者，而不能只依据关键词。

特别注意：
- 关键词命中只能作为辅助证据。
- 如果rule_filter认为可能是AI Infra，但analysis显示论文实际上只是使用AI模型解决其他领域问题，应根据论文实际研究内容降低AI Infra相关度。
- 如果rule_filter相关度较低，但analysis明确显示论文核心研究内容属于AI Infra，应允许提高最终相关度。
- analysis的权重高于rule_filter。

====================================
最终标签设计
====================================

最终标签不要只允许"AI Infra"或"非AI Infra"，需要允许多种科研方向。

可选标签包括但不限于：
AI Infra、LLM、AI Agent、机器学习、计算机视觉、自然语言处理、无线通信、网络优化、强化学习、图神经网络、扩散模型、信号处理、量子计算、电子学、材料科学、生物学、其他

如果论文属于AI Infra，最终标签优先使用"AI Infra"。
如果论文不属于AI Infra，根据analysis中的实际研究方向给出最合适的标签。

====================================
评分标准
====================================

AI Infra相关度（0-10分）：
- 0-2：基本无关
- 3-4：弱相关
- 5-6：存在一定关联
- 7-8：高度相关
- 9-10：核心研究内容就是AI Infra

重要程度：低 / 中 / 高
推荐等级：低 / 中 / 高
推荐阅读：true / false"""

USER_PROMPT = """请综合以下两种分析结果，对这篇论文进行最终科研标签判断。

## 规则初筛结果

{rule_filter}

## 论文深度分析结果

{analysis}

请综合以上两种结果进行最终判断。

重点判断：
1. 论文所属研究方向（可以是多个）
2. 是否属于AI Infra
3. AI Infra相关度（0-10分）
4. AI Infra具体子方向（如不属AI Infra则填"不适用"）
5. 论文的重要程度
6. 是否推荐阅读
7. 推荐阅读等级
8. 论文与当前科研方向的匹配原因
9. 最终标签

特别提醒：
- "使用AI技术"不等于"AI Infra"
- 请重点关注论文解决的问题，而不是论文使用了什么模型
- analysis的权重高于rule_filter
- 关键词命中只是辅助证据

只输出合法JSON，不要输出Markdown，不要输出代码块，不要输出任何额外说明。

输出格式：

{{
    "最终标签": "AI Infra",
    "是否属于AI Infra": true,
    "AI Infra相关度": 8.5,
    "AI Infra子方向": "LLM推理优化",
    "研究方向": [
        "AI Infra",
        "LLM推理"
    ],
    "重要程度": "高",
    "推荐阅读": true,
    "推荐等级": "高",
    "匹配原因": "论文核心研究内容是...",
    "最终判断依据": {{
        "规则初筛": "规则层面命中...",
        "论文分析": "论文核心方法和实验均围绕..."
    }}
}}"""


# ============================
# 工具函数
# ============================

def read_json_file(path):
    """读取 JSON 文件"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def unwrap_analysis(data):
    """
    兼容旧版 analysis.json 格式（整个内容被包在 {"raw": "..."} 中）。
    如果是 raw 格式，尝试解析内层 JSON 字符串。
    """
    if "raw" in data and isinstance(data["raw"], str):
        try:
            inner = json.loads(data["raw"])
            return inner
        except (json.JSONDecodeError, TypeError):
            pass
    return data


def parse_json(text):
    """从 LLM 回复中稳健提取 JSON"""
    text = text.strip().lstrip("﻿")

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    m = re.search(r"```(?:json)?\s*\n?(.+?)\n?```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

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

    m = re.search(r"\{.+\}", text, re.DOTALL)
    if m:
        candidate = m.group(0)
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    return {"raw": text}


def call_llm(system_prompt, user_prompt, API_KEY):
    """调用 LLM API"""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
    }

    resp = requests.post(
        f"{API_BASE}/chat/completions",
        headers=headers,
        json=payload,
        timeout=180,
    )

    if resp.status_code != 200:
        raise RuntimeError(f"API {resp.status_code}: {resp.text[:300]}")

    return resp.json()["choices"][0]["message"]["content"]


def format_rule_filter_for_prompt(rule_data):
    """将 rule_filter.json 格式化为可读文本"""
    lines = []
    lines.append(f"- 规则得分: {rule_data.get('rule_score', 'N/A')}")
    lines.append(f"- 相关度标签: {rule_data.get('relevance', 'N/A')}")
    lines.append(f"- 主要类别: {rule_data.get('primary_category', 'N/A')}")
    lines.append(f"- 向量得分: {rule_data.get('vector_score', [])}")

    matched = rule_data.get("matched_keywords", [])
    if matched:
        lines.append(f"- 命中关键词: {', '.join(matched)}")
    else:
        lines.append("- 命中关键词: 无")

    categories = rule_data.get("categories", {})
    if categories:
        lines.append("- 各类别详情:")
        for cat, info in categories.items():
            lines.append(f"  * {cat}: 得分={info['score']}, 命中={info.get('matched_keywords', [])}")

    return "\n".join(lines)


def format_analysis_for_prompt(analysis):
    """
    将 analysis.json 格式化为简洁文本。
    保留关键信息，控制 token 消耗。
    """
    lines = []

    # 基本信息
    basic = analysis.get("基本信息", {})
    if basic:
        lines.append(f"研究方向: {basic.get('研究方向', '未提及')}")
        keywords = basic.get("关键词", [])
        if keywords:
            lines.append(f"关键词: {', '.join(keywords)}")

    # 论文概述
    overview = analysis.get("论文概述", {})
    if overview:
        one_liner = overview.get("一句话总结", "")
        if one_liner:
            lines.append(f"一句话总结: {one_liner}")
        core = overview.get("核心问题", "")
        if core:
            lines.append(f"核心问题: {core}")

    # 方法分析
    method = analysis.get("方法分析", {})
    if method:
        framework = method.get("整体框架", "")
        if framework:
            lines.append(f"整体框架: {framework[:300]}")
        core_method = method.get("核心方法", "")
        if core_method:
            lines.append(f"核心方法: {core_method[:300]}")

    # 创新点
    innovations = analysis.get("创新点", [])
    if innovations:
        lines.append("创新点:")
        for inv in innovations:
            if isinstance(inv, dict):
                lines.append(f"  - {inv.get('创新', inv.get('详细解释', str(inv)[:100]))}")
            else:
                lines.append(f"  - {str(inv)[:100]}")

    # 实验分析
    exp = analysis.get("实验分析", {})
    if exp:
        results = exp.get("主要结果", "")
        if results:
            lines.append(f"主要实验结果: {results[:200]}")
        conclusion = exp.get("实验结论", "")
        if conclusion:
            lines.append(f"实验结论: {conclusion[:200]}")

    # 科研价值
    value = analysis.get("科研价值评价", {})
    if value:
        tech = value.get("技术贡献", "")
        if tech:
            lines.append(f"技术贡献: {tech[:200]}")
        eng = value.get("工程价值", "")
        if eng:
            lines.append(f"工程价值: {eng[:200]}")

    # 不足
    limitations = analysis.get("不足与局限", [])
    if limitations:
        lines.append("不足与局限:")
        for lim in limitations[:3]:
            if isinstance(lim, str) and lim.strip():
                lines.append(f"  - {lim[:150]}")

    return "\n".join(lines)


# ============================
# 扫描论文目录
# ============================

def scan_papers(root):
    """扫描所有同时包含 rule_filter.json 和 analysis.json 的论文目录，返回 (可处理列表, 缺失信息列表)"""
    ready = []
    missing_items = []

    if not os.path.isdir(root):
        return ready, missing_items

    for dirpath, dirnames, filenames in os.walk(root):
        rule_path = os.path.join(dirpath, "rule_filter.json")
        analysis_path = os.path.join(dirpath, "analysis.json")
        out_path = os.path.join(dirpath, "final_label.json")

        has_rule = os.path.isfile(rule_path)
        has_analysis = os.path.isfile(analysis_path)

        if not has_rule and not has_analysis:
            continue

        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        keyword = rel.rsplit("/", 1)[0] if "/" in rel else ""
        name = os.path.basename(dirpath)

        if has_rule and has_analysis:
            ready.append({
                "keyword": keyword,
                "name": name,
                "dir": dirpath,
                "rule_filter": rule_path,
                "analysis": analysis_path,
                "out": out_path,
            })
        else:
            missing = []
            if not has_rule:
                missing.append("rule_filter.json")
            if not has_analysis:
                missing.append("analysis.json")
            missing_items.append(f"{keyword}/{name} (缺少: {', '.join(missing)})")

    return ready, missing_items


# ============================
# 主处理逻辑
# ============================

def run(API_KEY, force=False, ):
    if not API_KEY or API_KEY == "your-api-key-here":
        print("请先设置 API Key:")
        print("  set LLM_API_KEY=sk-xxx   (Windows CMD)")
        print("  $env:LLM_API_KEY=\"sk-xxx\" (Windows PowerShell)")
        return

    papers, missing_items = scan_papers(PAPER_ROOT)

    if missing_items:
        print(f"以下 {len(missing_items)} 篇论文缺少必要文件，将跳过：")
        for m in missing_items:
            print(f"  - {m}")
        print()

    if not papers:
        print("未在 paper/ 目录下找到同时包含 rule_filter.json 和 analysis.json 的论文")
        print("请先运行 rule_filter.py 和 LLM_API.py（或 llm_classifier.py）")
        return

    print(f"可处理 {len(papers)} 篇论文（同时具备 rule_filter.json 和 analysis.json）\n")

    ok = 0
    skip = 0
    fail = 0

    for i, p in enumerate(papers):
        tag = f"[{i+1}/{len(papers)}]"

        if os.path.exists(p["out"]) and not force:
            print(f"{tag} {p['keyword']}/{p['name'][:70]}")
            print("  → 已存在 final_label.json，跳过\n")
            skip += 1
            continue

        try:
            # 1. 读取 rule_filter.json
            rule_data = read_json_file(p["rule_filter"])
            rule_text = format_rule_filter_for_prompt(rule_data)

            # 2. 读取 analysis.json（兼容 raw 格式）
            analysis_raw = read_json_file(p["analysis"])
            analysis_data = unwrap_analysis(analysis_raw)
            analysis_text = format_analysis_for_prompt(analysis_data)

            # 3. 构造 Prompt 并调用 LLM
            user_prompt = USER_PROMPT.format(
                rule_filter=rule_text,
                analysis=analysis_text,
            )

            print(f"{tag} {p['keyword']}/{p['name'][:70]}")
            print(f"  ✓ 找到 rule_filter.json")
            print(f"  ✓ 找到 analysis.json")
            print("  调用 LLM 进行最终打标 ...")

            raw = call_llm(SYSTEM_PROMPT, user_prompt, API_KEY)
            result = parse_json(raw)

            # 4. 保存
            with open(p["out"], "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            # 5. 打印关键结果
            label = result.get("最终标签", "N/A")
            is_infra = result.get("是否属于AI Infra", "N/A")
            score = result.get("AI Infra相关度", "N/A")
            level = result.get("推荐等级", "N/A")
            print(f"  最终标签: {label}")
            print(f"  AI Infra: {is_infra} | 相关度: {score} | 推荐等级: {level}")
            print(f"  ✓ 保存 → {p['out']}\n")
            ok += 1
            time.sleep(1)

        except Exception as e:
            print(f"{tag} {p['keyword']}/{p['name'][:70]}")
            print(f"  ✗ 失败: {e}\n")
            fail += 1

    print(f"{'='*50}")
    print(f"完成: 成功 {ok} | 跳过 {skip} | 失败 {fail}")


# ============================
# 入口
# ============================

def func(API = ""):
    # 优先级：环境变量 LLM_API_KEY > 调用时传入的 API > 本文件 default_API
    # 传入空字符串 ""（放空态）时自动回退到本文件内的 default_API
    API_KEY = os.environ.get("LLM_API_KEY") or API or default_API
    parser = argparse.ArgumentParser(description="LLM最终论文打标（综合 rule_filter + analysis 进行最终判断）")
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重新打标所有论文，覆盖已有的 final_label.json",
    )
    args = parser.parse_args()
    run(force=args.force, API_KEY=API_KEY)

if __name__ == "__main__":
    func()
