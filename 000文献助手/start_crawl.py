# -*- coding: utf-8 -*-
"""IEEE 批量爬取入口（安全限速，日志写入 logs/ieee_crawl.log）"""
import sys
import io
from my_function.ieee_downloader import run_all
from my_function.search_data import SEARCH_GROUPS

# 控制台 + 文件双写日志
log = open("logs/ieee_crawl.log", "w", encoding="utf-8")


class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            try:
                s.write(data)
                s.flush()
            except Exception:
                pass

    def flush(self):
        for s in self.streams:
            try:
                s.flush()
            except Exception:
                pass


sys.stdout = Tee(sys.__stdout__, log)
sys.stderr = Tee(sys.__stderr__, log)

try:
    # 每组 60 篇（近三年 30 + 高被引 30），共 len(SEARCH_GROUPS) 组
    max_papers = len(SEARCH_GROUPS) * (30 + 30)
    n = run_all(
        year_from=2024, year_to=2026,
        max_papers_per_run=max_papers,
    )
    print(f"\nCRAWL_FINISHED total_new={n}")
except Exception as e:
    print(f"\nCRAWL_ERROR {type(e).__name__}: {e}")
finally:
    log.close()
