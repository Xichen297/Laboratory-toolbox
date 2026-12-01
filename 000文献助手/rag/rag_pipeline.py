# -*- coding: utf-8 -*-
"""
RAG Pipeline 模块
=================
编排完整检索增强生成流程：

    用户问题
        ↓ 1. embedding_client.encode()   问题向量化
        ↓ 2. retriever.search()          FAISS 检索 Top-K 论文
        ↓ 3. context_builder.build()     读取 analysis.json 构造上下文
        ↓ 4. 组装 System Prompt + 上下文 + 用户问题
        ↓ 5. llm_client.chat()           调用 LLM 生成回答
        ↓
    最终答案（附检索来源，便于前端展示与溯源）
"""

# LLM System Prompt：限定回答行为，防止编造
SYSTEM_PROMPT = """你是一名科研论文分析助手。

你的任务：根据提供的论文知识库回答用户问题。

要求：
1. 只能基于提供论文信息回答。
2. 不允许编造论文不存在的信息。
3. 回答时引用论文标题。
4. 对多个论文进行归纳总结。
5. 如果知识库没有相关信息，明确说明。"""

# 用户 Prompt 模板：{context} 为检索到的论文信息，{question} 为用户问题
USER_PROMPT_TEMPLATE = """## 论文知识库信息

{context}

## 用户问题

{question}

请根据以上论文信息回答用户问题。回答要求：
- 先给出归纳性结论，再分点介绍相关论文；
- 每个分点引用论文标题；
- 只使用上面提供的信息，不要编造论文中不存在的内容；
- 如果知识库中没有足够信息回答该问题，请明确说明。"""


class RAGPipeline:
    """完整 RAG 流程编排器。各组件可独立注入，未注入时自动创建默认实例。"""

    def __init__(
        self,
        embedding_client=None,
        retriever=None,
        context_builder=None,
        llm_client=None,
        base_dir: str | None = None,
    ):
        """
        参数：
            embedding_client: EmbeddingClient 实例（默认自动创建，API 优先、本地模型兜底）
            retriever:        PaperRetriever 实例（默认加载 vector_db/ 索引与元数据）
            context_builder:  ContextBuilder 实例
            llm_client:       LLMClient 实例（默认读取环境变量 LLM_API_KEY 等）
            base_dir:         项目根目录（默认由包位置推导）

        说明：
            组件均支持外部注入，便于测试与后续接入 FastAPI 时按需替换
            （例如注入自定义的远程 Embedding 服务或不同的 LLM）。
        """
        from .embedding import EmbeddingClient
        from .retriever import PaperRetriever
        from .context_builder import ContextBuilder
        from .llm import LLMClient

        self.embedding_client = embedding_client or EmbeddingClient()
        self.retriever = retriever or PaperRetriever(
            embedding_client=self.embedding_client, base_dir=base_dir
        )
        self.context_builder = context_builder or ContextBuilder(base_dir=base_dir)
        self.llm_client = llm_client or LLMClient()

    # ------------------------------------------------------------------
    # 对外主接口
    # ------------------------------------------------------------------
    def ask(self, question: str, top_k: int = 5) -> dict:
        """
        执行一次完整的 RAG 问答。

        参数：
            question: 用户科研问题，例如"帮我找一下大模型推理优化相关论文"
            top_k:    检索返回的论文数量
        返回：
            字典（保留未来接入 FastAPI / 前端接口的能力）：
            {
                "answer":   LLM 生成的最终回答,
                "sources":  检索到的论文列表（含标题、相似度、路径，供前端展示来源）,
                "context":  实际提供给 LLM 的上下文文本（便于调试与透明化）,
                "question": 原始问题,
            }
        """
        if not question or not str(question).strip():
            raise ValueError("问题不能为空")

        question = str(question).strip()

        # 1) FAISS 检索 Top-K 相关论文
        search_results = self.retriever.search(question, top_k=top_k)

        # 2) 读取 analysis.json 构造上下文
        context = self.context_builder.build(search_results)
        if not context.strip():
            # 检索结果存在但 analysis.json 全部缺失时，明确告知 LLM 无可用信息
            context = "（知识库中没有检索到可用的论文分析信息）"

        # 3) 组装 Prompt
        prompt = USER_PROMPT_TEMPLATE.format(context=context, question=question)

        # 4) 调用 LLM 生成回答
        answer = self.llm_client.chat(prompt, system=SYSTEM_PROMPT)

        return {
            "answer": answer,
            "sources": search_results,
            "context": context,
            "question": question,
        }
