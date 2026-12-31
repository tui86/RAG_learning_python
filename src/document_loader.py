from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import os
import re
from pathlib import Path
from typing import List, Tuple, Optional
from .config import logger

import pypdf
import pymupdf
import pymupdf4llm

from pymupdf4llm.helpers import pymupdf_rag

MIN_CHARS_PER_PAGE = 300   # dưới ngưỡng này nhiều khả năng PDF chuyển đổi lỗi hoặc là PDF quét

class ReadData:
    '''Lớp được dùng để đọc dữ liệu từ các file PDF trong một thư mục, làm sạch văn bản và lưu trữ nội dung đã đọc.'''
    def __init__(self, folder_path: str):
        self.folder_path = Path(folder_path)
        self.all_text: List[str] = []
        self.name_vector: List[str] = []
        self.folder_out_path: str | None = None

    def _clean_text(self, text: str) -> str:
        text = re.sub(r"(?<![.:!?])\n", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def read_pdf(self) -> Tuple[List[str], List[str]]:
        """Đọc tất cả file PDF trong thư mục và trả về nội dung đã làm sạch."""
        all_text: List[str] = []
        name_vector: List[str] = []

        for filename in sorted(os.listdir(self.folder_path)):
            if not filename.endswith(".pdf"):
                continue

            file_path = self.folder_path / filename
            extracted_text = ""
            with open(file_path, "rb") as handle:
                pdf_reader = pypdf.PdfReader(handle)
                for page in pdf_reader.pages:
                    extracted_text += page.extract_text() or ""

            cleaned_text = self._clean_text(extracted_text)
            if cleaned_text:
                all_text.append(cleaned_text)
                name_vector.append(filename)
            logger.info(f"Đã đọc file PDF: {filename}, số ký tự: {len(cleaned_text)}")

        self.all_text = all_text
        self.name_vector = name_vector
        return all_text, name_vector



    def _convert_pdf(self, path: str) -> Tuple[str, str, int, Optional[str]]:
        """Chuyển một file PDF thành Markdown. Hàm chạy trong tiến trình con nên phải là hàm cấp module (để pickle được), và phải tự mở file bên trong tiến trình vì đối tượng Document không chia sẻ được giữa các tiến trình.
        Args:
            path (str): Đường dẫn tới file PDF.
        Returns:
            tuple: (tên file, nội dung Markdown, số trang, thông báo lỗi hoặc None). Lỗi của một file không làm hỏng cả lô.
        """
        doc = None
        try:
            doc = pymupdf.open(path)
            markdown_text = pymupdf_rag.to_markdown(doc, ignore_images=True, ignore_graphics=True)
            return os.path.basename(path), markdown_text, doc.page_count, None
        except Exception as exc:
            return os.path.basename(path), "", 0, f"{type(exc).__name__}: {exc}"
        finally:
            if doc is not None:
                doc.close()


    # --- trong class của bạn ---
    def read_pdf_as_markdown(self, max_workers: Optional[int] = None) -> Tuple[List[str], List[str]]:
        """Đọc PDF thành Markdown để giữ lại cấu trúc tiêu đề cho knowledge graph. Mỗi PDF được chuyển trong một tiến trình riêng (tác vụ tốn CPU nên luồng không nhanh hơn do GIL); kết quả luôn theo thứ tự tên file.
        Args:
            max_workers (int, optional): Số tiến trình tối đa. Mặc định: min(số file, số nhân CPU - 1, 4), tối thiểu 1.
        """
        filenames = [f for f in sorted(os.listdir(self.folder_path)) if f.lower().endswith(".pdf")]
        paths = [str(self.folder_path / f) for f in filenames]
        if not paths:
            return [], []

        workers = max_workers or max(1, min(len(paths), (os.cpu_count() or 1) - 1, 4))
        paths_by_size = sorted(paths, key=os.path.getsize, reverse=True)   # file lớn chạy trước để cân tải
        if workers == 1:
            results = [self._convert_pdf(p) for p in paths_by_size]             # không cần tạo pool
        else:
            with ProcessPoolExecutor(max_workers=workers) as executor:
                results = list(executor.map(self._convert_pdf, paths_by_size))

        converted = {name: (text, pages, error) for name, text, pages, error in results}
        markdown_texts: List[str] = []
        names: List[str] = []
        for filename in filenames:                                          # trả về theo thứ tự tên file như bản cũ
            text, pages, error = converted[filename]
            if error:
                logger.error(f"Không đọc được {filename}: {error}")
                continue
            if not text.strip():
                logger.warning(f"{filename}: Markdown rỗng, bỏ qua")
                continue
            if len(text) / max(1, pages) < MIN_CHARS_PER_PAGE:
                logger.warning(f"{filename}: chỉ {len(text) / max(1, pages):.0f} ký tự/trang, nghi chuyển đổi lỗi hoặc PDF quét")
            markdown_texts.append(text)
            names.append(filename)
            logger.info(f"Đã đọc {filename}: {pages} trang, {len(text):,} ký tự")
        return markdown_texts, names

    def write_text_to_file(self, output_folder: str) -> None:
        """Ghi text đã đọc ra thư mục txt để tiện tra cứu.
        Args:
            output_folder (str): Thư mục đầu ra để lưu các file txt."""
        output_path = Path(output_folder)
        output_path.mkdir(parents=True, exist_ok=True)

        if not self.all_text:
            raise ValueError("Không có dữ liệu để ghi. Hãy gọi read_pdf() trước.")

        for text, name in zip(self.all_text, self.name_vector):
            output_file = output_path / f"{Path(name).stem}.txt"
            output_file.write_text(text, encoding="utf-8")

        self.folder_out_path = str(output_path)

    def write_text_to_markdown(self, input_folder: str, output_folder: str) -> None:
        """Chuyển đổi tất cả file txt trong thư mục đầu vào sang định dạng markdown và lưu vào thư mục đầu ra.
        Args:
            input_folder (str): Thư mục đầu vào chứa các file txt.
            output_folder (str): Thư mục đầu ra để lưu các file markdown."""
        input_path = Path(input_folder)
        output_path = Path(output_folder)
        output_path.mkdir(parents=True, exist_ok=True)

        for txt_file in sorted(input_path.glob("*.pdf")):
            md_text = pymupdf4llm.to_markdown(str(txt_file))
            output_file = output_path / f"{txt_file.stem}.md"
            output_file.write_text(md_text, encoding="utf-8")

        self.folder_out_path = str(output_path)

    def read_out_text(self, folder_out_path: str | None = None):
        '''Đọc tất cả file txt trong thư mục đầu ra và trả về nội dung và tên file.
        Args:
            folder_out_path (str): Thư mục đầu ra chứa các file txt. Nếu không được cung cấp, sẽ sử dụng self.folder_out_path.'''
        if folder_out_path:
            self.folder_out_path = folder_out_path
        if not self.folder_out_path:
            raise ValueError("Chưa chỉ định thư mục đầu ra.")

        files = sorted(Path(self.folder_out_path).glob("*.txt"))
        texts = []
        names = []
        for file in files:
            texts.append(file.read_text(encoding="utf-8"))
            names.append(file.name)
        return texts, names

