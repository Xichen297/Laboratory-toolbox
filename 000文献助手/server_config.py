# -*- coding: utf-8 -*-
"""
宿主机服务器大模型服务配置（预留接口）
======================================
服务器与本机在同一网络下时，可以把大模型服务发布到宿主机端口上：
    - LLM 服务（OpenAI 兼容 Chat Completions 接口）：端口 8000
    - Embedding 服务（POST {"texts": [...]} → {"embeddings": [...]}）：端口 8001

用法（两步启用）：
    1. 把下方 SERVER_HOST 改成服务器实际 IP（或主机名）；
    2. 若服务器 LLM 服务的模型名不是 deepseek-chat，填写 SERVER_LLM_MODEL。

不启用时（SERVER_HOST 保持空字符串），各模块自动回退原有行为：
    - LLM：DeepSeek API
    - Embedding：本机 localhost:8080 / 本地 Qwen3-Embedding-0.6B 模型

优先级（各接入模块统一遵循）：
    显式参数 > 环境变量 > 本配置（服务器服务） > 原默认行为

环境变量（可选，优先级高于本文件内写死的值）：
    SERVER_HOST        服务器 IP/主机名
    SERVER_LLM_PORT    LLM 服务端口（默认 8000）
    SERVER_EMBED_PORT  Embedding 服务端口（默认 8001）
    SERVER_LLM_MODEL   服务器 LLM 服务的模型名
    SERVER_LLM_API_KEY 服务器 LLM 服务的密钥（自建服务一般留空）
"""

import os

# ============================
# 服务器地址（改这里启用预留接口）
# ============================

# 例如 "192.168.1.100"；也兼容 "http://192.168.1.100" 的写法
SERVER_HOST = (os.environ.get("SERVER_HOST") or "").strip().rstrip("/")
if SERVER_HOST.startswith("http://"):
    SERVER_HOST = SERVER_HOST[len("http://"):]
elif SERVER_HOST.startswith("https://"):
    SERVER_HOST = SERVER_HOST[len("https://"):]

# 服务端口（默认按约定 8000/8001，可用环境变量覆盖）
SERVER_LLM_PORT = int(os.environ.get("SERVER_LLM_PORT", "8000"))
SERVER_EMBED_PORT = int(os.environ.get("SERVER_EMBED_PORT", "8001"))

# 服务路径（一般无需修改）
SERVER_LLM_PATH = os.environ.get("SERVER_LLM_PATH", "/v1")
SERVER_EMBED_PATH = os.environ.get("SERVER_EMBED_PATH", "/embed")

# 服务器 LLM 服务的模型名（OpenAI 兼容服务需要；留空则各模块回退默认值）
SERVER_LLM_MODEL = os.environ.get("SERVER_LLM_MODEL", "")

# 服务器 LLM 服务的 API 密钥（多数自建服务无需密钥，留空即可）
SERVER_LLM_API_KEY = os.environ.get("SERVER_LLM_API_KEY", "")


def _build_url(path: str, port: int) -> str:
    """按服务器配置拼接完整服务地址；未配置 SERVER_HOST 时返回空字符串。"""
    if not SERVER_HOST:
        return ""
    return f"http://{SERVER_HOST}:{port}{path}"


# 各接入模块直接引用这两个常量即可
SERVER_LLM_BASE = _build_url(SERVER_LLM_PATH, SERVER_LLM_PORT)   # 例如 http://192.168.1.100:8000/v1
SERVER_EMBED_URL = _build_url(SERVER_EMBED_PATH, SERVER_EMBED_PORT)  # 例如 http://192.168.1.100:8001/embed


def is_configured() -> bool:
    """是否已启用宿主机服务器服务（SERVER_HOST 非空即视为已启用）。"""
    return bool(SERVER_HOST)
