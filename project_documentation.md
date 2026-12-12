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

            Các file trong dự án: ['rag_project/build.py', 'rag_project/main.py', 'rag_project/only_one_use.py', 'rag_project/rag_web.py', 'rag_project/database/chat_history.py', 'rag_project/legacy/graphRAG.py', 'rag_project/src/cleanbook.py', 'rag_project/src/config.py', 'rag_project/src/document_loader.py', 'rag_project/src/generator.py', 'rag_project/src/graphRAG.py', 'rag_project/src/rag_pipeline.py', 'rag_project/src/retriever.py', 'rag_project/src/text_splitter.py', 'rag_project/src/__init__.py', 'rag_project/tests/split_book.py', 'rag_project/tests/test_chunk_file.py', 'rag_project/tests/test_graph.py', 'rag_project/tests/test_graph_rag.py', 'rag_project/tests/test_write.py', 'rag_project/tests/translate.py', 'rag_project/web/UI.py'] 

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
## Tên file: rag_project/src/cleanbook.py 

            Mô tả file: bookclean: Công cụ để làm sạch và chuẩn hóa văn bản sách, loại bỏ các phần không mong muốn như watermark, mục lục, bảng, và các phần mở đầu. Nó cũng xác định các tiêu đề và phân tích cấu trúc của sách để tạo ra các khối văn bản có cấu trúc tốt hơn. 

            Các class trong file: ['Block', 'Audit'] 

            Các hàm lẻ trong file: ['squash', 'strip_md', 'roman', 'clean_inline_html', 'spaced_letters', 'case_chaos', 'norm_key', 'smart_title', 'strip_watermarks', 'normalize', 'parse', 'table_rows', 'toc_entry', 'stage_toc_plain', 'stage_inject_headings', 'stage_tables', 'opening_match', 'stage_front_matter', 'is_fake_heading', 'heading_info', 'segment', 'repair_split_words', 'stage_headings', 'is_code_line', 'classify_fenced', 'stage_code', 'stage_callouts', 'is_figure_text', 'stage_page_noise', 'stage_join', 'stage_html', 'stage_drop_sections', 'render', 'outline', 'retention', 'qa', 'profile', 'run', 'clean_markdown', 'load_cfg', 'process'] 

            Chỉ đọc: False 
### Tên Lớp: Block 

            Mô tả lớp: Dữ liệu mỗi khối văn bản trong sách, bao gồm loại khối, nội dung văn bản, cấp độ tiêu đề, siêu dữ liệu và dòng nguồn.
Args:
    kind (str): Loại khối văn bản (heading, para, code, table, callout).
    text (str): Nội dung văn bản của khối.
    level (int): Cấp độ tiêu đề (nếu là heading).
    meta (dict): Siêu dữ liệu bổ sung cho khối.
    line (int): Dòng nguồn trong tệp gốc. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: [] 

            Chỉ đọc: False 
### Tên Lớp: Audit 

            Mô tả lớp: Ghi lại các hành động loại bỏ và thống kê trong quá trình xử lý sách.
Attributes:
    items (list): Danh sách các mục ghi lại các hành động loại bỏ.
    counts (collections.Counter): Bộ đếm thống kê các lý do loại bỏ. 

            Các lớp được lớp này thừa kế: [] 

            Các hàm trong lớp này: ['__init__', 'drop', 'note'] 

            Chỉ đọc: False 
#### Tên hàm: __init__ 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: drop 

                Decorator: [] 

                Mô tả hàm: Ghi lại một hành động loại bỏ với lý do, văn bản và dòng nguồn.
Args:
    reason (str): Lý do loại bỏ.
    text (str): Văn bản bị loại bỏ.
    line (int): Dòng nguồn trong tệp gốc.
    end (int, optional): Dòng kết thúc của văn bản bị loại bỏ. Nếu không cung cấp, sẽ sử dụng dòng bắt đầu. 

                Chỉ đọc: False 
#### Tên hàm: note 

                Decorator: [] 

                Mô tả hàm: Ghi lại một ghi chú thống kê với lý do và số lượng.
Args:
    reason (str): Lý do ghi chú.
    n (int): Số lượng ghi chú. 

                Chỉ đọc: False 
#### Tên hàm: squash 

                Decorator: [] 

                Mô tả hàm: Chuẩn hóa chuỗi bằng cách chuyển đổi tất cả các ký tự thành chữ thường và loại bỏ tất cả các ký tự không phải chữ cái hoặc số.
Args:
    s (str): Chuỗi đầu vào cần chuẩn hóa. 

                Chỉ đọc: False 
#### Tên hàm: strip_md 

                Decorator: [] 

                Mô tả hàm: Loại bỏ các ký hiệu Markdown từ chuỗi đầu vào, bao gồm các ký hiệu in đậm, gạch ngang và gạch dưới không được đặt trong từ.
Args:
    s (str): Chuỗi đầu vào cần loại bỏ Markdown. 

                Chỉ đọc: False 
#### Tên hàm: roman 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem chuỗi đầu vào có phải là một số La Mã hợp lệ hay không.
Args:
    s (str): Chuỗi đầu vào cần kiểm tra. 

                Chỉ đọc: False 
#### Tên hàm: clean_inline_html 

                Decorator: [] 

                Mô tả hàm: Loại bỏ các thẻ HTML không mong muốn từ chuỗi đầu vào, bao gồm các thẻ <br>, <sup>, <sub> và các thẻ đã biết khác.
Args:
    s (str): Chuỗi đầu vào cần làm sạch. 

                Chỉ đọc: False 
#### Tên hàm: spaced_letters 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem chuỗi đầu vào có chứa các chữ cái được phân tách bằng khoảng trắng hay không.
Args:
    t (str): Chuỗi đầu vào cần kiểm tra. 

                Chỉ đọc: False 
#### Tên hàm: case_chaos 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem chuỗi đầu vào có chứa các chữ cái viết hoa không hợp lý hay không, ngoại trừ các từ được bảo lưu.
Args:
    t (str): Chuỗi đầu vào cần kiểm tra.
    preserve (set): Tập hợp các từ được bảo lưu không bị coi là hỗn loạn chữ hoa 

                Chỉ đọc: False 
#### Tên hàm: norm_key 

                Decorator: [] 

                Mô tả hàm: Chuẩn hóa chuỗi đầu vào bằng cách loại bỏ các số và ký tự không phải chữ cái hoặc số, sau khi loại bỏ Markdown và chuyển đổi thành chữ thường.
Args:
    t (str): Chuỗi đầu vào cần chuẩn hóa. 

                Chỉ đọc: False 
#### Tên hàm: smart_title 

                Decorator: [] 

                Mô tả hàm: None 

                Chỉ đọc: False 
#### Tên hàm: strip_watermarks 

                Decorator: [] 

                Mô tả hàm: Nhận diện và loại bỏ các watermark (dấu hiệu nhận dạng) trong văn bản đầu vào dựa trên các mẫu URL phổ biến. Các watermark được xác định bằng cách đếm số lần xuất hiện của chúng và chỉ loại bỏ những watermark xuất hiện nhiều hơn hoặc bằng `min_count`. Các watermark bị loại bỏ sẽ được ghi lại trong nhật ký.
Args:
    text (str): Văn bản đầu vào cần xử lý.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    min_count (int): Ngưỡng số lần xuất hiện để xác định watermark cần loại bỏ. 

                Chỉ đọc: False 
#### Tên hàm: normalize 

                Decorator: [] 

                Mô tả hàm:     Chuẩn hóa văn bản đầu vào bằng cách thực hiện các bước sau:
    1. Chuẩn hóa Unicode sang dạng NFC.
    2. Thay thế các ký tự xuống dòng khác nhau bằng ký tự xuống dòng chuẩn "
".
    3. Loại bỏ các ký tự BOM và soft hyphen.
    4. Thay thế các ligature (ký tự kết hợp) bằng các ký tự tương ứng.
    5. Loại bỏ các ký tự không mong muốn như "(cid:136)" và các ký tự "(cid:...)" khác.
    6. Loại bỏ các bình luận HTML.
    7. Loại bỏ khoảng trắng thừa ở cuối mỗi dòng.
    Args:
        text (str): Văn bản đầu vào cần chuẩn hóa.
     

                Chỉ đọc: False 
#### Tên hàm: parse 

                Decorator: [] 

                Mô tả hàm: Phân tích văn bản đầu vào thành các khối (blocks) dựa trên các loại khối khác nhau như heading, paragraph, code block và table. Mỗi khối được lưu trữ dưới dạng đối tượng Block với thông tin về loại khối, nội dung văn bản, cấp độ tiêu đề (nếu có), siêu dữ liệu và dòng nguồn.
Args:
    text (str): Văn bản đầu vào cần phân tích. 

                Chỉ đọc: False 
#### Tên hàm: table_rows 

                Decorator: [] 

                Mô tả hàm: Chuyển đổi văn bản của một khối bảng thành danh sách các hàng, mỗi hàng là danh sách các ô. Loại bỏ các hàng phân cách và làm sạch HTML nội tuyến trong các ô.
Args:
    b (Block): Khối bảng cần xử lý. 

                Chỉ đọc: False 
#### Tên hàm: toc_entry 

                Decorator: [] 

                Mô tả hàm: Phân tích một dòng văn bản từ mục lục (TOC) để xác định loại mục lục (section, chapter, part), số và tiêu đề. Nếu dòng không khớp với bất kỳ mẫu nào, trả về None.
Args:
    raw (str): Dòng văn bản từ mục lục cần phân tích. 

                Chỉ đọc: False 
#### Tên hàm: stage_toc_plain 

                Decorator: [] 

                Mô tả hàm: Xác định các đoạn văn bản liên tiếp trong văn bản đầu vào mà có thể là mục lục (TOC) dựa trên các mẫu số và tiêu đề. Nếu tìm thấy một chuỗi dài các đoạn văn bản phù hợp, chúng sẽ được chuyển đổi thành một khối TOC và các mục TOC sẽ được lưu trữ trong danh sách toc_entries.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    toc_entries (list): Danh sách để lưu trữ các mục TOC được tìm thấy. 

                Chỉ đọc: False 
#### Tên hàm: stage_inject_headings 

                Decorator: [] 

                Mô tả hàm: Thêm các tiêu đề từ mục lục (TOC) vào danh sách các khối văn bản đầu vào nếu số lượng tiêu đề hiện tại ít hơn 30% số lượng mục TOC. Nếu một tiêu đề từ TOC chưa xuất hiện trong văn bản và không phải là tiêu đề giả mạo, nó sẽ được thêm vào danh sách các khối văn bản với thông tin cấp độ và siêu dữ liệu tương ứng.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    toc_entries (list): Danh sách các mục TOC được tìm thấy. 

                Chỉ đọc: False 
#### Tên hàm: stage_tables 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối bảng trong danh sách các khối văn bản đầu vào. Nếu một bảng có nhiều hàng và có tỷ lệ cao các dòng phù hợp với mẫu mục lục (TOC), nó sẽ được coi là một bảng TOC và các mục TOC sẽ được thêm vào danh sách toc_entries. Nếu một bảng có nhiều hàng và có tỷ lệ cao các dòng là mã nguồn, nó sẽ được chuyển đổi thành một khối mã nguồn. Nếu một bảng có ít hàng, nó sẽ được tách ra thành các đoạn văn bản riêng biệt. Các bảng còn lại sẽ được giữ nguyên.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    lexicon (dict): Từ điển để lưu trữ các tiêu đề từ mục lục.
    toc_entries (list): Danh sách các mục TOC được tìm thấy. 

                Chỉ đọc: False 
#### Tên hàm: opening_match 

                Decorator: [] 

                Mô tả hàm: Kiểm tra xem văn bản đầu vào có khớp với bất kỳ cụm từ mở đầu nào trong danh sách cụm từ cho trước hay không. Văn bản được chuẩn hóa bằng cách loại bỏ Markdown và chuyển đổi thành chữ thường trước khi so sánh. Nếu văn bản chứa các chữ cái được phân tách bằng khoảng trắng, nó sẽ được kiểm tra bằng cách loại bỏ khoảng trắng và so sánh với các cụm từ đã chuẩn hóa.
Args:
    text (str): Văn bản đầu vào cần kiểm tra.
    phrases (list): Danh sách các cụm từ mở đầu để so sánh. 

                Chỉ đọc: False 
#### Tên hàm: stage_front_matter 

                Decorator: [] 

                Mô tả hàm: Xác định và loại bỏ phần mở đầu (front matter) của sách dựa trên các tiêu đề và cụm từ mở đầu. Nếu tìm thấy một tiêu đề phù hợp với các cụm từ mở đầu trong danh sách cấu hình, tất cả các khối trước tiêu đề đó sẽ bị loại bỏ. Nếu không tìm thấy tiêu đề phù hợp, tất cả các khối trước vị trí cuối cùng của mục lục (TOC) sẽ bị loại bỏ. Các tiêu đề từ phần mở đầu sẽ được thêm vào từ điển lexicon.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    lexicon (dict): Từ điển để lưu trữ các tiêu đề từ phần mở đầu.
    cfg (dict): Cấu hình chứa các cụm từ mở đầu và tỷ lệ tối đa của phần mở đầu. 

                Chỉ đọc: False 
#### Tên hàm: is_fake_heading 

                Decorator: [] 

                Mô tả hàm: Xác định xem một tiêu đề có phải là tiêu đề giả mạo hay không dựa trên các tiêu chí sau:
1. Nếu tiêu đề đã được đánh số (numbered), nó không phải là tiêu đề giả mạo.
2. Nếu tiêu đề chứa nhiều hơn 16 từ, nó được coi là tiêu đề giả mạo.
3. Nếu tiêu đề chứa mã nguồn (theo mẫu CODE_IN_HEAD), nó được coi là tiêu đề giả mạo.
4. Nếu tiêu đề chứa nhiều hơn 6 từ, bắt đầu bằng chữ thường và không khớp với mẫu LABEL, nó được coi là tiêu đề giả mạo.
Args:
    text (str): Văn bản tiêu đề cần kiểm tra.
    numbered (bool): Cờ cho biết tiêu đề đã được đánh số hay chưa. 

                Chỉ đọc: False 
#### Tên hàm: heading_info 

                Decorator: [] 

                Mô tả hàm: Trích xuất thông tin từ một khối tiêu đề, bao gồm văn bản đã làm sạch, cờ in đậm, cờ in nghiêng và cờ in đậm + nghiêng.
Args:
    b (Block): Khối tiêu đề cần xử lý. 

                Chỉ đọc: False 
#### Tên hàm: segment 

                Decorator: [] 

                Mô tả hàm: Ngắt văn bản đã được chuẩn hóa (squashed) thành các từ dựa trên từ điển vocab và ánh xạ bề mặt surface. Sử dụng thuật toán lập trình động để tìm phân đoạn tối ưu dựa trên xác suất log của các từ trong vocab. Các từ có tần suất xuất hiện cao hơn sẽ được ưu tiên hơn.
Args:
    squashed (str): Văn bản đã được chuẩn hóa cần phân đoạn.
    vocab (dict): Từ điển chứa các từ và tần suất xuất hiện của chúng.
    surface (dict): Ánh xạ từ các từ đã chuẩn hóa sang dạng bề mặt của chúng. 

                Chỉ đọc: False 
#### Tên hàm: repair_split_words 

                Decorator: [] 

                Mô tả hàm: Sửa chữa các từ bị tách ra trong tiêu đề bằng cách kết hợp các từ liền kề nếu chúng xuất hiện trong từ điển vocab với tần suất đủ cao. Nếu một cặp từ liền kề có thể được kết hợp thành một từ hợp lệ, chúng sẽ được thay thế bằng từ hợp lệ đó.
Args:
    title (str): Tiêu đề cần sửa chữa.
    vocab (dict): Từ điển chứa các từ và tần suất xuất hiện của chúng. 

                Chỉ đọc: False 
#### Tên hàm: stage_headings 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối tiêu đề trong danh sách các khối văn bản đầu vào. Các tiêu đề sẽ được chuẩn hóa, kiểm tra xem có phải là tiêu đề giả mạo hay không, và nếu cần, sẽ được phân đoạn thành các từ hợp lệ dựa trên từ điển vocab. Các tiêu đề cũng sẽ được sửa chữa nếu có các từ bị tách ra. Kết quả là một danh sách các khối văn bản đã được xử lý với các tiêu đề hợp lệ.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    lexicon (dict): Từ điển để lưu trữ các tiêu đề từ phần mở đầu.
    cfg (dict): Cấu hình chứa các từ được bảo lưu và các cài đặt khác. 

                Chỉ đọc: False 
#### Tên hàm: is_code_line 

                Decorator: [] 

                Mô tả hàm: Xác định xem một dòng văn bản có phải là dòng mã nguồn hay không dựa trên các tiêu chí sau:
1. Nếu dòng bắt đầu bằng "Listing" hoặc kết thúc bằng dấu chấm, dấu chấm than hoặc dấu hỏi và chứa ít nhất bốn từ liên tiếp, nó không được coi là dòng mã nguồn.
2. Nếu dòng khớp với mẫu CODE_START, nó được coi là dòng mã nguồn trừ khi nó bắt đầu bằng "# " và chứa ít nhất bốn từ liên tiếp và có nhiều hơn 14 từ.
3. Nếu dòng khớp với mẫu "_[^_].*_", nó không được coi là dòng mã nguồn.
4. Nếu tỷ lệ ký tự đặc biệt trong dòng lớn hơn hoặc bằng 0.14 và dòng có ít nhất 8 ký tự và không chứa ít nhất bốn từ liên tiếp, nó được coi là dòng mã nguồn.
Args:
    s (str): Dòng văn bản cần kiểm tra. 

                Chỉ đọc: False 
#### Tên hàm: classify_fenced 

                Decorator: [] 

                Mô tả hàm: Phân loại văn bản được đặt trong khối fenced code block thành một trong ba loại: "code", "figure" hoặc "math". Quyết định dựa trên các tiêu chí sau:
1. Nếu văn bản khớp với mẫu CODE_EVID, nó được phân loại là "code".
2. Nếu văn bản chứa ít nhất ba thẻ <br> hoặc chứa ít nhất một thẻ <br> và có độ dài nhỏ hơn 30 ký tự, nó được phân loại là "figure".
3. Nếu văn bản chứa ít nhất một thẻ <sup> hoặc <sub> hoặc chứa ít nhất hai cụm từ được đặt trong dấu gạch dưới (_), nó được phân loại là "math".
4. Nếu không có tiêu chí nào ở trên được thỏa mãn, văn bản được phân loại là "code".
Args:
    text (str): Văn bản cần phân loại. 

                Chỉ đọc: False 
#### Tên hàm: stage_code 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối mã nguồn trong danh sách các khối văn bản đầu vào. Các khối mã nguồn được xác định dựa trên các tiêu chí như fenced code blocks, các dòng văn bản có định dạng đặc biệt hoặc các đoạn văn bản có tỷ lệ ký tự đặc biệt cao. Các khối mã nguồn sẽ được phân loại và xử lý để đảm bảo rằng chúng được định dạng đúng cách và có ngôn ngữ lập trình phù hợp.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    cfg (dict): Cấu hình chứa các cài đặt liên quan đến xử lý mã nguồn. 

                Chỉ đọc: False 
#### Tên hàm: stage_callouts 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối callout trong danh sách các khối văn bản đầu vào. Các callout được xác định dựa trên các nhãn callout được cung cấp trong cấu hình. Nếu một đoạn văn bản chứa nhãn callout, nó sẽ được chuyển đổi thành một khối callout với nội dung và nhãn tương ứng.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    cfg (dict): Cấu hình chứa các nhãn callout. 

                Chỉ đọc: False 
#### Tên hàm: is_figure_text 

                Decorator: [] 

                Mô tả hàm: Xác định xem một đoạn văn bản có phải là văn bản hình ảnh (figure text) hay không dựa trên các tiêu chí sau:
1. Nếu đoạn văn bản có ít hơn 20 từ, chứa ký tự "`", bắt đầu bằng "- " hoặc ">>>", hoặc khớp với mẫu "[a-z]{3,}[.,] [A-Za-z]", nó không được coi là văn bản hình ảnh.
2. Nếu đoạn văn bản là một dòng mã nguồn, nó không được coi là văn bản hình ảnh.
3. Nếu đoạn văn bản khớp với các mẫu "In [\d+]", "Out[\d+]", "<class", ">>>", "Traceback", "\d\s=\s\d", hoặc "\w\(\)", nó không được coi là văn bản hình ảnh.
4. Nếu đoạn văn bản có ít hơn 3 từ hợp lệ (theo mẫu "[A-Za-z][A-Za-z\-]{2,}"), nó không được coi là văn bản hình ảnh.
5. Nếu đoạn văn bản có ít nhất 4 số nguyên trùng lặp liên tiếp và tỷ lệ số nguyên trùng lặp so với tổng số từ lớn hơn hoặc bằng 0.1, nó được coi là văn bản hình ảnh.
6. Nếu LOOSE_FIGURE_TEXT được đặt thành True, đoạn văn bản có ít nhất 20 từ và có ít nhất 20% cặp từ liên tiếp trùng lặp, nó được coi là văn bản hình ảnh.
Args:
    t (str): Đoạn văn bản cần kiểm tra. 

                Chỉ đọc: False 
#### Tên hàm: stage_page_noise 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối văn bản để loại bỏ các đoạn văn bản không mong muốn như tiêu đề chạy, chân trang, URL, văn bản hình ảnh và các đoạn văn bản lặp lại. Các đoạn văn bản sẽ được kiểm tra dựa trên các tiêu chí như độ dài, tần suất xuất hiện, định dạng in nghiêng hoặc in đậm, và các mẫu regex cụ thể. Các đoạn văn bản không mong muốn sẽ bị loại bỏ khỏi danh sách khối văn bản đầu vào.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ. 

                Chỉ đọc: False 
#### Tên hàm: stage_join 

                Decorator: [] 

                Mô tả hàm: Thêm các đoạn văn bản liên tiếp thành một đoạn văn bản duy nhất nếu chúng không kết thúc bằng dấu câu kết thúc. Nếu một đoạn văn bản bắt đầu bằng một số hoặc một từ khóa như "Figure", "Table" hoặc "Algorithm", nó sẽ được giữ lại cho đến khi đoạn văn bản hiện tại kết thúc bằng dấu câu kết thúc. Các đoạn văn bản được giữ lại sẽ được thêm vào danh sách đầu ra khi gặp một đoạn văn bản mới hoặc khi đoạn văn bản hiện tại kết thúc bằng dấu câu kết thúc.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ. 

                Chỉ đọc: False 
#### Tên hàm: stage_html 

                Decorator: [] 

                Mô tả hàm: Xử lý các khối văn bản để loại bỏ các thẻ HTML inline và dehyphenate các từ bị ngắt quãng. Các khối văn bản có loại "para", "callout" hoặc "heading" sẽ được xử lý để loại bỏ các thẻ HTML inline. Ngoài ra, các từ bị ngắt quãng bằng dấu gạch nối sẽ được nối lại nếu từ tiếp theo không phải là một từ dừng như "and", "or", "the", hoặc "for". Các khối văn bản đã được xử lý sẽ được trả về.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ. 

                Chỉ đọc: False 
#### Tên hàm: stage_drop_sections 

                Decorator: [] 

                Mô tả hàm: Loại bỏ các phần không mong muốn từ danh sách các khối văn bản dựa trên các quy tắc được cung cấp trong cấu hình. Các quy tắc này xác định các cụm từ cần loại bỏ, cũng như các điều kiện bổ sung như việc loại bỏ chính xác hay loại bỏ đến cuối phần. Nếu một khối văn bản là tiêu đề và khớp với một trong các cụm từ cần loại bỏ, tất cả các khối văn bản tiếp theo sẽ bị bỏ qua cho đến khi gặp một tiêu đề có cấp độ bằng hoặc thấp hơn cấp độ của tiêu đề bị bỏ qua. Các khối văn bản đã được xử lý sẽ được trả về.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào.
    log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    cfg (dict): Cấu hình chứa các quy tắc loại bỏ phần. 

                Chỉ đọc: False 
#### Tên hàm: render 

                Decorator: [] 

                Mô tả hàm: Chuyển đổi danh sách các khối văn bản thành một chuỗi văn bản Markdown. Mỗi khối văn bản sẽ được chuyển đổi dựa trên loại của nó: tiêu đề sẽ được chuyển đổi thành định dạng tiêu đề Markdown, khối mã nguồn sẽ được đặt trong cặp dấu ``` với ngôn ngữ tương ứng, và các khối callout sẽ được định dạng với ký hiệu > và nhãn tương ứng. Các khối văn bản khác sẽ được giữ nguyên. Kết quả cuối cùng là một chuỗi văn bản Markdown được nối từ các khối văn bản đã xử lý.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào. 

                Chỉ đọc: False 
#### Tên hàm: outline 

                Decorator: [] 

                Mô tả hàm: Tạo một danh sách các mục lục từ danh sách các khối văn bản. Mỗi mục lục sẽ chứa thông tin về cấp độ tiêu đề, tiêu đề, đường dẫn đến tiêu đề đó, số ký tự trong phần đó và số khối mã nguồn trong phần đó. Các mục lục sẽ được tạo ra dựa trên các khối tiêu đề trong danh sách các khối văn bản.
Args:
    blocks (list): Danh sách các khối văn bản đầu vào. 

                Chỉ đọc: False 
#### Tên hàm: retention 

                Decorator: [] 

                Mô tả hàm: Các dòng mã nguồn dài có nội dung bị thiếu trong kết quả đầu ra VÀ không được giải thích trong nhật ký kiểm tra.
Args:
    src_text (str): Văn bản nguồn ban đầu.
    out_text (str): Văn bản đầu ra đã được xử lý.
    audit (Audit): Đối tượng Audit chứa các mục kiểm tra. 

                Chỉ đọc: False 
#### Tên hàm: qa 

                Decorator: [] 

                Mô tả hàm: Thực hiện kiểm tra chất lượng (QA) trên văn bản đầu ra đã được xử lý. Các kiểm tra bao gồm việc xác định các dòng bị thiếu, tỷ lệ ký tự bị loại bỏ, số lượng tiêu đề theo cấp độ, số lượng phần trống, số lượng phần quá lớn, số lượng dòng nhiễu còn lại, số lượng tiêu đề có khoảng cách chữ cái, số lượng khối mã nguồn và các cảnh báo khác dựa trên các tiêu chí được cung cấp trong cấu hình. Kết quả QA sẽ được trả về dưới dạng một từ điển chứa trạng thái, cảnh báo và các chỉ số.
Args:
    chars_in (int): Số lượng ký tự trong văn bản đầu vào.
    text_out (str): Văn bản đầu ra đã được xử lý.
    blocks (list): Danh sách các khối văn bản đầu ra.
    items (list): Danh sách các mục lục từ văn bản đầu ra.
    audit (Audit): Đối tượng Audit chứa các mục kiểm tra.
    cfg (dict): Cấu hình chứa các cài đặt liên quan đến QA.
    src_text (str, optional): Văn bản nguồn ban đầu. Mặc định là chuỗi rỗng. 

                Chỉ đọc: False 
#### Tên hàm: profile 

                Decorator: [] 

                Mô tả hàm: Tạo hồ sơ thống kê cơ bản về văn bản đầu vào. Hồ sơ này bao gồm số lượng ký tự, số lượng dòng, số lượng tiêu đề theo cấp độ, số lượng khối fenced code, số lượng hàng trong bảng, số lượng số trang trần, số lượng tiêu đề có khoảng cách chữ cái, các thẻ HTML phổ biến nhất và tỷ lệ dòng trống.
Args:
    text (str): Văn bản đầu vào cần tạo hồ sơ. 

                Chỉ đọc: False 
#### Tên hàm: run 

                Decorator: [] 

                Mô tả hàm: Chạy toàn bộ quy trình làm sạch văn bản đầu vào. Quy trình này bao gồm các bước như loại bỏ watermark, chuẩn hóa văn bản, phân tích cú pháp, xử lý bảng, mục lục, thông tin đầu sách, tiêu đề, callouts, nhiễu trang, mã nguồn, ghép nối các đoạn văn bản và cuối cùng là tạo ra văn bản Markdown đã được làm sạch cùng với các mục lục và báo cáo QA.
Args:
    text (str): Văn bản đầu vào cần làm sạch.
    cfg (dict): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch. 

                Chỉ đọc: False 
#### Tên hàm: clean_markdown 

                Decorator: [] 

                Mô tả hàm: Trả về nội dung Markdown đã được làm sạch để sử dụng cho quy trình nạp tài liệu của hệ thống RAG.
Args:
    text (str): Văn bản đầu vào cần làm sạch.
    name (str): Tên của tệp đầu vào, được sử dụng để tạo thư mục đầu ra.
    cfg (dict, optional): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch. Nếu không được cung cấp, sẽ sử dụng cấu hình mặc định. 

                Chỉ đọc: False 
#### Tên hàm: load_cfg 

                Decorator: [] 

                Mô tả hàm: Tải cấu hình từ tệp JSON nếu được cung cấp, hoặc sử dụng cấu hình mặc định nếu không có tệp. Cấu hình này sẽ được sử dụng trong quá trình làm sạch văn bản.
Args:
    path (str): Đường dẫn đến tệp JSON chứa cấu hình. Nếu không được cung cấp, sẽ sử dụng cấu hình mặc định. 

                Chỉ đọc: False 
#### Tên hàm: process 

                Decorator: [] 

                Mô tả hàm: Thực hiện toàn bộ quy trình làm sạch văn bản từ tệp đầu vào và lưu kết quả vào thư mục đầu ra. Quy trình này bao gồm việc đọc tệp đầu vào, chạy các bước làm sạch, và lưu các tệp kết quả như Markdown đã được làm sạch, mục lục, báo cáo QA và nhật ký kiểm tra.
Args:
    path (str): Đường dẫn đến tệp đầu vào cần làm sạch.
    outdir (str): Thư mục đầu ra để lưu các tệp kết quả.
    cfg (dict): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch. 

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
    graphRAG: Tham số tùy chọn để kiểm tra sự tồn tại của Book trong Neo4j.
    Split_book: Nếu True, chương trình sẽ tách file markdown dựa theo tên sách 

                Chỉ đọc: False 
## Tên file: rag_project/src/__init__.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/split_book.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/test_chunk_file.py 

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
## Tên file: rag_project/tests/test_write.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: [] 

            Chỉ đọc: False 
## Tên file: rag_project/tests/translate.py 

            Mô tả file: None 

            Các class trong file: [] 

            Các hàm lẻ trong file: ['check_failed_chunks'] 

            Chỉ đọc: False 
#### Tên hàm: check_failed_chunks 

                Decorator: [] 

                Mô tả hàm: Kiểm tra các chunk trong file checkpoint.

Args:
    checkpoint_path: Đường dẫn file .pkl checkpoint.
    show_success: Có hiển thị danh sách chunk thành công hay không.

Returns:
    dict: Thống kê và danh sách chunk theo trạng thái. 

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
