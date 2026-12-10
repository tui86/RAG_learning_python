# Tên dự án: rag_project 

            Mô tả dự án: # RAG Project

Hệ thống hỏi đáp tài liệu PDF sử dụng kiến trúc **Retrieval-Augmented Generation (RAG)**. Dự án kết hợp truy xuất dense bằng ChromaDB, truy xuất sparse bằng BM25, mô hình Gemini để sinh câu trả lời và GraphRAG để xử lý các câu hỏi mang tính tổng quan.

## Tính năng

- Đọc và làm sạch nhiều file PDF trong `data/papers/`.
- Chia văn bản thành các đoạn nhỏ để lập chỉ mục.
- Hybrid retrieval: kết hợp ChromaDB và BM25.
- Trả lời câu hỏi cục bộ dựa trên các đoạn văn bản liên quan.
- Xây dựng knowledge graph bằng Ollama và hỗ trợ global search.
- Lưu lịch sử hội thoại vào MongoDB.
- Cung cấp giao diện web FastAPI và chế độ hỏi đáp trên terminal.

## Kiến trúc

```text
PDF files
   |
   v
ReadData -> TextSplitter -> HybridRetriever
                                  |
                                  v
                         ChromaDB + BM25
                                  |
                                  v
                         QueryGenerator
                         (Gemini / Ollama)
                                  |
                                  v
                         FastAPI web UI
```

Các module chính:

| Đường dẫn | Vai trò |
| --- | --- |
| `src/document_loader.py` | Đọc và làm sạch PDF |
| `src/text_splitter.py` | Chia văn bản thành chunks |
| `src/retriever.py` | Lập chỉ mục và hybrid retrieval |
| `src/generator.py` | Dịch câu hỏi, sinh câu trả lời và trích xuất triplets |
| `src/graphRAG.py` | Xây dựng và truy vấn knowledge graph |
| `src/rag_pipeline.py` | Điều phối toàn bộ pipeline RAG |
| `database/chat_history.py` | Lưu lịch sử chat vào MongoDB |
| `web/UI.py` | API FastAPI và giao diện web |

## Yêu cầu

- Python 3.10 trở lên
- MongoDB đang hoạt động hoặc MongoDB Atlas
- API key của Google Gemini cho chức năng sinh câu trả lời
- Ollama và model `qwen2.5` nếu sử dụng GraphRAG

## Cài đặt

```powershell
git clone <repository-url>
cd rag_project
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Nếu PowerShell chặn việc kích hoạt môi trường ảo, chạy trong phiên hiện tại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

## Cấu hình môi trường

Tạo file `.env` ở thư mục gốc hoặc tạo file bên ngoài rồi trỏ tới nó bằng `RAG_ENV_FILE`:

```env
DATABASE=mongodb://localhost:27017/
GOOGLE_API_KEY=your_google_api_key
LOG_FILE=rag_project.log
```

Không commit file chứa secret. Code mặc định tìm file cấu hình tại `D:\secrets\.env`; có thể ghi đè bằng:

```powershell
$env:RAG_ENV_FILE = "D:\path\to\.env"
```

## Chuẩn bị dữ liệu và lập chỉ mục

Đặt các file PDF cần hỏi đáp vào `data/papers/`. Có thể ingest dữ liệu bằng Python:

```powershell
python -c "from src.rag_pipeline import RAG_System; rag = RAG_System(data_dir='data'); rag.ingest_documents()"
```

Để đồng thời xây dựng knowledge graph:

```powershell
python -c "from src.rag_pipeline import RAG_System; rag = RAG_System(data_dir='data'); rag.ingest_documents(create_knowledge_graph=True)"
```

Index ChromaDB, BM25 cache, graph cache và log sẽ được tạo trong `data/` và đã được thêm vào `.gitignore`.

## Chạy ứng dụng

### Giao diện web

```powershell
python rag_web.py
```

Mở [http://127.0.0.1:8000](http://127.0.0.1:8000). Một số endpoint:

- `GET /api/health`: kiểm tra trạng thái hệ thống.
- `GET /api/test`: kiểm tra khởi tạo RAG.
- `POST /api/chat`: gửi câu hỏi với `question`, `mode`, tùy chọn `session_id` và `user_id`.

Ví dụ request:

```json
{
  "question": "Nội dung chính của tài liệu là gì?",
  "mode": "local"
}
```

`mode` nhận `local` cho truy vấn theo chunks hoặc `global` cho truy vấn dựa trên knowledge graph.

### Terminal

```powershell
python main.py
```

Nhập câu hỏi rồi nhập `exit` để thoát.

## Kiểm thử

```powershell
python -m unittest discover -s tests -p "test_*.py"
```

## Lưu ý bảo mật

- Không ghi API key hoặc chuỗi kết nối MongoDB trực tiếp vào source code.
- Nếu credential từng được commit hoặc chia sẻ, hãy thu hồi và tạo credential mới.
- Dữ liệu PDF trong `data/papers/` có thể chứa nội dung riêng tư; kiểm tra chính sách dữ liệu trước khi đưa lên repository. 

            Các file trong dự án: ['rag_project/build.py', 'rag_project/main.py', 'rag_project/only_one_use.py', 'rag_project/rag_web.py', 'rag_project/database/chat_history.py', 'rag_project/legacy/graphRAG.py', 'rag_project/src/config.py', 'rag_project/src/document_loader.py', 'rag_project/src/generator.py', 'rag_project/src/graphRAG.py', 'rag_project/src/rag_pipeline.py', 'rag_project/src/retriever.py', 'rag_project/src/text_splitter.py', 'rag_project/src/__init__.py', 'rag_project/tests/query_data_test.py', 'rag_project/tests/test_env.py', 'rag_project/tests/test_graph.py', 'rag_project/tests/test_graph_rag.py', 'rag_project/tests/translate.py', 'rag_project/web/UI.py'] 

            Chỉ đọc: False 
## Tên file: rag_project/build.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: ['build'] 

            Chỉ đọc: False 
#### Tên hàm: build 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
## Tên file: rag_project/main.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: ['main'] 

            Chỉ đọc: False 
#### Tên hàm: main 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
## Tên file: rag_project/only_one_use.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: ['main'] 

            Chỉ đọc: False 
#### Tên hàm: main 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
## Tên file: rag_project/rag_web.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/database/chat_history.py 

            Mô tả file: None 

            Các class trong file: ['ChatHistory'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: ChatHistory 

            Mô tả lớp: Lớp quản lí dữ liệu từ MongoDB. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', 'create_new_session', 'add_message', 'get_chat_history', 'get_all_sessions'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: create_new_session 

                Decorator: [] 

                Mô tả hàm: Tạo một phiên chat (session) mới và trả về session_id.
Args:
    user_id (str): ID của người dùng tạo phiên chat. Mặc định là 'default_user' nếu không được cung cấp.
Returns:
    session_id (str): session_id của phiên chat mới được tạo. 

                Chỉ đọc: False 
#### Tên hàm: add_message 

                Decorator: [] 

                Mô tả hàm: Thêm một tin nhắn (của 'user' hoặc 'model') vào một phiên chat đã tồn tại.
Sử dụng toán tử $push của MongoDB để chỉ cập nhật mảng 'messages', không ghi đè toàn bộ document.
Args:
    session_id (str): ID của phiên chat cần thêm tin nhắn.
    role (str): Vai trò của người gửi tin nhắn ('user' hoặc 'model').
    text (str): Nội dung tin nhắn. 

                Chỉ đọc: False 
#### Tên hàm: get_chat_history 

                Decorator: [] 

                Mô tả hàm: Truy xuất lịch sử chat của một phiên (session_id).
Trả về `limit` tin nhắn gần nhất để nạp vào Context Window của LLM.
Args:
    session_id (str): ID của phiên chat cần truy xuất.
    limit (int): Số lượng tin nhắn gần nhất cần lấy. Mặc định là 10.
Returns:
    sessions (list): Danh sách các tin nhắn gần nhất, mỗi tin nhắn là một dict với các trường 'role', 'text', và 'timestamp'. 

                Chỉ đọc: False 
#### Tên hàm: get_all_sessions 

                Decorator: [] 

                Mô tả hàm: Lấy danh sách các phiên chat của một user để hiển thị trên UI (như sidebar của ChatGPT)

user_id: ID của người dùng cần truy xuất các phiên chat. 

                Chỉ đọc: False 
## Tên file: rag_project/legacy/graphRAG.py 

            Mô tả file: None 

            Các class trong file: ['GraphRAGManager'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: GraphRAGManager 

            Mô tả lớp: Lớp quản lý đồ thị tri thức cho các tác vụ RAG (Retrieval-Augmented Generation). 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', '_read_graph', '_write_graph', 'is_graph_built', 'build_knowledge_graph', 'global_search_answer'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _read_graph 

                Decorator: [] 

                Mô tả hàm: Đọc đồ thị tri thức và các tóm tắt cộng đồng từ file pickle. 

                Chỉ đọc: False 
#### Tên hàm: _write_graph 

                Decorator: [] 

                Mô tả hàm: Ghi đồ thị tri thức và các tóm tắt cộng đồng vào file pickle. 

                Chỉ đọc: False 
#### Tên hàm: is_graph_built 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem đồ thị tri thức đã được xây dựng và lưu vào cache hay chưa. 

                Chỉ đọc: False 
#### Tên hàm: build_knowledge_graph 

                Decorator: [] 

                Mô tả hàm: Xây dựng đồ thị tri thức từ các chunks và lưu vào cache. 

                Chỉ đọc: False 
#### Tên hàm: global_search_answer 

                Decorator: [] 

                Mô tả hàm: Trả lời các câu hỏi tóm tắt toàn bộ tài liệu dựa trên các Community Summaries. 

                Chỉ đọc: False 
## Tên file: rag_project/src/config.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: ['configure_logging', 'get_env'] 

            Chỉ đọc: False 
#### Tên hàm: configure_logging 

                Decorator: [] 

                Mô tả hàm: Configure logging for the application. 

                Chỉ đọc: False 
#### Tên hàm: get_env 

                Decorator: [] 

                Mô tả hàm: Get an environment variable value, returning a default if not found. 

                Chỉ đọc: False 
## Tên file: rag_project/src/document_loader.py 

            Mô tả file: None 

            Các class trong file: ['ReadData'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: ReadData 

            Mô tả lớp: Lớp được dùng để đọc dữ liệu từ các file PDF trong một thư mục, làm sạch văn bản và lưu trữ nội dung đã đọc. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', '_clean_text', 'read_pdf', 'read_pdf_as_markdown', 'write_text_to_file', 'write_text_to_markdown', 'read_out_text'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _clean_text 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: read_pdf 

                Decorator: [] 

                Mô tả hàm: Đọc tất cả file PDF trong thư mục và trả về nội dung đã làm sạch. 

                Chỉ đọc: False 
#### Tên hàm: read_pdf_as_markdown 

                Decorator: [] 

                Mô tả hàm: Đọc PDF thành Markdown để giữ lại cấu trúc tiêu đề cho knowledge graph. 

                Chỉ đọc: False 
#### Tên hàm: write_text_to_file 

                Decorator: [] 

                Mô tả hàm: Ghi text đã đọc ra thư mục txt để tiện tra cứu.
Args:
    output_folder (str): Thư mục đầu ra để lưu các file txt. 

                Chỉ đọc: False 
#### Tên hàm: write_text_to_markdown 

                Decorator: [] 

                Mô tả hàm: Chuyển đổi tất cả file txt trong thư mục đầu vào sang định dạng markdown và lưu vào thư mục đầu ra.
Args:
    input_folder (str): Thư mục đầu vào chứa các file txt.
    output_folder (str): Thư mục đầu ra để lưu các file markdown. 

                Chỉ đọc: False 
#### Tên hàm: read_out_text 

                Decorator: [] 

                Mô tả hàm: Đọc tất cả file txt trong thư mục đầu ra và trả về nội dung và tên file.
Args:
    folder_out_path (str): Thư mục đầu ra chứa các file txt. Nếu không được cung cấp, sẽ sử dụng self.folder_out_path. 

                Chỉ đọc: False 
## Tên file: rag_project/src/generator.py 

            Mô tả file: None 

            Các class trong file: ['LocalTranslator', 'QueryGenerator'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: LocalTranslator 

            Mô tả lớp: None 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', 'translate'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: translate 

                Decorator: [] 

                Mô tả hàm: Dịch văn bản từ Tiếng Việt sang Tiếng Anh sử dụng mô hình dịch cục bộ.
Args:
    text: Văn bản Tiếng Việt cần dịch sang Tiếng Anh.
Returns:
    Dịch văn bản sang Tiếng Anh. Nếu có lỗi, trả về chuỗi rỗng. 

                Chỉ đọc: False 
### Tên Lớp: QueryGenerator 

            Mô tả lớp: Lớp dùng để tạo các truy vấn và câu trả lời độc lập bằng cách sử dụng các mô hình ngôn ngữ lớn (LLM) và quản lý lịch sử trò chuyện. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', '_start_chat_history', '_translate_question', '_get_standalone_query', 'generate_answer', 'extract_triplets_from_chunk', 'summary_nodes', 'graph_search_answer'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _start_chat_history 

                Decorator: [] 

                Mô tả hàm: Bắt đầu một phiên chat mới hoặc tiếp tục phiên cũ
Args:
    session_id (str): ID của phiên chat hiện tại. Nếu không được cung cấp, sẽ tạo một phiên mới. 

                Chỉ đọc: False 
#### Tên hàm: _translate_question 

                Decorator: [] 

                Mô tả hàm: Dịch câu hỏi từ Tiếng Việt sang Tiếng Anh. Nếu có lỗi, trả về câu hỏi gốc.
Args:
    question: Câu hỏi Tiếng Việt cần dịch sang Tiếng Anh.
Returns:
    Câu hỏi đã được dịch sang Tiếng Anh. Nếu có lỗi, trả về câu hỏi gốc. 

                Chỉ đọc: False 
#### Tên hàm: _get_standalone_query 

                Decorator: [] 

                Mô tả hàm: Tạo câu hỏi độc lập từ câu hỏi mới và lịch sử trò chuyện hiện tại.
Args:
    question: Câu hỏi mới từ người dùng.
Returns:
    Câu hỏi độc lập đã được tạo ra. Nếu không thể tạo, trả về câu hỏi gốc. 

                Chỉ đọc: False 
#### Tên hàm: generate_answer 

                Decorator: [] 

                Mô tả hàm: Tạo câu trả lời dựa trên câu hỏi và ngữ cảnh, đồng thời lưu lịch sử trò chuyện.
Args:
    question: Câu hỏi từ người dùng.
    context: Ngữ cảnh liên quan đến câu hỏi, có thể là tóm tắt tri thức hoặc thông tin từ tài liệu.
Returns:
    Câu trả lời được tạo ra. Nếu có lỗi, trả về thông báo lỗi. 

                Chỉ đọc: False 
#### Tên hàm: extract_triplets_from_chunk 

                Decorator: [] 

                Mô tả hàm: Dùng LLM để rút trích các cặp (Subject - Predicate - Object) từ đoạn văn.
Args:
    chunk_text: Đoạn văn bản cần trích xuất các cặp quan hệ.
Returns:
    Danh sách các cặp quan hệ dưới dạng dict với các trường 'source', 'relation', và 'target'. Nếu không tìm thấy, trả về danh sách rỗng. 

                Chỉ đọc: False 
#### Tên hàm: summary_nodes 

                Decorator: [] 

                Mô tả hàm: Tóm tắt nội dung section cùng các mối quan hệ đã trích xuất.
Args:
    edges_text: Chuỗi chứa các mối quan hệ giữa các nodes trong section.
Returns:
    Chuỗi tóm tắt nội dung section. Nếu không thể tóm tắt, trả về chuỗi rỗng. 

                Chỉ đọc: False 
#### Tên hàm: graph_search_answer 

                Decorator: [] 

                Mô tả hàm: Tạo câu trả lời tổng hợp dựa trên các tóm tắt tri thức từ toàn bộ cuốn sách.
Args:
    question: Câu hỏi tổng quan từ người dùng.
    summaries_text: Chuỗi chứa các tóm tắt tri thức từ các cụm tri thức trong sách.
Returns:
    Câu trả lời tổng hợp được tạo ra. Nếu có lỗi, trả về thông báo lỗi. 

                Chỉ đọc: False 
## Tên file: rag_project/src/graphRAG.py 

            Mô tả file: None 

            Các class trong file: ['GraphRAGManager'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: GraphRAGManager 

            Mô tả lớp: Lớp quản lý đồ thị tri thức cho các tác vụ RAG (Retrieval-Augmented Generation). 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', '_create_constraint', '_stable_id', '_create_elements', '_create_section_summary', '_create_legacy_elements', '_create_legacy_summary', '_read_graph', '_write_graph', '_check_book_exists', 'convert_pkl_to_neo', '_normalize_text', 'get_context_from_neo4j', 'generator_extracted_entities', 'build_knowledge_graph', 'global_search_answer', '_register_shutdown', 'close', '__del__'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _create_constraint 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _stable_id 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo một ID ổn định bằng cách băm các phần tử đầu vào.
Args:
    *parts: Các phần tử chuỗi để tạo ID.
Returns:
    str: ID ổn định được tạo ra từ các phần tử đầu vào. 

                Chỉ đọc: False 
#### Tên hàm: _create_elements 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo các nút và quan hệ trong Neo4j dựa trên dữ liệu đồ thị tri thức đã được chuẩn bị.
Args:
    tx: Transaction object để thực hiện các truy vấn Neo4j.
    graph_data: Dữ liệu đồ thị tri thức đã được chuẩn bị, bao gồm các nút và quan hệ. 

                Chỉ đọc: False 
#### Tên hàm: _create_section_summary 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo nút Summary và quan hệ HAS_SUMMARY giữa Section và Summary.
Args:
    tx: Transaction object để thực hiện các truy vấn Neo4j.
    section_id: ID của Section mà Summary thuộc về.
    summary: Dict chứa thông tin Summary, bao gồm 'summary_id', 'text', và 'model_version'. 

                Chỉ đọc: False 
#### Tên hàm: _create_legacy_elements 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo các nút Entity và quan hệ RELATED_TO giữa các Entity từ dữ liệu legacy. 

                Chỉ đọc: False 
#### Tên hàm: _create_legacy_summary 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo các nút Summary và quan hệ HAS_SUMMARY giữa Entity và Summary từ dữ liệu legacy. 

                Chỉ đọc: False 
#### Tên hàm: _read_graph 

                Decorator: [] 

                Mô tả hàm: Đọc đồ thị tri thức và các tóm tắt cộng đồng từ file pickle. 

                Chỉ đọc: False 
#### Tên hàm: _write_graph 

                Decorator: [] 

                Mô tả hàm: Ghi đồ thị tri thức và các tóm tắt cộng đồng vào file pickle. 

                Chỉ đọc: False 
#### Tên hàm: _check_book_exists 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem một Book có tồn tại trong Neo4j hay không dựa trên book_id. 

                Chỉ đọc: False 
#### Tên hàm: convert_pkl_to_neo 

                Decorator: [] 

                Mô tả hàm: Chuyển đổi file pkl sang neo4j 

                Chỉ đọc: False 
#### Tên hàm: _normalize_text 

                Decorator: [] 

                Mô tả hàm: Chuẩn hóa thực thể văn bản theo dữ liệu trong Neo4j. 

                Chỉ đọc: False 
#### Tên hàm: get_context_from_neo4j 

                Decorator: [] 

                Mô tả hàm: Truy vấn Neo4j để lấy ngữ cảnh dựa trên các thực thể đã trích xuất.
Args:
    extracted_entities (list[str]): Danh sách các thực thể đã trích xuất từ câu hỏi.
Returns:
    context_blocks (str): Ngữ cảnh được tạo ra từ các thực thể và quan hệ liên quan trong Neo4j. 

                Chỉ đọc: False 
#### Tên hàm: generator_extracted_entities 

                Decorator: [] 

                Mô tả hàm: Trích xuất các thực thể từ câu hỏi của người dùng.
   Sử dụng mô hình GLiNER để nhận diện các thực thể trong câu hỏi.
Args:
   question: str - Câu hỏi của người dùng.
return: 
    list[str] - Danh sách các thực thể đã trích xuất. 

                Chỉ đọc: False 
#### Tên hàm: build_knowledge_graph 

                Decorator: [] 

                Mô tả hàm: Xây dựng đồ thị tri thức từ các chunks và lưu vào Neo4j.
Args:
   chunks: list[str | dict] - Danh sách các chunks văn bản hoặc dict chứa thông tin chunk.
   sources: list[str] - Danh sách các nguồn tương ứng với từng chunk. 

                Chỉ đọc: False 
#### Tên hàm: global_search_answer 

                Decorator: [] 

                Mô tả hàm: Trả lời các câu hỏi tóm tắt toàn bộ tài liệu dựa trên các Community Summaries.
Args:
   question: str - Câu hỏi của người dùng.
return: 
    tuple[str, str] - Câu trả lời và ngữ cảnh liên quan. 

                Chỉ đọc: False 
#### Tên hàm: _register_shutdown 

                Decorator: [] 

                Mô tả hàm: Đăng ký cleanup tự động khi chương trình kết thúc. 

                Chỉ đọc: False 
#### Tên hàm: close 

                Decorator: [] 

                Mô tả hàm: Đóng kết nối Neo4j nếu driver đang được khởi tạo. 

                Chỉ đọc: False 
#### Tên hàm: __del__ 

                Decorator: [] 

                Mô tả hàm: Dọn dẹp dự phòng khi object bị hủy trước khi shutdown hook chạy. 

                Chỉ đọc: False 
## Tên file: rag_project/src/rag_pipeline.py 

            Mô tả file: None 

            Các class trong file: ['RAG_System'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: RAG_System 

            Mô tả lớp: Lớp quản lý toàn bộ hệ thống RAG (Retrieval-Augmented Generation), bao gồm việc nạp tài liệu, truy vấn và quản lý đồ thị tri thức. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', 'ingest_documents', 'query', 'run_terminal'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: ingest_documents 

                Decorator: [] 

                Mô tả hàm: Thêm tài liệu vào hệ thống RAG, bao gồm đọc PDF, tách văn bản, xây dựng chỉ mục và (tùy chọn) xây dựng đồ thị tri thức.
Args:
    folder_path: str | None - Đường dẫn đến thư mục chứa các file PDF. Nếu None, sử dụng thư mục mặc định.
    create_knowledge_graph: bool - Nếu True, xây dựng đồ thị tri thức từ các chunks đã tách. Mặc định là False.
     

                Chỉ đọc: False 
#### Tên hàm: query 

                Decorator: [] 

                Mô tả hàm: Xử lý câu hỏi từ người dùng, xác định chế độ (toàn cục hoặc cục bộ), và trả về câu trả lời cùng với ngữ cảnh. 

                Chỉ đọc: False 
#### Tên hàm: run_terminal 

                Decorator: [] 

                Mô tả hàm: Chạy hệ thống RAG trong chế độ terminal, cho phép người dùng nhập câu hỏi và nhận câu trả lời. 

                Chỉ đọc: False 
## Tên file: rag_project/src/retriever.py 

            Mô tả file: None 

            Các class trong file: ['HybridRetriever'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: HybridRetriever 

            Mô tả lớp: Lớp để quản lý việc truy xuất thông tin từ cơ sở dữ liệu vector, kết hợp giữa dense retrieval (Chroma DB) và sparse retrieval (BM25). 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', '_generate_chunk_id', '_load_cache', '_save_cache', '_rebuild_bm25', '__sigmoid', 'select_by_largest_gap', 'build_index', 'build_index_with_chunks_file', 'load_index', 'retriever'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: _generate_chunk_id 

                Decorator: ['staticmethod'] 

                Mô tả hàm: Tạo một ID duy nhất cho mỗi chunk dựa trên hash SHA-256 của nội dung chunk. 

                Chỉ đọc: False 
#### Tên hàm: _load_cache 

                Decorator: [] 

                Mô tả hàm: Tải cache BM25 từ file pickle nếu tồn tại. Trả về True nếu tải thành công, False nếu không có cache. 

                Chỉ đọc: False 
#### Tên hàm: _save_cache 

                Decorator: [] 

                Mô tả hàm: Lưu cache BM25 vào file pickle để sử dụng lại sau này. 

                Chỉ đọc: False 
#### Tên hàm: _rebuild_bm25 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: __sigmoid 

                Decorator: ['staticmethod'] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: select_by_largest_gap 

                Decorator: [] 

                Mô tả hàm: Lọc các chunks dựa trên phương pháp percentile-based selection.
Args:
    scored_results: Danh sách các tuples (score, chunk_text, metadata) đã được sắp xếp theo score giảm dần.
    k_min: Số lượng chunks tối thiểu để trả về.
    final_top_k: Số lượng chunks tối đa để trả về.
    min_gap: Ngưỡng khoảng cách lớn nhất giữa các điểm số liên tiếp để xác định điểm cắt.
Returns:
    Danh sách các tuples (score, chunk_text, metadata) đã được lọc dựa trên khoảng cách lớn nhất. 

                Chỉ đọc: False 
#### Tên hàm: build_index 

                Decorator: [] 

                Mô tả hàm: Xây dựng chỉ mục vector từ các chunks và lưu vào Chroma DB, đồng thời cập nhật cache BM25.
Args:
    chunks: Danh sách các chunks văn bản.
    sources: Danh sách các nguồn tương ứng với từng chunk. 

                Chỉ đọc: False 
#### Tên hàm: build_index_with_chunks_file 

                Decorator: [] 

                Mô tả hàm: Xây dựng chỉ mục vector từ file pickle chứa chunks và sources.
Args:
    chunks_file: Đường dẫn đến file pickle chứa dữ liệu chunks và sources. 

                Chỉ đọc: False 
#### Tên hàm: load_index 

                Decorator: [] 

                Mô tả hàm: Tải chỉ mục từ Chroma DB và cache BM25 nếu tồn tại. 

                Chỉ đọc: False 
#### Tên hàm: retriever 

                Decorator: [] 

                Mô tả hàm: Retriever sử dụng percentile-based selection để chọn chunks tốt nhất.

Args:
    question: Câu hỏi cần trả lời
    top_k: Số lượng ứng viên tối đa để rerank
    final_top_k: Số lượng chunks tối đa để trả về
    k_min: Số lượng chunks tối thiểu để trả về
    rrf_k: Tham số RRF fusion
    score_percentile: Ngưỡng percentile (0-1) để giữ lại chunks. Default: 0.75 (giữ top 75%) 

                Chỉ đọc: False 
## Tên file: rag_project/src/text_splitter.py 

            Mô tả file: None 

            Các class trong file: ['TextSplitter'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: TextSplitter 

            Mô tả lớp: Lớp để tách văn bản thành các chunks nhỏ hơn, phục vụ cho việc truy xuất thông tin và xây dựng chỉ mục. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', 'split_texts', 'split_markdown'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: split_texts 

                Decorator: [] 

                Mô tả hàm: Tách danh sách văn bản thành các chunks nhỏ hơn dựa trên kích thước và độ chồng lấp đã định nghĩa.
Args:
    texts: Danh sách các văn bản cần tách.
    names: Danh sách tên tương ứng với mỗi văn bản (tùy chọn).  

                Chỉ đọc: False 
#### Tên hàm: split_markdown 

                Decorator: [] 

                Mô tả hàm: Tách danh sách văn bản Markdown thành các chunks nhỏ hơn dựa trên tiêu đề và cấu trúc Markdown.
Args:
    texts: Danh sách các văn bản Markdown cần tách.
    names: Danh sách tên tương ứng với mỗi văn bản (tùy chọn).  

                Chỉ đọc: False 
## Tên file: rag_project/src/__init__.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/query_data_test.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/test_env.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/test_graph.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/test_graph_rag.py 

            Mô tả file: None 

            Các class trong file: ['TestGraphRAG'] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
### Tên Lớp: TestGraphRAG 

            Mô tả lớp: None 

            Các lớp được lớp này thừa kế: ['unittest.TestCase'] 

            Các hàm trong lớp này: ['test_extract_triplets_handles_ollama_message_shape', 'test_build_knowledge_graph_writes_summary_and_graph', 'test_global_search_answer_returns_tuple_when_no_summaries'] 

            Chỉ đọc: False 
#### Tên hàm: test_extract_triplets_handles_ollama_message_shape 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: test_build_knowledge_graph_writes_summary_and_graph 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: test_global_search_answer_returns_tuple_when_no_summaries 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
## Tên file: rag_project/tests/translate.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/web/UI.py 

            Mô tả file: None 

            Các class trong file: ['ChatRequest', 'ChatResponse'] 

            Các hàm lẻ trong file: ['root', 'health_check', 'test_endpoint', 'chat_endpoint'] 

            Chỉ đọc: False 
### Tên Lớp: ChatRequest 

            Mô tả lớp: None 

            Các lớp được lớp này thừa kế: ['BaseModel'] 

            Các hàm trong lớp này: [] 

            Chỉ đọc: False 
### Tên Lớp: ChatResponse 

            Mô tả lớp: None 

            Các lớp được lớp này thừa kế: ['BaseModel'] 

            Các hàm trong lớp này: [] 

            Chỉ đọc: False 
#### Tên hàm: root 

                Decorator: [] 

                Mô tả hàm: Serve the main HTML page 

                Chỉ đọc: False 
#### Tên hàm: health_check 

                Decorator: [] 

                Mô tả hàm: Health check endpoint 

                Chỉ đọc: False 
#### Tên hàm: test_endpoint 

                Decorator: [] 

                Mô tả hàm: Simple test endpoint to diagnose issues 

                Chỉ đọc: False 
#### Tên hàm: chat_endpoint 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
