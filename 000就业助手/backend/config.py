"""全局配置：从环境变量 / .env 读取，并提供项目路径常量。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录（backend/ 的上一级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_DIR = PROJECT_ROOT / "config"
LOG_DIR = PROJECT_ROOT / "data" / "logs"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库
    database_url: str = f"sqlite:///{DATA_DIR / 'jobradar.db'}"

    # LLM（OpenAI-compatible，可选）
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    # 服务
    backend_host: str = "127.0.0.1"
    backend_port: int = 6175
    frontend_port: int = 5175

    # 项目路径
    project_root: Path = PROJECT_ROOT
    data_dir: Path = DATA_DIR
    config_dir: Path = CONFIG_DIR
    log_dir: Path = LOG_DIR

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)


settings = Settings()

# 确保必要目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class NetworkConfig:
    """网络/服务配置，来自 config/network.yaml。"""

    broadcast: bool = False
    host: str = "127.0.0.1"
    port: int = 6175
    frontend_port: int = 5175
    sources: list[dict[str, Any]] = field(default_factory=list)

    @property
    def effective_host(self) -> str:
        """广播到局域网时监听 0.0.0.0，否则仅本机。"""
        return "0.0.0.0" if self.broadcast else self.host


def load_network_config() -> NetworkConfig:
    """读取 config/network.yaml（文件不存在时使用默认值）。"""
    path = CONFIG_DIR / "network.yaml"
    if not path.exists():
        return NetworkConfig()

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    server = data.get("server", {}) or {}
    sources = data.get("sources", []) or []

    return NetworkConfig(
        broadcast=bool(server.get("broadcast", False)),
        host=str(server.get("host", "127.0.0.1")),
        port=int(server.get("port", settings.backend_port)),
        frontend_port=int(server.get("frontend_port", settings.frontend_port)),
        sources=sources,
    )


# 网络配置（模块级单例）
network_config = load_network_config()
