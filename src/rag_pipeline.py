from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from .config import logger
from .document_loader import ReadData
from .generator import QueryGenerator
from .retriever import HybridRetriever
from .text_splitter import TextSplitter
from .graphRAG import GraphRAGManager

from . import cleanbook

GLOBAL_KEYWORDS = ["tóm tắt", "chủ đề chính", "tổng quan", "toàn bộ", "xuyên suốt", "cấu trúc cuốn sách"]

class RAG_System:
    '''Lớp quản lý toàn bộ hệ thống RAG (Retrieval-Augmented Generation), bao gồm việc nạp tài liệu, truy vấn và quản lý đồ thị tri thức.'''
    def __init__(self, data_dir: str = "data", db_path: str | None = None):
        self.data_dir = Path(data_dir)
        self.db_path = Path(db_path or self.data_dir / "rag_vector_db")
        self.db_path.mkdir(parents=True, exist_ok=True)
        self.retriever = HybridRetriever(str(self.db_path), str(self.data_dir / "bm25_cache.pkl"))
        self.generator = QueryGenerator()
        self.text_splitter = TextSplitter()
        self.loader = ReadData(str(self.data_dir / "papers"))
        self.graphRAG = GraphRAGManager(generator=self.generator)
        self.chunks_file = self.data_dir / "chunks.pkl"

    def ingest_documents(self, folder_path: str | None = None, create_knowledge_graph: bool = False) -> None:
        '''Thêm tài liệu vào hệ thống RAG, bao gồm đọc PDF, tách văn bản, xây dựng chỉ mục và (tùy chọn) xây dựng đồ thị tri thức.
        Args:
            folder_path: str | None - Đường dẫn đến thư mục chứa các file PDF. Nếu None, sử dụng thư mục mặc định.
            create_knowledge_graph: bool - Nếu True, xây dựng đồ thị tri thức từ các chunks đã tách. Mặc định là False.
            '''
        if self.chunks_file.exists():
            logger.info(f"tồn tại chunk file, sử dụng file này.")
            loader = self.loader if folder_path is None else ReadData(folder_path)
            self.retriever.build_index_with_chunks_file(str(self.chunks_file))
            logger.info(f"Đã nạp chunks từ file {self.chunks_file} vào Chroma DB")
            texts, names = loader.read_pdf_as_markdown()
            texts = [cleanbook.clean_markdown(text, name) for text, name in zip(texts, names)]
            chunks, sources = self.text_splitter.split_markdown(texts, names, self.graphRAG)
        else:
            loader = self.loader if folder_path is None else ReadData(folder_path)
            texts, names = loader.read_pdf_as_markdown(max_workers=4)
            texts = [cleanbook.clean_markdown(text, name) for text, name in zip(texts, names)]
            chunks, sources = self.text_splitter.split_texts(texts, names)
            self.retriever.build_index(chunks, sources)
            chunks, sources = self.text_splitter.split_markdown(texts, names, self.graphRAG, split_book=True)
        if create_knowledge_graph:
            self.graphRAG.build_knowledge_graph(chunks, sources)
        logger.info("Đã ingest tài liệu vào hệ thống RAG")

    def query(self, question: str, mode: str = 'local') -> dict:
        '''Xử lý câu hỏi từ người dùng, xác định chế độ (toàn cục hoặc cục bộ), và trả về câu trả lời cùng với ngữ cảnh.'''
        if mode == 'global':
            standalone_query = self.generator._get_standalone_query(question)
            answer, context = self.graphRAG.global_search_answer(question=standalone_query)
        elif mode == 'local':
            standalone_query = self.generator._get_standalone_query(question)
            context = self.retriever.retriever(standalone_query)
            answer = self.generator.generate_answer(question, context)
        else:
            raise ValueError("mode không tồn tại")
        return {"answer": answer, "documents": [context]}

    def run_terminal(self) -> None:
        '''Chạy hệ thống RAG trong chế độ terminal, cho phép người dùng nhập câu hỏi và nhận câu trả lời.'''
        self.retriever.load_index()
        while True:
            user_question = input("Nhập câu hỏi của bạn (hoặc 'exit' để thoát): ")
            User_mode = input("Chọn chế độ (global/local): ").strip().lower()
            if user_question.lower() == "exit":
                break
            result = self.query(user_question, mode=User_mode)
            print(f"Câu trả lời: {result['answer']}")
