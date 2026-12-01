"""Loguru 日志配置：分别输出到控制台与分类日志文件。"""
from __future__ import annotations

import sys

from loguru import logger

from backend.config import LOG_DIR


def setup_logging() -> None:
    logger.remove()

    # 控制台
    logger.add(
        sys.stderr,
        level="INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <7}</level> | "
        "<cyan>{name}</cyan> - <level>{message}</level>",
    )

    # 综合日志
    logger.add(
        LOG_DIR / "crawler.log",
        level="INFO",
        rotation="10 MB",
        retention="14 days",
        encoding="utf-8",
        filter=lambda r: "crawler" in r["extra"],
    )
    logger.add(
        LOG_DIR / "parser.log",
        level="INFO",
        rotation="10 MB",
        retention="14 days",
        encoding="utf-8",
        filter=lambda r: "parser" in r["extra"],
    )
    logger.add(
        LOG_DIR / "scheduler.log",
        level="INFO",
        rotation="10 MB",
        retention="14 days",
        encoding="utf-8",
        filter=lambda r: "scheduler" in r["extra"],
    )
    logger.add(
        LOG_DIR / "error.log",
        level="ERROR",
        rotation="10 MB",
        retention="30 days",
        encoding="utf-8",
    )


def get_crawler_logger():
    return logger.bind(crawler=True)


def get_parser_logger():
    return logger.bind(parser=True)


def get_scheduler_logger():
    return logger.bind(scheduler=True)
