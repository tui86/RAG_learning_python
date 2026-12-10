from __future__ import annotations

import hashlib
import os
import pickle
import re
import math
from typing import List, Tuple

import chromadb
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer
from pathlib import Path

from .config import logger



class HybridRetriever:
    '''Lớp để quản lý việc truy xuất thông tin từ cơ sở dữ liệu vector, kết hợp giữa dense retrieval (Chroma DB) và sparse retrieval (BM25).'''
    BM25_CACHE_VERSION = 2

    def __init__(self, db_path: str, pickle_path: str | None = None):
        self.db_path = db_path
        self.pickle_path = pickle_path or os.path.join(db_path, "bm25_cache.pkl")
        self.model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        self.rerank = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        self.client = chromadb.PersistentClient(path=self.db_path)
        self.collection = self.client.get_or_create_collection(
            name="rag_knowledge_base",
            metadata={"hnsw:space": "cosine"},
        )
        self.bm25 = None
        self.all_ids: List[str] = []
        self.name_vector: List[str] = []

    @staticmethod
    def _generate_chunk_id(chunk_text: str) -> str:
        '''Tạo một ID duy nhất cho mỗi chunk dựa trên hash SHA-256 của nội dung chunk.'''
        return hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()

    def _load_cache(self) -> bool:
        '''Tải cache BM25 từ file pickle nếu tồn tại. Trả về True nếu tải thành công, False nếu không có cache.'''
        if not os.path.exists(self.pickle_path):
            return False
        with open(self.pickle_path, "rb") as handle:
            cache_data = pickle.load(handle)
        if cache_data.get("version") != self.BM25_CACHE_VERSION:
            return False

        self.bm25 = cache_data.get("bm25")
        self.all_ids = cache_data.get("all_ids", [])
        self.name_vector = cache_data.get("name_vector", [])
        return (
            self.bm25 is not None
            and len(self.all_ids) == self.collection.count()
            and len(self.name_vector) == len(self.all_ids)
        )

    def _save_cache(self) -> None:
        '''Lưu cache BM25 vào file pickle để sử dụng lại sau này.'''
        os.makedirs(os.path.dirname(self.pickle_path), exist_ok=True)
        with open(self.pickle_path, "wb") as handle:
            pickle.dump(
                {
                    "version": self.BM25_CACHE_VERSION,
                    "bm25": self.bm25,
                    "all_ids": self.all_ids,
                    "name_vector": self.name_vector,
                },
                handle,
            )

    def _rebuild_bm25(self) -> None:
        records = self.collection.get(include=["documents", "metadatas"])
        ids = records.get("ids", [])
        documents = records.get("documents") or []
        metadatas = records.get("metadatas") or [{} for _ in ids]

        if len(ids) != len(documents) or len(ids) != len(metadatas):
            raise ValueError("ChromaDB trả về số ID, documents và metadatas không khớp.")

        tokenized_corpus = [re.findall(r"\w+", document.lower()) for document in documents]
        self.all_ids = list(ids)
        self.name_vector = [metadata.get("source", "Unknown") for metadata in metadatas]
        self.bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

    @staticmethod
    def __sigmoid(x: float) -> float [0.0, 1.0]:
        if x < -100:
            return 0.0
        if x > 100:
            return 1.0
        return 1/(1 + math.exp(-x))

    def select_by_largest_gap(self, scored_results: List[Tuple], k_min: int, final_top_k:int , min_gap: float = 0.08):
        """
        Lọc các chunks dựa trên phương pháp percentile-based selection.
        Args:
            scored_results: Danh sách các tuples (score, chunk_text, metadata) đã được sắp xếp theo score giảm dần.
            k_min: Số lượng chunks tối thiểu để trả về.
            final_top_k: Số lượng chunks tối đa để trả về.
            min_gap: Ngưỡng khoảng cách lớn nhất giữa các điểm số liên tiếp để xác định điểm cắt.
        Returns:
            Danh sách các tuples (score, chunk_text, metadata) đã được lọc dựa trên khoảng cách lớn nhất.
        """
        if not scored_results:
            return []

        limit = min(len(scored_results), final_top_k)
        candidates = scored_results[:limit]

        if len(candidates) <= k_min:
            return candidates

        scores = [item[0] for item in candidates]

        gaps = [
            scores[i] - scores[i + 1]
            for i in range(len(scores) - 1)
        ]

        valid_gaps = [(gap, i) for i, gap in enumerate(gaps) if i + 1 >= k_min and gap >= min_gap]

        if not valid_gaps:
            return candidates

        largest_gap, gap_index = max(valid_gaps)

        keep_count = gap_index + 1

        return candidates[:keep_count]

    def build_index(self, chunks: List[str], sources: List[str]) -> None:
        '''Xây dựng chỉ mục vector từ các chunks và lưu vào Chroma DB, đồng thời cập nhật cache BM25.
        Args:
            chunks: Danh sách các chunks văn bản.
            sources: Danh sách các nguồn tương ứng với từng chunk.
        '''

        existing_ids = set(self.collection.get()["ids"]) if self.collection.count() > 0 else set()
        ids: List[str] = []
        unique_chunks: List[str] = []
        unique_sources: List[str] = []

        for chunk, source in zip(chunks, sources):
            normalized_chunk = chunk.encode("utf-16", errors="surrogatepass").decode(
                "utf-16", errors="replace"
            )
            chunk_id = self._generate_chunk_id(normalized_chunk)
            if chunk_id in existing_ids:
                continue
            existing_ids.add(chunk_id)
            unique_chunks.append(normalized_chunk)
            unique_sources.append(source)
            ids.append(chunk_id)

        if ids:
            embeddings = self.model.encode(unique_chunks)
            metadatas = [{"source": src, "chunk_id": idx + 1} for idx, src in enumerate(unique_sources)]
            BATCH_SIZE = 1000
            for embed_batch, chunk_batch, meta_batch, id_batch in zip(
                [embeddings[i:i + BATCH_SIZE] for i in range(0, len(embeddings), BATCH_SIZE)],
                [unique_chunks[i:i + BATCH_SIZE] for i in range(0, len(unique_chunks), BATCH_SIZE)],
                [metadatas[i:i + BATCH_SIZE] for i in range(0, len(metadatas), BATCH_SIZE)],
                [ids[i:i + BATCH_SIZE] for i in range(0, len(ids), BATCH_SIZE)],
            ):
                self.collection.add(
                    embeddings=embed_batch,
                    documents=chunk_batch,
                    metadatas=meta_batch,
                    ids=id_batch,
                )
        else:
            logger.info("Không có chunk mới để thêm vào kho vector")

        self._rebuild_bm25()
        self._save_cache()
        if ids:
            logger.info("Đã lưu trữ chunks vào Chroma DB")

    def build_index_with_chunks_file(self, chunks_file: str) -> None:
        '''Xây dựng chỉ mục vector từ file pickle chứa chunks và sources.
        Args:
            chunks_file: Đường dẫn đến file pickle chứa dữ liệu chunks và sources.'''
        if not os.path.exists(chunks_file):
            raise FileNotFoundError(f"File {chunks_file} không tồn tại.")
        with open(chunks_file, "rb") as f:
            data = pickle.load(f)
        chunks = data.get("chunks", [])
        sources = data.get("sources", [])
        self.build_index(chunks, sources)

    def load_index(self) -> None:
        '''Tải chỉ mục từ Chroma DB và cache BM25 nếu tồn tại.'''
        if self.collection.count() == 0:
            self.bm25 = None
            self.all_ids = []
            self.name_vector = []
            logger.info("Chưa có cache, sẽ tạo index khi dữ liệu được cung cấp")
            return

        if self._load_cache():
            logger.info("Đã tải cache và index từ Chroma DB")
            return

        self._rebuild_bm25()
        self._save_cache()
        logger.info("Đã tạo lại cache BM25 từ documents trong Chroma DB")

    def retriever(self, question: str, top_k: int = 15, final_top_k: int = 10, k_min: int = 2, rrf_k: int = 60, score_percentile: float = 0.75) -> str:
        """
        Retriever sử dụng percentile-based selection để chọn chunks tốt nhất.
        
        Args:
            question: Câu hỏi cần trả lời
            top_k: Số lượng ứng viên tối đa để rerank
            final_top_k: Số lượng chunks tối đa để trả về
            k_min: Số lượng chunks tối thiểu để trả về
            rrf_k: Tham số RRF fusion
            score_percentile: Ngưỡng percentile (0-1) để giữ lại chunks. Default: 0.75 (giữ top 75%)
        """
        if self.collection.count() == 0:
            return ""

        # Lấy kết quả từ dense và sparse retrieval
        dense_query = self.model.encode([question]).tolist()
        dense_results = self.collection.query(query_embeddings=dense_query, n_results=top_k)
        dense_ids = dense_results["ids"][0]

        # Lấy kết quả từ sparse retrieval (BM25)
        tokenized_question = re.findall(r"\w+", question.lower())
        sparse_scores = self.bm25.get_scores(tokenized_question) if self.bm25 is not None else np.zeros(len(self.all_ids))
        sparse_indices = np.argsort(sparse_scores)[::-1][:top_k].tolist()
        sparse_ids = [self.all_ids[i] for i in sparse_indices if i < len(self.all_ids)]

        # Kết hợp kết quả dense và sparse retrieval bằng Reciprocal Rank Fusion (RRF)
        dense_rank = {idx: rank + 1 for rank, idx in enumerate(dense_ids)}
        sparse_rank = {idx: rank + 1 for rank, idx in enumerate(sparse_ids)}

        # Tính điểm RRF cho tất cả các ứng viên
        all_candidates = set(dense_rank.keys()).union(set(sparse_rank.keys()))
        score_rrf: dict[str, float] = {}
        for idx in all_candidates:
            score = 0.0
            if idx in dense_rank:
                score += 1 / (rrf_k + dense_rank[idx])
            if idx in sparse_rank:
                score += 1 / (rrf_k + sparse_rank[idx])
            score_rrf[idx] = score

        # Sắp xếp các ứng viên theo điểm RRF và lấy thông tin từ Chroma DB
        fused_ids = sorted(score_rrf.keys(), key=lambda item: score_rrf[item], reverse=True)
        db_records = self.collection.get(ids=fused_ids)
        candidate_chunks = db_records.get("documents", [])
        candidate_metadatas = db_records.get("metadatas", [])

        if not candidate_chunks:
            return ""

        # Rerank các ứng viên bằng CrossEncoder
        cross_inputs = [[question, chunk] for chunk in candidate_chunks]
        cross_scores = self.rerank.predict(cross_inputs)
        cross_result = [self.__sigmoid(score) for score in cross_scores]
        scored_results = sorted(
            zip(cross_result, candidate_chunks, candidate_metadatas),
            key=lambda item: item[0],
            reverse=True,
        )

        # Lọc các chunks dựa trên percentile-based selection
        logger.info("Scored results: %s", scored_results)
        
        best_chunks = self.select_by_largest_gap(scored_results, k_min, final_top_k)

        formatted_context = []
        for score, chunk_text, meta in best_chunks:
            source = meta.get("source", "Unknown")
            formatted_context.append(f"[Nguồn: {source}]\n{chunk_text}")
        return "\n\n---\n\n".join(formatted_context)
