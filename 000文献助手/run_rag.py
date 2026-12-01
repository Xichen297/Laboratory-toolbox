# -*- coding: utf-8 -*-
"""
RAG 科研问答命令行入口
=======================
基于论文知识库的本地 RAG 问答系统。

用法：
    python run_rag.py                        # 交互式问答（默认检索 Top-5）
    python run_rag.py --top-k 8              # 自定义检索数量
    python run_rag.py --force-local          # 强制使用本地 SentenceTransformer 模型
    python run_rag.py --api-url http://localhost:8080/embed   # 显式指定 Embedding API 地址

服务地址自动选择：
    LLM：      环境变量 LLM_API_BASE > 宿主机服务器(server_config.py 的 SERVER_HOST, 端口 8000) > DeepSeek
    Embedding：--api-url > 宿主机服务器(端口 8001) > localhost:8080 > 本地模型

依赖环境变量：
    LLM_API_KEY    选填，LLM API 密钥（未设置时用 rag/llm.py 中的 DEFAULT_API_KEY）
    LLM_API_BASE   选填，API 地址，默认 https://api.deepseek.com/v1
    LLM_MODEL      选填，模型名称，默认 deepseek-chat

前置条件：
    1. 已运行 get_embedding.py 构建 vector_db/（faiss.index + metadata.json）；
    2. 本地存在 Qwen3-Embedding-0.6B 模型目录，或已配置/启动 Embedding API。
"""

import argparse
import os
import sys

# 保证以任意工作目录运行时都能 import 到项目根目录下的 rag 包
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def build_pipeline(args) -> "RAGPipeline":
    """按命令行参数组装 RAG 各组件。"""
    from rag.rag_pipeline import RAGPipeline
    from rag.embedding import EmbeddingClient
    from rag.retriever import PaperRetriever
    from rag.context_builder import ContextBuilder
    from rag.llm import LLMClient

    # Embedding：--force-local 时跳过 API 探测，直接本地模型
    embedding_client = EmbeddingClient(
        api_url=args.api_url,
        use_api=False if args.force_local else None,
    )

    retriever = PaperRetriever(
        embedding_client=embedding_client,
        base_dir=BASE_DIR,
    )
    context_builder = ContextBuilder(base_dir=BASE_DIR)
    llm_client = LLMClient()  # 从环境变量读取 LLM_API_KEY / LLM_API_BASE / LLM_MODEL

    return RAGPipeline(
        embedding_client=embedding_client,
        retriever=retriever,
        context_builder=context_builder,
        llm_client=llm_client,
        base_dir=BASE_DIR,
    )


def print_sources(sources: list) -> None:
    """打印检索到的参考论文列表（标题 + 相似度），便于用户溯源。"""
    if not sources:
        print("\n（未检索到相关论文）")
        return
    print("\n参考论文：")
    for i, source in enumerate(sources, 1):
        title = source.get("title") or source.get("paper_path") or "未知论文"
        print(f"  {i}. {title}（相似度 {source.get('score')}）")


def main() -> None:
    # 输出被重定向（如写入文件）时统一为 UTF-8，避免中文乱码；
    # 交互式控制台下 Python 使用 Unicode 控制台 API，无需转换
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="本地科研论文 RAG 问答系统")
    parser.add_argument("--top-k", type=int, default=5, help="检索返回的论文数量（默认 5）")
    parser.add_argument("--api-url", default=None,
                        help="显式指定 Embedding API 地址"
                             "（默认自动探测：服务器 8001 → localhost:8080 → 本地模型）")
    parser.add_argument("--force-local", action="store_true",
                        help="跳过 API 探测，强制使用本地模型加载")
    args = parser.parse_args()

    print("=" * 60)
    print("  科研论文 RAG 问答系统")
    print("  流程：问题 → Embedding → FAISS 检索 → 论文分析上下文 → LLM 回答")
    print("=" * 60)

    try:
        pipeline = build_pipeline(args)
    except Exception as e:
        print(f"\n[错误] 系统初始化失败：{e}")
        print("请检查：")
        print("  1. 是否已运行 get_embedding.py 构建 vector_db/；")
        print("  2. LLM 密钥是否可用（环境变量 LLM_API_KEY 或 rag/llm.py 中的 DEFAULT_API_KEY）。")
        sys.exit(1)

    embedding_client = pipeline.embedding_client
    llm_client = pipeline.llm_client
    embedding_desc = embedding_client.backend or "待首次调用时确定"
    if embedding_client.api_url:
        embedding_desc = f"{embedding_desc}（{embedding_client.api_url}）"
    print(f"[就绪] 检索 Top-{args.top_k} 篇论文")
    print(f"       Embedding：{embedding_desc}")
    print(f"       LLM：{llm_client.base_url}（模型 {llm_client.model}）")
    print("\n输入 quit / exit / 退出 结束对话。\n")

    while True:
        try:
            question = input("请输入问题：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q", "退出"):
            print("再见！")
            break

        print("\n[处理中] 检索并生成回答 ...\n")
        try:
            result = pipeline.ask(question, top_k=args.top_k)
        except Exception as e:
            # 单次问答失败不退出程序，便于用户继续提问
            print(f"[错误] 本次问答失败：{e}\n")
            continue

        print("=" * 60)
        print(result["answer"])
        print("=" * 60)
        print_sources(result.get("sources") or [])
        print()


if __name__ == "__main__":
    main()
