# -*- coding: utf-8 -*-
"""
rag 包：基于论文知识库的本地 RAG（检索增强生成）系统
====================================================

完整流程：
    用户问题 → Embedding → FAISS 检索 → 读取 analysis.json 构造上下文 → LLM 生成回答

模块划分（各模块相互独立，可单独使用，也可接入 FastAPI 等 Web 框架）：
    embedding.py        文本向量化（Embedding API 优先：服务器 8001 > localhost:8080；
                        本地模型加载兜底）
    retriever.py        FAISS 向量检索（加载 vector_db/faiss.index + metadata.json）
    context_builder.py  根据检索结果读取 analysis.json，构造给 LLM 的上下文文本
    llm.py              OpenAI 兼容 API 调用（默认 API 调用 DeepSeek，可切换宿主机服务器 LLM 服务 8000）
    rag_pipeline.py     编排完整 RAG 流程，对外暴露 ask(question) 接口

宿主机服务器预留接口：在项目根目录 server_config.py 中填写 SERVER_HOST（服务器 IP）即可启用。
"""

from .embedding import EmbeddingClient
from .retriever import PaperRetriever
from .context_builder import ContextBuilder
from .llm import LLMClient
from .rag_pipeline import RAGPipeline

__all__ = [
    "EmbeddingClient",
    "PaperRetriever",
    "ContextBuilder",
    "LLMClient",
    "RAGPipeline",
]

__version__ = "1.0.0"
