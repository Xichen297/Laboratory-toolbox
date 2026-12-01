# -*- coding: utf-8 -*-
"""
RAG 问答 Web API（Flask Blueprint）
==================================
为前端「文献智能助手」提供真实的 RAG 问答接口：

    POST /api/chat/rag
        请求：{ "query": "用户问题", "conversation_id": null, "top_k": 5 }
        返回：{
            "answer":   "LLM 生成的回答（Markdown 文本）",
            "sources":  [ { "title": "论文标题", "content": "论文一句话总结" } ],
            "conversation_id": 回传的会话 ID（当前单轮问答，恒为 null）,
        }

    GET /api/chat/rag/health
        返回：{ "ready": true/false, "embedding": "...", "llm": "..." }
        用于检查 RAG 是否已加载就绪（Embedding 后端 / LLM 地址）。

自动启动：
    Back-end.py 启动时调用 warmup_rag()，会在后台线程加载
    Embedding 模型 + FAISS 索引 + LLM 客户端（不阻塞服务启动）；
    预热完成前发来的请求会自动等待就绪，完成后即可正常问答。
"""

import json
import os
import sys
import threading

from flask import Blueprint, jsonify, request

# 保证以任意工作目录启动时都能 import 到项目根目录下的 rag 包
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

rag_bp = Blueprint("rag_chat", __name__, url_prefix="/api/chat")

# ---------------------------------------------------------------
# 全局单例 RAG 管道（线程安全：并发请求同时到达时只初始化一次）
# ---------------------------------------------------------------
_pipeline = None
_pipeline_lock = threading.Lock()
_warmup_thread: threading.Thread | None = None
_warmup_started = threading.Event()  # 标记预热线程已启动，防止重复启动


def _build_pipeline():
    """构建完整 RAG 管道（Embedding + FAISS 检索 + 上下文 + LLM）。"""
    from .rag_pipeline import RAGPipeline

    # 与 run_rag.py 保持一致的默认组件组装方式：
    # Embedding 自动探测（宿主机服务器 8001 → localhost:8080 → 本地模型）
    # LLM 读取环境变量，默认 DeepSeek
    return RAGPipeline(base_dir=BASE_DIR)


def _pipeline_banner(pipeline) -> None:
    """打印 RAG 就绪信息（与 run_rag.py 的横幅风格一致，便于确认后端状态）。"""
    emb = pipeline.embedding_client
    llm = pipeline.llm_client
    desc = emb.backend or "待首次调用时确定"
    if getattr(emb, "api_url", None):
        desc = f"{desc}（{emb.api_url}）"
    print("[RAG] 文献智能助手后端就绪")
    print(f"      Embedding：{desc}")
    print(f"      LLM：{llm.base_url}（模型 {llm.model}）")


def warmup_rag() -> None:
    """后台自动启动 RAG：不阻塞 Flask 启动，加载完成即打印就绪信息。

    模型加载（Qwen3-Embedding-0.6B 等）较慢，放后台线程执行；
    get_pipeline() 在预热完成前会等待该线程，保证第一个请求也能拿到完整管道。
    注意：werkzeug debug 重载模式下父进程也会 import 本模块，
    请由 Back-end.py 在真正提供服务的进程中调用本函数（见 Back-end.py 的 __main__）。
    """
    global _warmup_thread
    if _warmup_started.is_set():
        return

    def _run():
        try:
            pipeline = _build_pipeline()
            with _pipeline_lock:
                global _pipeline
                if _pipeline is None:
                    _pipeline = pipeline
            _pipeline_banner(pipeline)
        except Exception as e:
            # 预热失败不崩掉后端：后续请求会返回明确错误提示
            print(f"[RAG] 文献智能助手初始化失败：{e}")
            print("      请检查：vector_db/ 索引是否存在、Embedding 模型目录、LLM 密钥。")

    _warmup_started.set()
    _warmup_thread = threading.Thread(target=_run, name="rag-warmup", daemon=True)
    _warmup_thread.start()


def get_pipeline():
    """获取全局 RAG 管道；未就绪时等待预热线程完成，或直接同步构建。"""
    global _pipeline
    with _pipeline_lock:
        if _pipeline is not None:
            return _pipeline
        thread = _warmup_thread
        started = _warmup_started.is_set()
    if started and thread is not None and thread.is_alive():
        # 预热线程加载中：等待其完成，避免重复加载模型
        thread.join()
        with _pipeline_lock:
            if _pipeline is not None:
                return _pipeline
    # 未被调用 warmup_rag()（例如以其他方式部署后端）：此处按需同步构建
    with _pipeline_lock:
        if _pipeline is None:
            _pipeline = _build_pipeline()
        return _pipeline


def _source_content(meta: dict) -> str:
    """从论文 analysis.json 提取「一句话总结」作为引用片段；缺失时返回空串。"""
    analysis_path = meta.get("analysis_path") or ""
    if not analysis_path:
        return ""
    full_path = os.path.join(BASE_DIR, analysis_path)
    try:
        with open(full_path, encoding="utf-8") as f:
            analysis = json.load(f)
        summary = analysis.get("论文概述", {}).get("一句话总结", "")
        return str(summary).strip()
    except Exception:
        return ""


# ---------------------------------------------------------------
# 路由
# ---------------------------------------------------------------

@rag_bp.route("/rag", methods=["POST"])
def chat_rag():
    """文献智能助手问答接口：query → RAG 检索 → LLM 回答 → {answer, sources}。"""
    # 解析请求体（非 JSON 时按空字典处理，统一走参数校验）
    body = request.get_json(silent=True) or {}

    query = str(body.get("query") or body.get("question") or "").strip()
    if not query:
        return jsonify({"error": "参数缺失：query（用户问题）不能为空"}), 400

    # conversation_id 预留多轮对话，当前单轮问答原样回传
    conversation_id = body.get("conversation_id")

    # top_k 可选，限制在 1~20 之间防止误传大值拖慢响应
    try:
        top_k = max(1, min(int(body.get("top_k", 5)), 20))
    except (TypeError, ValueError):
        top_k = 5

    try:
        pipeline = get_pipeline()
        result = pipeline.ask(query, top_k=top_k)
    except Exception as e:
        # 单次问答失败返回 500，前端会以红色错误消息展示
        return jsonify({"error": f"RAG 问答失败：{e}"}), 500

    # 组装前端约定的 sources 结构（真实知识库按"篇"粒度检索，无页码字段）
    sources = [
        {
            "title": s.get("title") or s.get("paper_path") or "未知论文",
            "content": _source_content(s.get("metadata") or {}),
        }
        for s in (result.get("sources") or [])
    ]
    # 无一句话总结的条目不再展示（前端引用区按条目渲染，空内容无意义）
    sources = [s for s in sources if s["content"]]

    return jsonify({
        "answer": result.get("answer", ""),
        "sources": sources,
        "conversation_id": conversation_id,
    })


@rag_bp.route("/rag/health", methods=["GET"])
def chat_rag_health():
    """健康检查：返回 RAG 是否就绪及当前使用的 Embedding / LLM 信息。"""
    with _pipeline_lock:
        ready = _pipeline is not None
    info = {"ready": ready, "warmup": _warmup_started.is_set()}
    if ready:
        emb = _pipeline.embedding_client
        llm = _pipeline.llm_client
        desc = emb.backend or "未知"
        if getattr(emb, "api_url", None):
            desc = f"{desc}（{emb.api_url}）"
        info["embedding"] = desc
        info["llm"] = f"{llm.base_url}（模型 {llm.model}）"
    return jsonify(info)
