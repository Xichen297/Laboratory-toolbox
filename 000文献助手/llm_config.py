# -*- coding: utf-8 -*-
"""
全工程 LLM 统一调度配置加载器
================================
配套配置文件：llm_config.json（与本文件同目录）。

所有需要调用 LLM 的模块（LLM_API.py / get_final_label.py / rag/llm.py 等）
统一通过本模块解析服务商、地址、模型、密钥，不再各自维护一套配置。

优先级（从高到低）：
    代码显式参数 > 环境变量(LLM_PROVIDER / LLM_API_BASE / LLM_MODEL / LLM_API_KEY)
    > 服务器服务（server_config.py 配置 SERVER_HOST 后启用）
    > llm_config.json（tasks.<task> 覆盖 > providers.<provider> > default_provider）
    > 内置 DeepSeek 默认

用法：
    import llm_config
    cfg = llm_config.resolve(task="paper_analysis")
    # cfg = {"provider": ..., "base_url": ..., "model": ..., "api_key": ...}
"""

import json
import os

try:
    import server_config
except ImportError:  # 独立部署时退化
    server_config = None

_DEEPSEEK_URL = "https://api.deepseek.com/v1"
_DEEPSEEK_MODEL = "deepseek-chat"
_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "llm_config.json")


def load_config():
    """读取 llm_config.json；文件不存在或格式错误时返回空配置（回退内置默认）。"""
    try:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def _server_base() -> str:
    """服务器 LLM 服务地址；未配置 SERVER_HOST 时为空。"""
    return (server_config.SERVER_LLM_BASE if server_config else "") or ""


def _server_model() -> str:
    return (server_config.SERVER_LLM_MODEL if server_config else "") or ""


def _server_key() -> str:
    return (server_config.SERVER_LLM_API_KEY if server_config else "") or ""


def resolve(task=None, provider=None, base_url=None, model=None, api_key=None):
    """解析最终生效的 LLM 配置。

    参数（均选填，显式传入时优先级最高）：
        task:     任务名，对应 llm_config.json 的 tasks 键
                  （如 paper_analysis / final_label / rag）
        provider: 服务商名（对应 providers 键）
        base_url: API 地址
        model:    模型名
        api_key:  API 密钥
    返回：
        {"provider": ..., "base_url": ..., "model": ..., "api_key": ...}
    """
    cfg = load_config()
    providers = cfg.get("providers") or {}
    task_cfg = (cfg.get("tasks") or {}).get(task or "") or {}

    env_provider = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    prov = (provider or env_provider or task_cfg.get("provider")
            or cfg.get("default_provider") or "deepseek")
    prov = str(prov).strip().lower()
    p = providers.get(prov)
    if p is None:
        # providers 里没有的服务商 → 视为完全自定义，需显式提供 base_url/model
        p = {}
    explicit_provider = bool(provider or env_provider or task_cfg.get("provider"))

    # base_url：参数 > 环境变量 > 服务器 > task > provider > 内置
    url = (base_url or os.environ.get("LLM_API_BASE") or _server_base()
           or task_cfg.get("base_url") or p.get("base_url") or _DEEPSEEK_URL)

    # model：参数 > 环境变量 > 服务器(已启用时优先用服务器模型名) > task > provider > 内置
    mdl = (model or os.environ.get("LLM_MODEL")
           or (_server_model() if _server_base() else "")
           or task_cfg.get("model") or p.get("model") or "")
    if not mdl:
        if explicit_provider or prov != "deepseek":
            raise ValueError(
                f"LLM 服务商 '{prov}' 未配置模型：请在 llm_config.json 的 "
                f"providers.{prov}.model 填写模型名（火山方舟填接入点 ID ep-xxx 或模型名），"
                f"或通过环境变量 LLM_MODEL / 显式参数指定"
            )
        mdl = _DEEPSEEK_MODEL

    # api_key：参数 > 环境变量 > task > provider > 服务器密钥
    key = (api_key or os.environ.get("LLM_API_KEY") or task_cfg.get("api_key")
           or p.get("api_key") or _server_key() or "")

    return {
        "provider": prov,
        "base_url": str(url).rstrip("/"),
        "model": mdl,
        "api_key": key or "",
    }