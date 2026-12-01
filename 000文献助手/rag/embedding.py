# -*- coding: utf-8 -*-
"""
Embedding 模块
==============
将文本编码为向量，供 FAISS 检索使用。支持三种方式（按优先级自动选择）：

1. Embedding API（HTTP 服务，请求体 {"texts": [...]}，
   兼容响应体 {"embeddings": [...]} / {"vectors": [...]} /
   OpenAI 风格 {"data": [{"embedding": [...]}]}）。
   候选地址按优先级依次探测，先到先得：
       a) 显式传入的 api_url
       b) 宿主机服务器 Embedding 服务（server_config.py 配置 SERVER_HOST 后启用，端口 8001）
       c) 本机 http://localhost:8080/embed

2. SentenceTransformer 本地加载（API 均不可用时自动回退）：
   加载项目根目录下的 Qwen3-Embedding-0.6B 模型目录；
   若未安装 sentence-transformers，则回退到 transformers 原生加载
   （与 get_embedding.py 建库时完全一致的 last_token_pool + L2 归一化，
    保证查询向量与索引向量处于同一向量空间）。

向量空间说明：
   建库时文档向量已做 L2 归一化，FAISS 索引为 IndexFlatIP（内积索引），
   因此"查询向量与文档向量的内积 == 余弦相似度"。
   本模块输出的向量统一做 L2 归一化，保证该等价关系始终成立。
"""

import os

import numpy as np

# Qwen3-Embedding 官方查询指令前缀
# （与模型目录 config_sentence_transformers.json 中 prompts.query 一致）
# 建库时文档侧未加任何前缀；查询侧按官方要求添加该前缀以提升检索质量
QUERY_INSTRUCTION = (
    "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery: "
)

# ===== 预留：宿主机服务器 Embedding 服务（改 server_config.py 的 SERVER_HOST 启用，端口 8001） =====
try:
    import server_config

    SERVER_EMBED_URL = server_config.SERVER_EMBED_URL
except ImportError:  # 独立使用 rag 包、项目根目录不在 sys.path 时，退化为不支持服务器模式
    SERVER_EMBED_URL = ""

DEFAULT_API_URL = "http://localhost:8080/embed"
DEFAULT_MODEL_DIR_NAME = "Qwen3-Embedding-0.6B"


class EmbeddingClient:
    """文本向量化客户端：优先本地 Embedding API，不可用时回退本地模型。"""

    def __init__(
        self,
        api_url: str | None = None,
        model_path: str | None = None,
        use_api: bool | None = None,
        api_timeout: float = 10.0,
        add_query_instruction: bool = True,
    ):
        """
        参数：
            api_url:     显式指定 Embedding API 地址；None（默认）=自动按优先级探测：
                         服务器 8001（已配置时）> 本机 localhost:8080
            model_path:  本地模型目录；默认 <项目根目录>/Qwen3-Embedding-0.6B
            use_api:     True=强制使用 API（均不可用则报错）；
                         False=强制本地模型；None=自动探测（默认）
            api_timeout: API 请求超时（秒）
            add_query_instruction: 查询文本是否添加官方 instruct 前缀；
                                   若 API 服务端已自行处理前缀，可设为 False
        """
        # 项目根目录 = rag 包的上一级目录（由 __file__ 推导，不写死绝对路径）
        self._base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        self.model_path = model_path or os.path.join(self._base_dir, DEFAULT_MODEL_DIR_NAME)
        self.api_timeout = api_timeout
        self.add_query_instruction = add_query_instruction

        # 候选 API 地址（按优先级探测，先到先得）：
        #   1) 显式传入的 api_url
        #   2) 宿主机服务器 Embedding 服务（server_config，端口 8001）
        #   3) 本机 localhost:8080
        candidates = []
        for url in (api_url, SERVER_EMBED_URL, DEFAULT_API_URL):
            if url and url not in candidates:
                candidates.append(url)
        self._api_candidates = candidates

        self._model = None     # 本地模型懒加载缓存
        self._backend = None   # 实际生效的后端："api" / "sentence-transformers" / "transformers"
        self.api_url = None    # 实际选中的 API 地址（本地模型模式为 None）

        # 决定使用哪种后端
        if use_api is True:
            chosen = self._probe_first_available(candidates)
            if chosen is None:
                raise RuntimeError(
                    f"未找到可用的 Embedding API（已尝试：{', '.join(candidates) or '无'}）。"
                    f"请启动服务器/本机 Embedding 服务，或改用本地模型加载方式（use_api=False）。"
                )
            self._use_api = True
            self.api_url = chosen
            self._backend = "api"
        elif use_api is False:
            self._use_api = False
        else:
            # 自动探测：任一候选 API 可用则优先，否则回退本地模型
            chosen = self._probe_first_available(candidates)
            if chosen:
                self._use_api = True
                self.api_url = chosen
                self._backend = "api"
                print(f"[Embedding] 使用 Embedding API：{chosen}")
            else:
                self._use_api = False
                print(
                    f"[Embedding] 未找到可用的 Embedding API"
                    f"（已尝试：{', '.join(candidates) or '无'}），"
                    f"回退到本地模型加载（{self.model_path}）。"
                )

    # ------------------------------------------------------------------
    # API 探测
    # ------------------------------------------------------------------
    def _probe_first_available(self, candidates) -> str | None:
        """依次探测候选 API 地址，返回第一个可用的；全部不可用返回 None。"""
        for url in candidates:
            if self._probe_api(url):
                return url
        return None

    def _probe_api(self, api_url: str) -> bool:
        """探测单个 Embedding API 是否存在（能建立连接即视为存在）。"""
        import requests

        # 请求服务根路径：只要服务在监听端口，无论返回什么状态码都算存在
        base_url = api_url.rsplit("/", 1)[0]
        try:
            requests.get(base_url, timeout=min(self.api_timeout, 3.0))
            return True
        except requests.exceptions.RequestException:
            return False

    # ------------------------------------------------------------------
    # 对外主接口
    # ------------------------------------------------------------------
    def encode(self, texts, is_query: bool = False) -> np.ndarray:
        """
        将文本编码为向量。

        参数：
            texts:    单个字符串或字符串列表
            is_query: 是否为查询文本（查询侧会添加官方 instruct 前缀）
        返回：
            (N, dim) 的 float32 数组，已做 L2 归一化（内积 == 余弦相似度）
        """
        if isinstance(texts, str):
            texts = [texts]
        texts = [str(t) for t in texts]
        if not texts:
            raise ValueError("输入文本列表不能为空")

        # 查询侧添加官方 instruct 前缀（文档侧不加，与建库时保持一致）
        if is_query and self.add_query_instruction:
            texts = [QUERY_INSTRUCTION + t for t in texts]

        if self._use_api:
            vectors = self._encode_via_api(texts)
        else:
            vectors = self._encode_local(texts)

        # 统一 L2 归一化：保证与 IndexFlatIP 索引做内积即等于余弦相似度
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        if vectors.shape[0] != len(texts):
            raise RuntimeError(
                f"Embedding 返回向量数量（{vectors.shape[0]}）与输入文本数（{len(texts)}）不一致"
            )
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0  # 防止零向量除零
        return (vectors / norms).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """编码单个查询，返回 (dim,) 向量（检索入口的便捷方法）。"""
        return self.encode(query, is_query=True)[0]

    @property
    def backend(self) -> str | None:
        """当前实际使用的后端名称（便于日志展示与前端感知）。"""
        return self._backend

    # ------------------------------------------------------------------
    # 方式一：本地 Embedding API
    # ------------------------------------------------------------------
    def _encode_via_api(self, texts) -> np.ndarray:
        """POST {api_url}，请求 {"texts": [...]}，解析响应中的向量。"""
        import requests

        try:
            resp = requests.post(
                self.api_url, json={"texts": texts}, timeout=self.api_timeout
            )
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Embedding API 请求失败（{self.api_url}）：{e}") from e

        if resp.status_code != 200:
            raise RuntimeError(
                f"Embedding API 返回异常状态码 {resp.status_code}：{resp.text[:300]}"
            )

        try:
            data = resp.json()
        except ValueError as e:
            raise RuntimeError(f"Embedding API 返回的不是合法 JSON：{resp.text[:300]}") from e

        # 兼容常见响应格式：
        #   {"embeddings": [[...], ...]}     本系统约定格式
        #   {"vectors": [[...], ...]}        别名
        #   {"data": [{"embedding": [...]}]} OpenAI 风格
        #   [[...], ...]                     纯列表
        embeddings = None
        if isinstance(data, dict):
            if isinstance(data.get("embeddings"), list):
                embeddings = data["embeddings"]
            elif isinstance(data.get("vectors"), list):
                embeddings = data["vectors"]
            elif isinstance(data.get("data"), list):
                embeddings = [item.get("embedding") for item in data["data"]]
        elif isinstance(data, list):
            embeddings = data

        if embeddings is None:
            raise RuntimeError(
                "无法从 Embedding API 响应中解析出向量，"
                "请确认接口返回包含 embeddings 字段（或 OpenAI 风格 data[].embedding）"
            )

        vectors = np.asarray(embeddings, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        if vectors.shape[0] != len(texts):
            raise RuntimeError(
                f"Embedding API 返回向量数量（{vectors.shape[0]}）与输入文本数（{len(texts)}）不一致"
            )
        return vectors

    # ------------------------------------------------------------------
    # 方式二：本地模型加载（SentenceTransformer 优先，transformers 兜底）
    # ------------------------------------------------------------------
    def _load_model(self):
        """懒加载本地模型。"""
        if self._model is not None:
            return self._model

        if not os.path.isdir(self.model_path):
            raise FileNotFoundError(
                f"本地 Embedding 模型目录不存在：{self.model_path}。"
                f"请将 Qwen3-Embedding-0.6B 放到项目根目录，"
                f"或启动本地 Embedding API（{self.api_url}）。"
            )

        # 优先 sentence-transformers（模型目录已含 config_sentence_transformers.json 与 modules.json，
        # 其中 pooling 配置为 lasttoken + Normalize，与建库逻辑一致）
        try:
            import sentence_transformers  # noqa: F401

            print(f"[Embedding] 使用 sentence-transformers 加载本地模型：{self.model_path}")
            self._model = sentence_transformers.SentenceTransformer(self.model_path)
            self._backend = "sentence-transformers"
        except ImportError:
            # sentence-transformers 未安装：退回 transformers 原生加载，
            # 池化方式与 get_embedding.py 建库时完全一致（last_token_pool + L2 归一化）
            print(f"[Embedding] 未安装 sentence-transformers，使用 transformers 加载本地模型：{self.model_path}")
            self._model = self._load_transformers()
            self._backend = "transformers"
        return self._model

    def _load_transformers(self):
        """transformers 原生加载 Qwen3-Embedding-0.6B（与建库脚本 get_embedding.py 一致）。"""
        import torch
        from transformers import AutoModel, AutoTokenizer

        # Qwen3-Embedding 官方要求左侧填充（last_token_pool 依赖此约定）
        tokenizer = AutoTokenizer.from_pretrained(self.model_path, padding_side="left")
        model = AutoModel.from_pretrained(self.model_path, dtype=torch.float32)
        model.eval()
        return {"tokenizer": tokenizer, "model": model, "torch": torch}

    def _encode_local(self, texts) -> np.ndarray:
        """本地模型编码入口。"""
        model = self._load_model()

        if self._backend == "transformers":
            return self._encode_with_transformers(model, texts)

        # sentence-transformers 路径：模型自带 lasttoken 池化 + Normalize 模块
        # 不同版本参数略有差异，失败时退化为最简调用
        try:
            vectors = model.encode(
                texts,
                batch_size=8,
                show_progress_bar=False,
                normalize_embeddings=False,
                convert_to_numpy=True,
            )
        except TypeError:
            vectors = model.encode(texts, batch_size=8, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)

    @staticmethod
    def _encode_with_transformers(model, texts) -> np.ndarray:
        """
        transformers 编码流程，与 get_embedding.py 建库时完全一致：
        last_token_pool + L2 归一化，保证查询向量与索引向量同空间。
        """
        import torch
        import torch.nn.functional as F

        tokenizer, net = model["tokenizer"], model["model"]

        def last_token_pool(last_hidden_states, attention_mask):
            left_padding = attention_mask[:, -1].sum() == attention_mask.shape[0]
            if left_padding:
                return last_hidden_states[:, -1]
            sequence_lengths = attention_mask.sum(dim=1) - 1
            batch_size = last_hidden_states.shape[0]
            return last_hidden_states[
                torch.arange(batch_size, device=last_hidden_states.device), sequence_lengths
            ]

        all_embeddings = []
        with torch.no_grad():
            for i in range(0, len(texts), 8):
                batch = texts[i:i + 8]
                batch_dict = tokenizer(
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=8192,
                    return_tensors="pt",
                ).to(net.device)
                outputs = net(**batch_dict)
                embeddings = last_token_pool(outputs.last_hidden_state, batch_dict["attention_mask"])
                embeddings = F.normalize(embeddings, p=2, dim=1)
                all_embeddings.append(embeddings.cpu().numpy().astype(np.float32))
        return np.concatenate(all_embeddings, axis=0)
