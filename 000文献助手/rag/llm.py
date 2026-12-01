# -*- coding: utf-8 -*-
"""
LLM 调用模块
============
调用 OpenAI 兼容的 Chat Completions API（默认 DeepSeek，可换任意兼容服务）。

服务地址优先级（从高到低）：
    构造参数 base_url > 环境变量 LLM_API_BASE
    > 宿主机服务器 LLM 服务（server_config.py 配置 SERVER_HOST 后启用，端口 8000）
    > DeepSeek 默认地址

全工程统一调度：配置集中在项目根目录 llm_config.json（task=rag），
本文件的 DEFAULT_* 常量仅作为 JSON 缺失时的兜底。

环境变量（临时覆盖，优先级高于 llm_config.json）：
    LLM_API_KEY   选填，API 密钥
    LLM_API_BASE  选填，API 地址
    LLM_MODEL     选填，模型名称

也可以直接通过构造参数传入，优先级：构造参数 > 环境变量 > 代码默认值。
"""

import os
import time

import requests

# ===== 预留：宿主机服务器 LLM 服务（改 server_config.py 的 SERVER_HOST 启用，端口 8000） =====
try:
    import server_config

    SERVER_LLM_BASE = server_config.SERVER_LLM_BASE
    SERVER_LLM_MODEL = server_config.SERVER_LLM_MODEL
    SERVER_LLM_API_KEY = server_config.SERVER_LLM_API_KEY
except ImportError:  # 独立使用 rag 包、项目根目录不在 sys.path 时，退化为不支持服务器模式
    SERVER_LLM_BASE = SERVER_LLM_MODEL = SERVER_LLM_API_KEY = ""

# ===== 全工程 LLM 统一调度配置（llm_config.json，task=rag） =====
# 惰性解析：每次创建 LLMClient 时实时读取 JSON，改配置无需重启进程
try:
    import llm_config as _llm_config
except ImportError:  # 独立使用 rag 包时退化为内置默认
    _llm_config = None


def _json_cfg(key: str) -> str:
    """实时读取统一调度配置字段；JSON 缺失/非法时返回空串（走原内置默认）。"""
    if _llm_config is None:
        return ""
    try:
        cfg = _llm_config.resolve(task="rag")
    except ValueError:
        return ""
    return cfg.get(key) or ""

# 默认 DeepSeek API 密钥（与项目 LLM_API.py 中的 default_API 保持一致）
# 换 key 时直接改这里即可；环境变量 LLM_API_KEY 设置后优先生效
DEFAULT_API_KEY = ""
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-v4.1-flash"

# 遇到这些状态码时自动重试（限流 / 服务端临时故障）
RETRYABLE_STATUS_CODES = (429, 500, 502, 503)


class LLMClient:
    """OpenAI 兼容 API 客户端。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 180.0,
        max_retries: int = 2,
    ):
        """
        参数：
            api_key:     API 密钥；优先级：本参数 > 环境变量 LLM_API_KEY > DEFAULT_API_KEY
            base_url:    API 地址；优先级：本参数 > 环境变量 LLM_API_BASE
                         > 服务器 LLM 服务（端口 8000）> DeepSeek 默认地址
            model:       模型名称；优先级：本参数 > 环境变量 LLM_MODEL
                         > 服务器模型名（服务器模式下）> deepseek-chat
            timeout:     单次请求超时（秒）
            max_retries: 网络错误 / 可重试状态码的最大重试次数
        """
        # base_url 优先级：构造参数 > 环境变量 LLM_API_BASE > 服务器服务(8000) > DeepSeek
        self.base_url = (
            base_url or os.environ.get("LLM_API_BASE") or SERVER_LLM_BASE
            or _json_cfg("base_url") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.using_server = bool(SERVER_LLM_BASE) and self.base_url == SERVER_LLM_BASE

        # 模型名：服务器模式下优先用 server_config 中的服务器模型名
        if self.using_server:
            model = model or os.environ.get("LLM_MODEL") or SERVER_LLM_MODEL or DEFAULT_MODEL
        else:
            model = model or os.environ.get("LLM_MODEL") or _json_cfg("model") or DEFAULT_MODEL
        self.model = model

        # 密钥：服务器模式下自建服务一般免密钥，发送占位值即可（OpenAI 兼容服务不校验）；
        # 其余模式回退 DEFAULT_API_KEY，仍为空则报错
        if self.using_server and not (api_key or os.environ.get("LLM_API_KEY")):
            self.api_key = SERVER_LLM_API_KEY or "EMPTY"
        else:
            self.api_key = (
                api_key or os.environ.get("LLM_API_KEY")
                or _json_cfg("api_key") or DEFAULT_API_KEY
            )

        self.timeout = timeout
        self.max_retries = max_retries

        if not self.api_key:
            raise ValueError(
                "未找到 LLM API 密钥。请任选其一："
                "1) 在 rag/llm.py 的 DEFAULT_API_KEY 中填写密钥；"
                "2) 设置环境变量 LLM_API_KEY（set LLM_API_KEY=sk-xxx）；"
                "3) 构造 LLMClient 时传入 api_key 参数。"
            )

        if self.using_server:
            print(f"[LLM] 使用宿主机服务器 LLM 服务：{self.base_url}（模型 {self.model}）")

    # ------------------------------------------------------------------
    # 对外主接口
    # ------------------------------------------------------------------
    def chat(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.3,
        max_tokens: int | None = None,
    ) -> str:
        """
        发送一次对话请求，返回 LLM 回答文本。

        参数：
            prompt:      用户消息内容
            system:      System 提示词（可选）
            temperature: 采样温度（科研问答建议偏低，默认 0.3）
            max_tokens:  最大生成 token 数（None 表示不限制）
        返回：
            LLM 生成的回答字符串
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens

        last_error = None
        for attempt in range(self.max_retries + 1):
            # 1) 发送请求（网络层错误单独处理，便于重试）
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            except requests.exceptions.RequestException as e:
                last_error = RuntimeError(f"请求 LLM API 失败（{url}）：{e}")
                if attempt < self.max_retries:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise last_error from e

            # 2) 成功：解析标准 OpenAI 响应格式
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"].strip()
                except (ValueError, KeyError, IndexError, TypeError) as e:
                    raise RuntimeError(
                        f"LLM API 响应格式异常：{e}\n响应内容：{resp.text[:300]}"
                    ) from e

            # 3) 可重试状态码（限流 / 服务端临时故障）：退避重试
            if resp.status_code in RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                time.sleep(2 * (attempt + 1))
                continue

            # 4) 其他错误（401 密钥错误、400 参数错误等）：直接给出明确提示
            try:
                detail = resp.json()
            except ValueError:
                detail = resp.text[:300]
            raise RuntimeError(f"LLM API 返回错误（HTTP {resp.status_code}）：{detail}")

        raise last_error
