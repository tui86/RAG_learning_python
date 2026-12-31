"""
cleanbook: Công cụ làm sạch và chuẩn hóa văn bản Markdown được chuyển từ PDF của sách (phục vụ RAG / GraphRAG).
Quy trình phân tích văn bản một lần thành các khối có kiểu (heading, para, code, table, callout), chạy lần lượt các stage nhỏ trên các khối (loại watermark, mục lục, chỉ mục, header/footer lặp, số trang; khôi phục heading từ mục lục; bọc code; nối đoạn bị ngắt trang...), render lại thành Markdown rồi kiểm tra chất lượng (QA). Mọi nội dung bị loại bỏ đều được ghi vào nhật ký (Audit).
Điểm tích hợp chính: clean_markdown(text, name, cfg=None), ghi kết quả vào ./data/md/<name>/ gồm clean.md, outline.json, report.json và dropped.jsonl.
"""
import collections, copy, json, math, os, re, statistics, unicodedata
from dataclasses import dataclass, field

# ----------------------------------------------------------------- config --
DEFAULT_CONFIG = {
    # phrases compared on "squashed" text (lowercase, letters+digits only), so
    # they also match spaced-letter headings such as "AB OU T T H E AU T H OR"
    "opening_phrases": ["preface", "foreword", "introduction", "welcome",
                        "chapter 1", "part i", "part 1"],
    "drop_sections": [
        {"phrase": "praise for"}, {"phrase": "copyright"}, {"phrase": "dedication"},
        {"phrase": "acknowledg"}, {"phrase": "about the technical reviewer"},
        {"phrase": "about the author", "to_end": True},
        {"phrase": "index", "exact": True, "to_end": True},
    ],
    "callout_labels": ["note", "tip", "warning", "caution", "important"],
    "preserve_words": ["PostgreSQL", "MySQL", "JavaScript", "GitHub", "NumPy", "SciPy",
                       "PyCharm", "PyPI", "ModelForm", "macOS", "iOS", "IPython"],
    "code_lang": "python",
    "drop_to_end_min_position": 0.7,      # 'to_end' rules only apply in the last 30% of the book
    "drop_section_max_ratio": 0.08,       # a section matching a drop rule is kept if it is larger than 8% of the book
    "front_matter_max_ratio": 0.08,       # no TOC found: never cut more than 8% of blocks
    "front_matter_max_ratio_toc": 0.12,   # TOC found: allow up to 12%
    "drop_further_reading": False,   # drop "Further Reading" sections (URLs, refs)
    "max_removed_ratio": 0.30,       # QA warning threshold
    "max_section_chars": 8000,       # QA warning threshold
}

# ------------------------------------------------------------ data model --
@dataclass
class Block:
    '''
    Dữ liệu mỗi khối văn bản trong sách, bao gồm loại khối, nội dung văn bản, cấp độ tiêu đề, siêu dữ liệu và dòng nguồn.
    Args:
        kind (str): Loại khối văn bản (heading, para, code, table, callout).
        text (str): Nội dung văn bản của khối.
        level (int): Cấp độ tiêu đề (nếu là heading).
        meta (dict): Siêu dữ liệu bổ sung cho khối.
        line (int): Dòng nguồn trong tệp gốc.
    '''
    kind: str                      # heading | para | code | table | callout
    text: str = ""
    level: int = 0
    meta: dict = field(default_factory=dict)
    line: int = 0                  # source line (audit)


class Audit:
    """
    Ghi lại các hành động loại bỏ và thống kê trong quá trình xử lý sách.
    Attributes:
        items (list): Danh sách các mục ghi lại các hành động loại bỏ (lý do, dòng nguồn, số ký tự, nội dung rút gọn).
        counts (collections.Counter): Bộ đếm thống kê các lý do loại bỏ.
        chars (collections.Counter): Tổng số ký tự nguồn bị loại bỏ theo từng lý do, dùng để phát hiện việc cắt quá mức trong QA.
    """
    def __init__(self):
        self.items = []
        self.counts = collections.Counter()
        self.chars = collections.Counter()      # source characters removed per reason (over-cut gate in QA)

    def drop(self, reason, text, line=0, end=None):
        '''
        Ghi lại một hành động loại bỏ với lý do, văn bản và dòng nguồn. Số ký tự thật của văn bản bị loại bỏ được cộng vào self.chars trước khi văn bản bị rút gọn còn 200 ký tự trong nhật ký.
        Args:
            reason (str): Lý do loại bỏ.
            text (str): Văn bản bị loại bỏ.
            line (int): Dòng nguồn trong tệp gốc.
            end (int, optional): Dòng kết thúc của văn bản bị loại bỏ. Nếu không cung cấp, sẽ sử dụng dòng bắt đầu.
        '''
        self.counts[reason] += 1
        self.chars[reason] += len(text)
        self.items.append({"reason": reason, "line": line, "end": end or line, "chars": len(text), "text": text[:200]})

    def keep(self, reason, text, line=0):
        """
        Ghi lại một nội dung đáng lẽ bị loại bỏ nhưng được GIỮ LẠI vì vượt giới hạn an toàn. Không cộng vào self.chars.
        Args:
            reason (str): Lý do giữ lại.
            text (str): Văn bản (thường là tiêu đề) được giữ lại.
            line (int): Dòng nguồn trong tệp gốc.
        """
        self.counts[reason] += 1
        self.items.append({"reason": reason, "line": line, "end": line, "chars": 0, "text": text[:200]})

    def note(self, reason, n=1):
        """
        Ghi lại một ghi chú thống kê với lý do và số lượng.
        Args:
            reason (str): Lý do ghi chú.
            n (int): Số lượng ghi chú.
        """
        self.counts[reason] += n


# -------------------------------------------------------------- helpers ---
WS = re.compile(r"\s+")
def squash(s):
    '''
    Chuẩn hóa chuỗi bằng cách chuyển đổi tất cả các ký tự thành chữ thường và loại bỏ tất cả các ký tự không phải chữ cái hoặc số.
    Args:
        s (str): Chuỗi đầu vào cần chuẩn hóa.
    '''  
    return re.sub(r"[^a-z0-9]", "", s.lower())
def strip_md(s):
    '''
    Loại bỏ các ký hiệu Markdown từ chuỗi đầu vào, bao gồm các ký hiệu in đậm, gạch ngang và gạch dưới không được đặt trong từ.
    Args:
        s (str): Chuỗi đầu vào cần loại bỏ Markdown.
    ''' 
    return WS.sub(" ", re.sub(r"\*\*|~~|(?<!\w)_|_(?!\w)", "", s)).strip()
def roman(s):
    '''
    Kiểm tra xem chuỗi đầu vào có phải là một số La Mã hợp lệ hay không.
    Args:
        s (str): Chuỗi đầu vào cần kiểm tra.
    '''   
    return bool(re.fullmatch(r"[ivxlc]{1,6}", s, re.I))

LIGATURES = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}
KNOWN_TAGS = r"(?:br|sup|sub|mark|u)"

def clean_inline_html(s):
    '''
    Loại bỏ các thẻ HTML không mong muốn từ chuỗi đầu vào, bao gồm các thẻ <br>, <sup>, <sub> và các thẻ đã biết khác.
    Args:
        s (str): Chuỗi đầu vào cần làm sạch.
    '''
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<sup>(.*?)</sup>", r"^\1", s)
    s = re.sub(r"<sub>(.*?)</sub>", r"_\1", s)
    s = re.sub(rf"</?{KNOWN_TAGS}(\s[^>]*)?>", "", s)
    return WS.sub(" ", s).strip()

def spaced_letters(t):
    '''
    Kiểm tra xem chuỗi đầu vào có chứa các chữ cái được phân tách bằng khoảng trắng hay không.
    Args:
        t (str): Chuỗi đầu vào cần kiểm tra.
    '''
    if re.match(r"^\d+(?:\.\d+)+\s", t): return False                 # numbered headings are never spaced display titles
    toks = t.split()
    if len(toks) < 3: return False
    singles = sum(1 for k in toks if len(k) == 1 and k.isalpha())
    letters = sum(len(k) for k in toks if k.isalpha()) or 1
    long_share = sum(len(k) for k in toks if k.isalpha() and len(k) >= 6) / letters
    short2 = sum(1 for k in toks if len(k) <= 2 and k.isalpha())
    looks = (singles >= 3 and singles / len(toks) >= 0.4) or (singles >= 2 and short2 >= 3 and short2 / len(toks) >= 0.5)
    return looks and long_share < 0.4

def case_chaos(t, preserve):
    '''
    Kiểm tra xem chuỗi đầu vào có chứa các chữ cái viết hoa không hợp lý hay không, ngoại trừ các từ được bảo lưu.
    Args:
        t (str): Chuỗi đầu vào cần kiểm tra.
        preserve (set): Tập hợp các từ được bảo lưu không bị coi là hỗn loạn chữ hoa
    '''
    for w in re.findall(r"[A-Za-z]+", t):
        if w in preserve or w.isupper() or w.islower() or w.istitle() or re.fullmatch(r"[A-Z]{2,}s?", w): continue
        inner = sum(1 for c in w[1:] if c.isupper())
        if inner >= 2 or (w[0].islower() and inner >= 1): return True
    return False

CAPS_PREFIX = re.compile(r"^(?P<h>\d+\.\d+\.?\s+(?:[A-Z0-9(),:;&'\u2019\-/]+\s+)*[A-Z0-9(),:;&'\u2019\-/]+)\s+(?P<rest>[a-z].*)$")
CAPS_HDR = re.compile(r"^[A-Z0-9*][A-Z0-9* ,.:;&'\u2019\-()/]{8,}$")
WRAPPED = re.compile(r"^(\*\*|_)(?!\s)(?P<t>.+?)(?<!\s)\1$")
CHAPTER_LINE = re.compile(r"^(chapter|part|appendix)\s+[\dIVXivx]+\b", re.I)
FOOTER = re.compile(r"(\u00a9|all rights reserved|copyright \(c\))", re.I)
def norm_key(t):
    """
    Chuẩn hóa chuỗi đầu vào bằng cách loại bỏ các số và ký tự không phải chữ cái hoặc số, sau khi loại bỏ Markdown và chuyển đổi thành chữ thường.
    Args:
        t (str): Chuỗi đầu vào cần chuẩn hóa.
    """
    t = re.sub(r"(?<![\d.])\d+(?![\d.])", "#", strip_md(t).lower())
    return re.sub(r"[^a-z0-9#]", "", t)
FILELIKE = re.compile(r"\w\.\w{1,4}$")
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with", "vs"}
def smart_title(t, preserve):
    """
    Chuyển một tiêu đề về dạng Title Case: viết hoa chữ cái đầu của mỗi từ, giữ nguyên các từ nối ngắn (a, an, and, of, the...) ở dạng chữ thường (trừ từ đầu tiên), giữ nguyên các từ trong danh sách bảo lưu và các từ viết tắt toàn chữ hoa (API, IDEs...).
    Args:
        t (str): Tiêu đề cần chuyển đổi.
        preserve (set): Tập hợp các từ cần giữ nguyên chữ hoa chữ thường.
    """
    out = []
    for i, w in enumerate(t.split()):
        if w in preserve or re.fullmatch(r"[A-Z]{2,}s?", w): out.append(w); continue
        lw = w.lower()
        out.append(lw if (lw in SMALL and i) else lw[:1].upper() + lw[1:])
    return " ".join(out)


def strip_watermarks(text, log, min_count=20):
    """
    Nhận diện và loại bỏ các watermark (dấu hiệu nhận dạng) trong văn bản đầu vào dựa trên các mẫu URL phổ biến. Các watermark được xác định bằng cách đếm số lần xuất hiện của chúng và chỉ loại bỏ những watermark xuất hiện nhiều hơn hoặc bằng `min_count`. Các watermark bị loại bỏ sẽ được ghi lại trong nhật ký.
    Args:
        text (str): Văn bản đầu vào cần xử lý.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        min_count (int): Ngưỡng số lần xuất hiện để xác định watermark cần loại bỏ.
    """
    cnt = collections.Counter(re.findall(r"www\.[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+", text))
    for tok, n in cnt.items():
        if n >= min_count:
            text = re.sub(r"[ \t]*" + re.escape(tok) + r"[ \t]*", " ", text)
            log.note("watermark_tokens_removed", n)
    return "\n".join(l.strip() if not l.startswith(("    ", "|")) else l for l in text.split("\n"))

# ------------------------------------------------------- stage 0: ingest --
def normalize(text):
    '''
    Chuẩn hóa văn bản đầu vào bằng cách thực hiện các bước sau:
    1. Chuẩn hóa Unicode sang dạng NFC.
    2. Thay thế các ký tự xuống dòng khác nhau bằng ký tự xuống dòng chuẩn "\n".
    3. Loại bỏ các ký tự BOM và soft hyphen.
    4. Thay thế các ligature (ký tự kết hợp) bằng các ký tự tương ứng.
    5. Loại bỏ các ký tự không mong muốn như "(cid:136)" và các ký tự "(cid:...)" khác.
    6. Loại bỏ các bình luận HTML.
    7. Loại bỏ khoảng trắng thừa ở cuối mỗi dòng.
    Args:
        text (str): Văn bản đầu vào cần chuẩn hóa.
    '''
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = text.replace("\ufeff", "").replace("\u00ad", "")
    for a, b in LIGATURES.items(): text = text.replace(a, b)
    text = re.sub(r"\(cid:136\)", "-", text)       # converter bullet artefact
    text = re.sub(r"\(cid:\d+\)", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return "\n".join(l.rstrip() for l in text.split("\n"))


# --------------------------------------------------------- stage 1: parse --
HEADING = re.compile(r"^(#{1,6}) (.*)$")
def parse(text):
    '''
    Phân tích văn bản đầu vào thành các khối (blocks) dựa trên các loại khối khác nhau như heading, paragraph, code block và table. Mỗi khối được lưu trữ dưới dạng đối tượng Block với thông tin về loại khối, nội dung văn bản, cấp độ tiêu đề (nếu có), siêu dữ liệu và dòng nguồn.
    Args:
        text (str): Văn bản đầu vào cần phân tích.
    '''
    lines, blocks, i = text.split("\n"), [], 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            j, buf = i + 1, []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(lines[j]); j += 1
            blocks.append(Block("code", "\n".join(buf), meta={"lang": l[3:].strip(), "fenced": True}, line=i + 1))
            i = j + 1; continue
        if l.startswith("|"):
            j, rows = i, []
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(lines[j]); j += 1
            blocks.append(Block("table", "\n".join(rows), line=i + 1)); i = j; continue
        m = HEADING.match(l)
        if m:
            blocks.append(Block("heading", m.group(2).strip(), level=len(m.group(1)), line=i + 1))
        elif l.strip():
            blocks.append(Block("para", l.strip(), line=i + 1))
        i += 1
    return blocks


# --------------------------------------------- stage 2: tables / TOC ------
SEP_ROW = re.compile(r"^\|[\s\-:|]+\|?$")
TOC_TAIL = re.compile(r"(?:(?:\. ?){3,}|\s)\**(?:\d{1,4}|[ivxlc]{1,6})\**$", re.I)
LEAD = re.compile(r"^(?:(?:Part|Chapter|Appendix|Project)\s+(?:[IVXLC]+|\d+|[A-Z])\b[:.]?\s*|\d+(?:\.\d+)*\.?\s+)", re.I)

def table_rows(b):
    '''
    Chuyển đổi văn bản của một khối bảng thành danh sách các hàng, mỗi hàng là danh sách các ô. Loại bỏ các hàng phân cách và làm sạch HTML nội tuyến trong các ô.
    Args:
        b (Block): Khối bảng cần xử lý.
    '''
    rows = []
    for r in b.text.split("\n"):
        if SEP_ROW.match(r.strip()): continue
        cells = [clean_inline_html(c.replace("**", "")) for c in r.strip().strip("|").split("|")]
        rows.append(cells)
    return rows

ENTRY_SEC = re.compile(r"^(?P<num>\d+(?:\.\d+)+)\.?\s+(?P<title>\S.*)$")
ENTRY_CH = re.compile(r"^(?:Chapter\s+)?(?P<num>\d{1,2})[:.]?\s+(?P<title>[A-Z].*)$")
ENTRY_PART = re.compile(r"^(?:Part\s+)?(?P<num>[IVXL]{1,5})[:.]?\s+(?P<title>[A-Z].*)$")

def toc_entry(raw):
    """
    Phân tích một dòng văn bản từ mục lục (TOC) để xác định loại mục lục (section, chapter, part), số và tiêu đề. Nếu dòng không khớp với bất kỳ mẫu nào, trả về None.
    Args:
        raw (str): Dòng văn bản từ mục lục cần phân tích.
    """
    t = re.sub(r"(?:\. ?){2,}.*$", "", raw)
    t = TOC_TAIL.sub("", t).strip(" .")
    for role, rx in (("section", ENTRY_SEC), ("chapter", ENTRY_CH), ("part", ENTRY_PART)):
        m = rx.match(t)
        if m and len(m["title"]) > 2: return role, m["num"], m["title"].strip()
    return None

def is_toc_line(t):
    """
    Kiểm tra một dòng văn bản có phải là dòng của mục lục dạng text thường hay không. Một dòng mục lục phải có dấu chấm dẫn (. . . .) hoặc là một mục có số chương/số mục (ví dụ "5.3 Array Indexing", "IV Matrices") kèm số trang ở cuối. Chỉ kiểm tra "kết thúc bằng một con số" là không đủ vì code, bảng số liệu và chỉ mục cuối sách cũng khớp mẫu đó.
    Args:
        t (str): Dòng văn bản cần kiểm tra.
    """
    if len(t) >= 120: return False
    if re.search(r"(?:\. ?){3,}", t): return True
    return bool(TOC_TAIL.search(t) and toc_entry(t))

INDEX_LINE = re.compile(r"^[A-Za-z][^\n]{1,60}?(?:,\s*\d+(?:[\u2013\-]\d+)?)+\s*$")
def stage_index_entries(blocks, log):
    """
    Loại bỏ chỉ mục (index) cuối sách, gồm các dòng dạng "Reed, Bruce, 400" hoặc "local, 23-25, 46". Chỉ áp dụng cho các đoạn có ít nhất 8 dòng liên tiếp nằm trong 20% cuối của tài liệu. Các dòng bị loại bỏ được ghi vào nhật ký với lý do "index_entries".
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    """
    n, out, i = len(blocks), [], 0
    while i < n:
        j = i
        while i >= n * 0.8 and j < n and blocks[j].kind == "para" and INDEX_LINE.match(blocks[j].text): j += 1
        if j - i >= 8:
            for b in blocks[i:j]: log.drop("index_entries", b.text, b.line)
            i = j
        else: out.append(blocks[i]); i += 1
    return out

TOC_ENTRY_START = re.compile(r"^(?:(?:Chapter|Part)\s+[\dIVXLC]+|\d+(?:\.\d+)*)\.?\s+\S")
def toc_line_at(blocks, k):
    """
    Kiểm tra khối thứ k có phải là một dòng mục lục hay không, kể cả khi tiêu đề mục bị xuống dòng (ví dụ "1.2 Scope, Terminology, Prediction," rồi "and Data 5"). Một dòng bắt đầu bằng số mục nhưng chưa có số trang sẽ được ghép với tối đa 2 dòng tiếp theo.
    Args:
        blocks (list): Danh sách các khối văn bản.
        k (int): Chỉ số khối cần kiểm tra.
    Returns:
        tuple: (số khối đã dùng, văn bản mục đã ghép) hoặc None nếu không phải dòng mục lục.
    """
    b = blocks[k]
    if b.kind != "para": return None
    if is_toc_line(b.text): return 1, b.text
    if TOC_ENTRY_START.match(b.text) and not TOC_TAIL.search(b.text):
        joined = b.text
        for m in (1, 2):
            if k + m >= len(blocks) or blocks[k + m].kind != "para": return None
            joined = joined + " " + blocks[k + m].text
            if is_toc_line(joined): return m + 1, joined
    return None

def stage_toc_plain(blocks, log, toc_entries):
    """
    Xác định các đoạn văn bản liên tiếp (từ 8 dòng trở lên) là mục lục dạng text thường, tức là các dòng thỏa is_toc_line. Mỗi đoạn được thay bằng một khối "toc", các mục (chương, phần, mục) được lưu vào toc_entries để khôi phục heading về sau, và từng dòng bị loại bỏ được ghi vào nhật ký với lý do "toc_plain". Mục lục nhỏ ở đầu mỗi chương cũng được nhận diện ở đây nhưng không còn quyết định điểm cắt front matter.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        toc_entries (list): Danh sách để lưu trữ các mục TOC được tìm thấy.
    """
    out, i = [], 0
    while i < len(blocks):
        j, entries = i, []
        while j < len(blocks):
            hit = toc_line_at(blocks, j)
            if hit is None: break
            consumed, joined = hit
            entries.append(joined); j += consumed
        if len(entries) >= 8:
            for joined in entries:
                e = toc_entry(joined)
                if e: toc_entries.append(e)
            for b in blocks[i:j]: log.drop("toc_plain", b.text, b.line)
            out.append(Block("toc", line=blocks[i].line)); i = j
        else:
            out.append(blocks[i]); i += 1
    return out

def stage_inject_headings(blocks, log, toc_entries):
    """
    Khôi phục các heading bị converter làm mất bằng cách đối chiếu với các mục của mục lục (TOC). Mỗi mục TOC chưa có heading tương ứng sẽ được tạo từ dòng text trùng khớp đầu tiên (không có số trang ở cuối); các dòng trùng khớp về sau, hoặc có số trang, được coi là header chạy và bị loại bỏ. Heading mà converter đã tạo đúng được giữ nguyên và đánh dấu là đã có. Chỉ những heading không có trong TOC VÀ trông giống comment code (tiêu đề giả) mới bị hạ xuống thành đoạn văn. Các mục subsection dạng x.y.z được thêm nếu mục cha x.y có trong TOC.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        toc_entries (list): Danh sách các mục TOC được tìm thấy.
    """
    toc_entries = list(dict.fromkeys(toc_entries))          # chapter mini-TOCs repeat entries
    if not toc_entries: return blocks
    if len(toc_entries) < 10: return blocks
    want = {squash(f"{num} {title}"): (role, num, title) for role, num, title in toc_entries}
    want.update({squash(title): (role, num, title) for role, num, title in toc_entries if role != "section"})
    titles = {squash(t) for _, _, t in toc_entries}
    done, out, injected = set(), [], 0
    for b in blocks:                                         # headings the converter already got right
        if b.kind == "heading":
            raw = strip_md(b.text)
            alt = re.sub(r"^Chapter\s+(?![IVXLC]+\b|\d)", "", raw)
            hit0 = want.get(squash(raw)) or (want.get(squash(LEAD.sub("", raw))) if squash(LEAD.sub("", raw)) in titles else None) \
                   or (want.get(squash(alt)) if squash(alt) in titles else None)
            if hit0: done.add(hit0[1:])
    skip_next = False
    for idx, b in enumerate(blocks):
        if skip_next: skip_next = False; continue
        if b.kind == "para":
            raw = clean_inline_html(strip_md(b.text))
            nxt = blocks[idx + 1] if idx + 1 < len(blocks) else None
            if (nxt is not None and nxt.kind == "para" and len(raw) < 80 and len(nxt.text) < 80
                    and not want.get(squash(raw)) and want.get(squash(raw + " " + clean_inline_html(strip_md(nxt.text))))):
                raw = raw + " " + clean_inline_html(strip_md(nxt.text)); skip_next = True      # heading wrapped over two lines
                b = Block("para", raw, line=b.line)
            bare = re.sub(r"(?:\. ?){2,}.*$", "", raw)
            has_page = bool(re.search(r"\s\d{1,4}$", bare))
            key = squash(re.sub(r"\s+\d{1,4}$", "", bare))
            hit = want.get(key)
            sub = re.match(r"^(\d+\.\d+\.\d+)\.?\s+([A-Z][^.]{2,70})$", raw)
            if sub and not hit and any(r[1] == sub.group(1).rsplit(".", 1)[0] for r in toc_entries):
                out.append(Block("heading", f"{sub.group(1)} {sub.group(2)}", level=4, line=b.line, meta={"injected": True}))
                injected += 1; continue
            if hit and len(raw) < 120:
                role, num, title = hit
                if hit[1:] in done or has_page:
                    log.drop("running_header_toc", b.text, b.line); continue
                done.add(hit[1:]); injected += 1
                text = {"section": f"{num} {title}", "chapter": f"Chapter {num}: {title}", "part": f"Part {num}: {title}"}[role]
                out.append(Block("heading", text, level={"part": 1, "chapter": 2, "section": 3}[role], line=b.line,
                                 meta={"injected": True})); continue
        out.append(b)
    log.note("headings_injected_from_toc", injected)
    if injected:                      # the converter's own headings were unreliable (e.g. '# comment' lines)
        fixed = []
        for b in out:
            raw = strip_md(b.text) if b.kind == "heading" else ""
            known = squash(raw) in want or squash(LEAD.sub("", raw)) in titles
            fake = is_fake_heading(raw, NUMBERED.match(raw + " x")) or raw[:1].islower()
            if b.kind == "heading" and not b.meta.get("injected") and not known and fake:        # only real code-comment lookalikes
                fixed.append(Block("para", "# " + raw, line=b.line)); log.note("heading_to_code_comment")
            else: fixed.append(b)
        out = fixed
    return out

def stage_tables(blocks, log, lexicon, toc_entries):
    """
    Xử lý các khối bảng trong danh sách các khối văn bản đầu vào. Nếu một bảng có nhiều hàng và có tỷ lệ cao các dòng phù hợp với mẫu mục lục (TOC), nó sẽ được coi là một bảng TOC và các mục TOC sẽ được thêm vào danh sách toc_entries. Nếu một bảng có nhiều hàng và có tỷ lệ cao các dòng là mã nguồn, nó sẽ được chuyển đổi thành một khối mã nguồn. Nếu một bảng có ít hàng, nó sẽ được tách ra thành các đoạn văn bản riêng biệt. Các bảng còn lại sẽ được giữ nguyên.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        lexicon (dict): Từ điển để lưu trữ các tiêu đề từ mục lục.
        toc_entries (list): Danh sách các mục TOC được tìm thấy.
    """
    out = []
    for b in blocks:
        if b.kind != "table": out.append(b); continue
        rows = table_rows(b)
        joined = [" ".join(c for c in r if c) for r in rows]
        toc = sum(1 for j in joined if TOC_TAIL.search(j))
        if len(rows) >= 5 and toc / len(rows) >= 0.6:
            for j in joined:
                e = toc_entry(j)
                if e: toc_entries.append(e)
                t = re.sub(r"(?:\. ?){2,}.*$", "", j)
                t = LEAD.sub("", TOC_TAIL.sub("", t)).strip(" .")
                if len(t) > 2: lexicon.setdefault(squash(t), t)
            log.drop("toc_table", f"{len(rows)} rows", b.line)
            out.append(Block("toc", line=b.line)); continue
        if len(rows) >= 3 and sum(is_code_line(j) for j in joined) / len(rows) >= 0.5:
            out.append(Block("code", "\n".join(joined), meta={"lang": "python", "n": len(rows), "from_table": True}, line=b.line))
            log.note("code_tables_to_fence"); continue
        if len(rows) <= 2:                       # 1-row tables = layout fragments
            for j in joined:
                if j: out.append(Block("para", j, line=b.line, meta={"from_table": True}))
            log.note("table_unwrapped"); continue
        b.text = "\n".join("| " + " | ".join(r) + " |" if k != 1 else
                           "| " + " | ".join(r) + " |\n|" + "---|" * len(r)
                           for k, r in enumerate(rows))
        out.append(b)
    return out


def opening_match(text, phrases):
    """
    Kiểm tra xem văn bản đầu vào có khớp với bất kỳ cụm từ mở đầu nào trong danh sách cụm từ cho trước hay không. Văn bản được chuẩn hóa bằng cách loại bỏ Markdown và chuyển đổi thành chữ thường trước khi so sánh. Nếu văn bản chứa các chữ cái được phân tách bằng khoảng trắng, nó sẽ được kiểm tra bằng cách loại bỏ khoảng trắng và so sánh với các cụm từ đã chuẩn hóa.
    Args:
        text (str): Văn bản đầu vào cần kiểm tra.
        phrases (list): Danh sách các cụm từ mở đầu để so sánh.
    """
    t = strip_md(text).lower()
    if spaced_letters(text):
        return any(squash(t).startswith(squash(p)) for p in phrases)
    return any(re.match(re.escape(p) + r"(?![a-z0-9])", t) for p in phrases)

def stage_front_matter(blocks, log, lexicon, cfg):
    """
    Xác định và loại bỏ phần mở đầu (front matter) của sách. Chỉ cụm mục lục ĐẦU TIÊN (nằm trong 10% đầu tài liệu) mới được dùng để xác định điểm cắt: các khối mục lục cách nhau tối đa 80 khối được gộp thành một cụm, và cụm dừng lại khi gặp heading mở đầu chương hoặc phần. Các mục lục nhỏ ở đầu mỗi chương vẫn bị loại bỏ nhưng không làm dịch điểm cắt. Điểm cắt là heading mở đầu đầu tiên sau cụm mục lục, và không bao giờ vượt quá tỷ lệ tối đa trong cấu hình (front_matter_max_ratio_toc hoặc front_matter_max_ratio). Các tiêu đề trong phần bị cắt được thêm vào từ điển lexicon.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        lexicon (dict): Từ điển để lưu trữ các tiêu đề từ phần mở đầu.
        cfg (dict): Cấu hình chứa các cụm từ mở đầu và tỷ lệ tối đa của phần mở đầu.
    """
    n = len(blocks)
    toc_all = [i for i, b in enumerate(blocks) if b.kind == "toc"]
    cluster = []
    if toc_all and toc_all[0] < n * 0.10:                  # the real TOC starts near the top
        cluster = [toc_all[0]]
        for i in toc_all[1:]:
            opener = any(blocks[k].kind == "heading" and re.match(r"(chapter|part)\b|\d{1,2}$", strip_md(blocks[k].text), re.I)
                         for k in range(cluster[-1] + 1, i))
            if i - cluster[-1] <= 80 and not opener: cluster.append(i)    # same TOC, interleaved with page headers
            else: break                                    # chapter-opening mini contents: not the book TOC
    start_from = (cluster[-1] + 1) if cluster else 0
    limit = min(n - 1, int(n * (cfg["front_matter_max_ratio_toc"] if cluster else cfg["front_matter_max_ratio"])) + 1)
    cut = 0
    for i in range(start_from, limit + 1):
        if blocks[i].kind == "heading" and opening_match(blocks[i].text, cfg["opening_phrases"]):
            cut = i; break
    else:
        cut = start_from if cluster else 0
    if cut > limit:                                        # never cut a big chunk of the book on a guess
        log.note("front_matter_cut_skipped")
        cut = start_from if start_from <= limit else 0
    for b in blocks[:cut]:                                 # harvest title lexicon from headings
        if b.kind == "heading":
            t = LEAD.sub("", strip_md(b.text)).strip()
            if t and not spaced_letters(t): lexicon.setdefault(squash(t), t)
    for b in blocks[:cut]:
        if b.kind != "toc": log.drop("front_matter", b.text, b.line)
    return [b for b in blocks[cut:] if b.kind != "toc"]


# ------------------------------------------------ stage 3: headings --------
LABEL = re.compile(r"^(?P<label>Part|Chapter|Appendix|Project)\s+(?P<num>[IVXLC]+|\d+|[A-Z])\b[:.]?\s*(?P<rest>.*)$", re.I)
BARE = re.compile(r"^(?P<num>\d{1,2}|[A-D])$")
NUMBERED = re.compile(r"^(?P<num>(?:\d+|[A-Z])(?:\.\d+){1,3})\.?\s+\S")
CAPTION = re.compile(r"^(Listing|Figure|Table)\s+\d")

CODE_IN_HEAD = re.compile(r"(\s=\s|==|\bimport\s|\bdef\s|>>>|\$\s|</?mark>|[{};]\s*$|\)\s*:\s*$|->|\bprint\(|\w\(.*,.*\))")
def is_fake_heading(text, numbered):
    """
    Xác định xem một tiêu đề có phải là tiêu đề giả mạo (do converter nâng code, comment, công thức hoặc câu văn thành heading) hay không dựa trên các tiêu chí sau:
    0. Nếu tiêu đề không bắt đầu bằng chữ, số, dấu ngoặc kép cong, "#1" hoặc "__" (ví dụ "(comment)", ".T ...", "$ pip install"), nó được coi là tiêu đề giả mạo.
    1. Nếu tiêu đề chứa ký hiệu toán học (∑, Θ, ∈, ...), nó được coi là tiêu đề giả mạo.
    2. Nếu tiêu đề đã được đánh số (numbered), nó không phải là tiêu đề giả mạo.
    3. Nếu tiêu đề chứa nhiều hơn 16 từ, nó được coi là tiêu đề giả mạo.
    4. Nếu tiêu đề chứa mã nguồn (theo mẫu CODE_IN_HEAD), nó được coi là tiêu đề giả mạo.
    5. Nếu tiêu đề chứa nhiều hơn 6 từ, bắt đầu bằng chữ thường và không khớp với mẫu LABEL, nó được coi là tiêu đề giả mạo.
    Args:
        text (str): Văn bản tiêu đề cần kiểm tra.
        numbered (bool): Cờ cho biết tiêu đề đã được đánh số hay chưa.
    """
    if re.search(r"[\u2200-\u22ff\u0398\u03a3\u03a9]", text): return True        # math symbols
    if not re.match(r"[A-Za-z0-9\u201c\u2018\u00ab]|#\d|_+[A-Za-z0-9]", text): return True   # '(comment)', '.T ...', '$ cmd'; curly quotes, '#1:' and '__init__' are fine
    if numbered: return False
    words = text.split()
    if len(words) > 16: return True
    if CODE_IN_HEAD.search(text): return True
    if len(words) > 6 and text[0].islower() and not LABEL.match(text): return True
    return False

def heading_info(b):
    """
    Trích xuất thông tin từ một khối tiêu đề, bao gồm văn bản đã làm sạch, cờ in đậm, cờ in nghiêng và cờ in đậm + nghiêng.
    Args:
        b (Block): Khối tiêu đề cần xử lý.
    """
    raw = b.text
    bold = raw.startswith("**")
    italic_only = bool(re.fullmatch(r"_[^_].*_", raw.strip()))
    bi = bool(re.search(r"\*\*_|_\*\*", raw))
    text = clean_inline_html(strip_md(raw))
    return text, bold, bi, italic_only

def segment(squashed, vocab, surface):
    """
    Ngắt văn bản đã được chuẩn hóa (squashed) thành các từ dựa trên từ điển vocab và ánh xạ bề mặt surface. Sử dụng thuật toán lập trình động để tìm phân đoạn tối ưu dựa trên xác suất log của các từ trong vocab. Các từ có tần suất xuất hiện cao hơn sẽ được ưu tiên hơn.
    Args:
        squashed (str): Văn bản đã được chuẩn hóa cần phân đoạn.
        vocab (dict): Từ điển chứa các từ và tần suất xuất hiện của chúng.
        surface (dict): Ánh xạ từ các từ đã chuẩn hóa sang dạng bề mặt của chúng.
    """

    total = sum(vocab.values()) or 1
    n = len(squashed); best = [(0.0, None)] + [(-1e9, None)] * n
    for i in range(1, n + 1):
        for j in range(max(0, i - 20), i):
            w = squashed[j:i]; c = vocab.get(w, 0)
            if len(w) == 1 and w not in ("a", "i"): continue
            if c >= 2 and best[j][0] > -1e8:
                sc = best[j][0] + math.log(c / total)       # unigram log-probability: fewer, likelier words win
                if sc > best[i][0]: best[i] = (sc, j)
    if best[n][1] is None: return None
    words, i = [], n
    while i > 0: j = best[i][1]; words.append(squashed[j:i]); i = j
    return [surface.get(w, w) for w in reversed(words)]

def repair_split_words(title, vocab):
    '''
    Sửa chữa các từ bị tách ra trong tiêu đề bằng cách kết hợp các từ liền kề nếu chúng xuất hiện trong từ điển vocab với tần suất đủ cao. Nếu một cặp từ liền kề có thể được kết hợp thành một từ hợp lệ, chúng sẽ được thay thế bằng từ hợp lệ đó.
    Args:
        title (str): Tiêu đề cần sửa chữa.
        vocab (dict): Từ điển chứa các từ và tần suất xuất hiện của chúng.

    '''
    toks, out, i = title.split(), [], 0
    while i < len(toks):
        if i + 1 < len(toks) and toks[i + 1][:1].isupper() and toks[i + 1][1:].islower() and toks[i][:1].isalpha():
            merged = (toks[i] + toks[i + 1]).lower()
            if vocab.get(merged, 0) >= 2 and vocab.get(toks[i].lower(), 0) < 3:
                out.append(merged[:1].upper() + merged[1:] if i == 0 or not toks[i][0].islower() else merged); i += 2; continue
        out.append(toks[i]); i += 1
    return " ".join(out)

def stage_headings(blocks, log, lexicon, cfg):
    """
    Xử lý các khối tiêu đề trong danh sách các khối văn bản đầu vào. Các bước chính: (a) loại bỏ heading giả (comment code, câu văn, công thức, caption, header chạy lặp lại, số mục bị lặp); nếu cấp 1 của sách chủ yếu là số chương/nhãn thì mọi heading cấp 1 khác được coi là comment code; (b) ghép nhãn "Chapter N"/số chương với tên chương, cả khi tên chương đứng SAU hoặc TRƯỚC số chương, và khôi phục tiêu đề viết cách chữ bằng từ điển mục lục hoặc bằng từ vựng của chính cuốn sách; (c) chuẩn hóa chữ hoa/thường và loại bỏ trùng lặp "Chapter N: ..." ; (d) gán cấp: Part=1, Chapter=2, mục x.y=3, mục x.y.z=4, tiêu đề không đánh số theo cấp markdown gốc.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        lexicon (dict): Từ điển để lưu trữ các tiêu đề từ phần mở đầu và mục lục.
        cfg (dict): Cấu hình chứa các từ được bảo lưu và các cài đặt khác.
    """
    pres = set(cfg["preserve_words"])
    vocab = collections.Counter(w for b in blocks if b.kind == "para"
                                for w in re.findall(r"[a-z][a-z\-]{2,}", b.text.lower()))
    heads = [b for b in blocks if b.kind == "heading"]
    info = {id(b): heading_info(b) for b in heads}
    bold_frac = sum(1 for b in heads if info[id(b)][1]) / max(1, len(heads))
    plain_squash = {squash(info[id(b)][0]) for b in heads if not info[id(b)][3]}

    svocab = collections.Counter(w for b in blocks if b.kind == "para" for w in re.findall(r"[a-z]+", b.text.lower()))
    surface = {}
    forms = collections.defaultdict(collections.Counter)
    for b in blocks:
        if b.kind == "para":
            for w in re.findall(r"[A-Za-z]{2,}", b.text): forms[w.lower()][w] += 1
    for lw, c in forms.items():
        top, n = c.most_common(1)[0]
        if n >= 3 and not top.islower() and not top.istitle(): surface[lw] = top      # APIs, JSON, HTTP
    def resolve(text):
        """Khôi phục một tiêu đề viết cách chữ bằng từ điển mục lục, nếu không có thì tách từ bằng từ vựng của chính cuốn sách."""
        hit = lexicon.get(squash(text))
        if hit and (spaced_letters(text) or hit != text): return hit
        if spaced_letters(text):
            m = LABEL.match(text)
            core = m["rest"] if m and m["rest"] else text
            seg = segment(re.sub(r"[^a-z]", "", core.lower()), svocab, surface)
            if seg and len(seg) <= 10:
                out = smart_title(" ".join(seg), pres | set(surface.values()))
                log.note("spaced_heading_segmented")
                return (f"{m['label'].title()} {m['num']}: {out}" if m and m["rest"] else out)
            log.note("spaced_heading_unresolved")
        return text

    # 3a. non-headings in disguise, echoes of running headers
    lvl1 = [info[id(b)][0] for b in heads if b.level == 1]
    lvl1_labels = sum(1 for t in lvl1 if BARE.match(t) or LABEL.match(t))
    lvl1_is_labels = len(lvl1) >= 5 and lvl1_labels / len(lvl1) >= 0.5      # '# 2', '# Chapter 3' ...
    stage, seen_num = [], set()
    for b in blocks:
        if b.kind != "heading": stage.append(b); continue
        text, bold, bi, italic = info[id(b)]
        text = re.sub(r"^(\d+(?:\.\d+)+)\.\s", r"\1 ", text)           # '8.3.' -> '8.3'
        if italic and squash(text) in plain_squash and not FILELIKE.search(text):
            log.drop("running_header_heading", text, b.line); continue
        mnum = re.match(r"^(\d+(?:\.\d+)+)\.?\s+(\S.*)$", text)
        if mnum:                                   # section numbers are unique: later repeats are page headers
            k = squash(text)
            if k in seen_num: log.drop("running_header_heading", text, b.line); continue
            seen_num.add(k)
        if squash(text) in set(cfg["callout_labels"]):
            stage.append(Block("para", f"**~~{text}~~**", line=b.line)); continue
        if lvl1_is_labels and b.level == 1 and not (BARE.match(text) or LABEL.match(text)):
            stage.append(Block("para", "# " + text, line=b.line, meta={"was_heading": True}))   # code comment
            log.note("heading_to_code_comment"); continue
        prev = stage[-1] if stage else None
        if (text.endswith("!") and prev is not None and prev.kind == "para" and prev.text.rstrip().endswith(":")
                and not LABEL.match(text) and not BARE.match(text)):
            stage.append(Block("para", text, line=b.line)); continue            # program output, not a heading
        if is_fake_heading(text, mnum):
            stage.append(Block("para", text, line=b.line)); log.drop("heading_demoted_kept_as_text", text, b.line); continue
        if (CAPTION.match(text) or text.startswith("`") or re.search(r"\(\d+\.\d+\)$", text)):
            stage.append(Block("para", text, line=b.line)); continue
        if bold_frac >= 0.9 and not bold and (b.level == 1 or len(text) > 40 or re.search(r"[()=\[\]{}:\"']", text)):
            stage.append(Block("para", "# " + text, line=b.line, meta={"was_heading": True}))
            log.note("heading_to_code_comment"); continue
        b.meta.update(text=text, bold=bold, bi=bi, orig=b.level, display=spaced_letters(text))
        stage.append(b)

    # 3b. label + title merge, roles
    out, i, first_chapter_seen = [], 0, False
    while i < len(stage):
        b = stage[i]
        if b.kind != "heading": out.append(b); i += 1; continue
        t = b.meta["text"]
        m, bare = LABEL.match(t), BARE.match(t)
        if (m and not m["rest"]) or bare:
            label = m["label"].title() if m else ("Appendix" if t.isalpha() else "Chapter")
            num = m["num"] if m else t
            nxt = stage[i + 1] if i + 1 < len(stage) else None
            title = ""
            if nxt is not None and nxt.kind == "heading" and not (LABEL.match(nxt.meta["text"]) or BARE.match(nxt.meta["text"])):
                title = resolve(nxt.meta["text"]); i += 1
            elif nxt is not None and nxt.kind == "para" and re.fullmatch(r"\*\*[^*]{2,80}\*\*", nxt.text):
                title = resolve(clean_inline_html(strip_md(nxt.text))); i += 1      # title delivered as bold paragraph
            if not title and out and out[-1].kind == "heading":                    # title printed BEFORE the number
                pm = re.match(r"^Chapter\s+(?![IVXLC]+\b|\d)(.+)$", out[-1].meta.get("text", ""))
                if pm: title = resolve(pm.group(1)); out.pop()
            full = f"{label} {num}" + (f": {title}" if title else "")
            b.meta.update(text=full, role="part" if label in ("Part", "Project") else "chapter")
        elif m:
            b.meta.update(text=f"{m['label'].title()} {m['num']}: {resolve(m['rest'])}",
                          role="part" if m["label"].lower() in ("part", "project") else "chapter")
        else:
            b.meta["text"] = resolve(t)
            if b.meta["display"]: b.meta["role"] = "chapter"     # display-font title, e.g. Preface
            elif not first_chapter_seen and re.match(r"(?i)(foreword|preface|introduction)\b", b.meta["text"]):
                b.meta["role"] = "chapter"                       # front-matter titles before the first chapter
        if b.meta.get("role") == "chapter" and (m or bare): first_chapter_seen = True
        out.append(b); i += 1

    seen_ch, dedup = set(), []
    for b in out:
        if b.kind == "heading" and b.meta.get("role") in ("part", "chapter") and ":" in b.meta["text"]:
            k = squash(b.meta["text"])
            if k in seen_ch: log.drop("duplicate_chapter_heading", b.meta["text"], b.line); continue
            seen_ch.add(k)
        dedup.append(b)
    out = dedup

    # 3c. canonical casing across variants of the same heading
    groups = collections.defaultdict(list)
    for b in out:
        if b.kind == "heading": groups[squash(LEAD.sub("", b.meta["text"]))].append(b.meta["text"])
    canon = {}
    for key, variants in groups.items():
        if key in lexicon and not case_chaos(lexicon[key], pres):
            canon[key] = lexicon[key]; continue
        best = collections.Counter(variants).most_common()
        good = [v for v, _ in best if not case_chaos(v, pres)]
        canon[key] = good[0] if good else None
    for b in out:
        if b.kind != "heading": continue
        t = b.meta["text"]; key = squash(LEAD.sub("", t))
        pre = t[: len(t) - len(LEAD.sub("", t))]
        c = canon.get(key)
        if c and not LABEL.match(t): t = pre + LEAD.sub("", c) if pre else c
        elif case_chaos(t, pres): t = pre + smart_title(LEAD.sub("", t), pres)
        if b.meta.get("role") in ("part", "chapter") and ":" in t:
            head, _, tail = t.partition(": ")
            if not LABEL.match(head + " x") and not head.startswith(("Part", "Chapter", "Appendix", "Project")): head = smart_title(head, pres)
            t = head + ": " + smart_title(tail, pres)
        elif b.meta.get("role") == "chapter" and not LABEL.match(t):
            t = smart_title(t, pres)
        elif t.islower() and len(t.split()) >= 2: t = smart_title(t, pres)
        t2 = repair_split_words(t, vocab)
        if t2 != t: log.note("split_words_repaired"); t = t2
        b.meta["text"] = t

    # 3d. levels: part=1 chapter=2 numbered=3/4 unnumbered by emphasis or rank
    un = [b for b in out if b.kind == "heading" and "role" not in b.meta
          and not NUMBERED.match(b.meta["text"] + " x")]
    emph_variety = cfg.get("emphasis_levels", False) and len({b.meta["bi"] for b in un if b.meta["orig"] > 1}) > 1
    cnt = collections.Counter(b.meta["orig"] for b in un if b.meta["orig"] > 1)
    major = sorted(l for l, c in cnt.items() if c / max(1, sum(cnt.values())) >= 0.05)
    ranks = {l: major.index(min(major, key=lambda m: abs(m - l))) for l in cnt} if major else {}
    prev = 0
    for b in out:
        if b.kind != "heading": continue
        t = b.meta["text"]
        if b.meta.get("role") == "part": lvl = 1
        elif b.meta.get("role") == "chapter": lvl = 2
        elif (n := NUMBERED.match(t + " x")):
            lvl = 3 if n["num"].count(".") == 1 else 4
        elif b.meta["orig"] == 1: lvl = 2
        elif emph_variety: lvl = 4 if b.meta["bi"] else 3
        else: lvl = min(4, 3 + ranks.get(b.meta["orig"], 0))
        if prev: lvl = min(lvl, prev + 1)
        b.level, prev = lvl, lvl
        b.text = t
    return out


# ------------------------------------------------- stage 4: code -----------
CODE_START = re.compile(
    r"^(?:- )?(?:>>>|\.\.\.\s|\$ |C:\\>|def |class |import |from \S+ import |for .+ in .+:|if .+:|elif |else:|"
    r"while .+:|try:|except\b|with .+:|return\b|print\(|@\w|#!|# |\{%|\{\{|</?[a-zA-Z!]|"
    r"[A-Za-z_][\w.\[\]]*\s*[+\-*/]?=\s*\S|[A-Za-z_][\w.]*\(.*\)$)")
PROSE4 = re.compile(r"\b[a-z]{3,} [a-z]{3,} [a-z]{3,} [a-z]{3,}\b")
BOLD_INLINE = re.compile(r"(?<!\S)\*\*(?=\S)(.+?)(?<=\S)\*\*(?!\S)")

CONV_TAGS = re.compile(r"</?(?:mark|u|sup|sub|br)\s*/?>")
def is_code_line(s):
    """
    Xác định xem một dòng văn bản có phải là dòng mã nguồn hay không. Trước khi kiểm tra, các thẻ do converter chèn vào (<mark>, <u>, <sup>, <sub>, <br>) được bỏ đi để chúng không bị tính như ký hiệu code. Các tiêu chí:
    1. Nếu dòng bắt đầu bằng "Listing" hoặc kết thúc bằng dấu câu và chứa ít nhất bốn từ liên tiếp, nó không được coi là dòng mã nguồn.
    2. Nếu dòng khớp với mẫu CODE_START, nó được coi là dòng mã nguồn trừ khi nó giống một câu văn dài.
    3. Nếu dòng được bao bởi dấu gạch dưới (in nghiêng), hoặc có dạng công thức với biến in nghiêng bên trái dấu bằng (ví dụ "_C_ = ..."), nó không được coi là dòng mã nguồn.
    4. Nếu tỷ lệ ký tự đặc biệt lớn hơn hoặc bằng 0.14, dòng có ít nhất 8 ký tự và không chứa bốn từ liên tiếp, nó được coi là dòng mã nguồn.
    Args:
        s (str): Dòng văn bản cần kiểm tra.
    """
    s = CONV_TAGS.sub("", s)                 # converter markup must not count as code symbols
    s0 = BOLD_INLINE.sub(r"\1", s)
    if re.match(r"^_[A-Za-z][A-Za-z0-9]*_\s*=", s0): return False        # '_C_ = 5/9 ...' italic variable: a formula, not code
    if s0.startswith("Listing") or s0.endswith((".", "!", "?")) and PROSE4.search(s0) : return False
    if CODE_START.match(s0):
        return not (s0.startswith("# ") is False and PROSE4.search(s0) and len(s0.split()) > 14)
    if re.fullmatch(r"_[^_].*_", s0): return False
    sym = sum(s0.count(c) for c in "()[]{}=:<>'\"") / max(1, len(s0))
    return len(s0) >= 8 and sym >= 0.14 and not PROSE4.search(s0)

CODE_EVID = re.compile(r"(^|\n)\s*(def |class |import |from \S+ import |print\(|for .+:|if .+:|while .+:|>>>|\$ |\w[\w.]*\s*=\s*[\w.]+\()")
def classify_fenced(text):
    """
    Phân loại văn bản được đặt trong khối fenced code block thành một trong ba loại: "code", "figure" hoặc "math". Quyết định dựa trên các tiêu chí sau:
    1. Nếu văn bản khớp với mẫu CODE_EVID, nó được phân loại là "code".
    2. Nếu văn bản chứa ít nhất ba thẻ <br> hoặc chứa ít nhất một thẻ <br> và có độ dài nhỏ hơn 30 ký tự, nó được phân loại là "figure".
    3. Nếu văn bản chứa ít nhất một thẻ <sup> hoặc <sub> hoặc chứa ít nhất hai cụm từ được đặt trong dấu gạch dưới (_), nó được phân loại là "math".
    4. Nếu không có tiêu chí nào ở trên được thỏa mãn, văn bản được phân loại là "code".
    Args:
        text (str): Văn bản cần phân loại.
    """
    if CODE_EVID.search(text): return "code"
    n_br = text.count("<br>")
    if n_br >= 3 or (n_br >= 1 and len(text) < 30): return "figure"      # real code never contains <br>
    if text.count("<sup>") + text.count("<sub>") >= 1 or len(re.findall(r"(?<!\w)_[^_\s][^_]*_", text)) >= 2: return "math"
    return "code"

def stage_code(blocks, log, cfg):
    """
    Xử lý các khối mã nguồn. Khối có fence do converter tạo ra được phân loại bằng classify_fenced: văn bản OCR của hình vẽ bị loại bỏ (ghi vào nhật ký), phương trình toán được chuyển thành đoạn văn, phần còn lại giữ là code. Các đoạn văn giống code được bọc fence, các dòng liên tiếp được ghép vào một khối, chú thích tên file ("_base.html_") được tách khỏi code. Cuối cùng gỡ các thẻ <mark>/<u> trong code, gắn cờ "flattened" cho khối code mất xuống dòng ở nguồn và gán ngôn ngữ (python, pycon, console).
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        cfg (dict): Cấu hình chứa các cài đặt liên quan đến xử lý mã nguồn.
    """
    out = []
    for b in blocks:
        if b.kind == "code" and b.meta.get("fenced"):
            kind = classify_fenced(b.text)
            if kind == "figure":
                log.drop("figure_text_fenced", b.text.replace("<br>", " "), b.line, b.line + b.text.count("\n") + 2); continue
            if kind == "math":
                out.append(Block("para", " ".join(b.text.split("\n")), line=b.line, meta={"was_fenced_math": True}))
                log.note("math_blocks_unfenced"); continue
        if b.kind == "para" and not b.meta.get("from_table"):
            mc = re.match(r"^(_[\w./-]+\.\w{1,5}_)\s+(\S.*)$", b.text)         # '_base.html_ <p> ...' caption + code
            if mc and is_code_line(mc.group(2)):
                out.append(Block("para", mc.group(1), line=b.line)); b = Block("para", mc.group(2), line=b.line)
        if b.kind == "para" and not b.meta.get("from_table") and is_code_line(b.text):
            line = BOLD_INLINE.sub(r"\1", b.text)
            line = re.sub(r"^- (?=>>>)", "", line)
            if out and out[-1].kind == "code" and not out[-1].meta.get("fenced") and out[-1].line + out[-1].meta["n"] >= b.line - 1:
                out[-1].text += "\n" + line; out[-1].meta["n"] += 1
            else:
                out.append(Block("code", line, meta={"lang": cfg["code_lang"], "n": 1, "flattened": True}, line=b.line))
            log.note("code_lines_fenced")
        else:
            out.append(b)
    for b in out:
        if b.kind == "code": b.text = re.sub(r"</?(?:mark|u)>", "", b.text)
        if b.kind == "code" and b.meta.get("flattened"):
            b.meta["flattened"] = b.meta["n"] == 1 and len(b.text) > 60 and "\n" not in b.text
        if b.kind == "code" and not b.meta.get("lang"):
            b.meta["lang"] = cfg["code_lang"]
        if b.kind == "code" and ">>>" in b.text: b.meta["lang"] = "pycon"
        if b.kind == "code" and re.match(r"(\$ |C:\\>)", b.text): b.meta["lang"] = "console"
    return out


# ---------------------------------------- stage 5: callouts + page noise ---
def stage_callouts(blocks, log, cfg):
    '''
    Xử lý các khối callout trong danh sách các khối văn bản đầu vào. Các callout được xác định dựa trên các nhãn callout được cung cấp trong cấu hình. Nếu một đoạn văn bản chứa nhãn callout, nó sẽ được chuyển đổi thành một khối callout với nội dung và nhãn tương ứng.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        cfg (dict): Cấu hình chứa các nhãn callout.
    '''
    labels, out, i = set(cfg["callout_labels"]), [], 0
    while i < len(blocks):
        b = blocks[i]
        if b.kind == "para" and "~~" in b.text and squash(strip_md(b.text)) in labels:
            body = ""
            if i + 1 < len(blocks) and blocks[i + 1].kind == "para":
                body = re.sub(r"^_(.*)_$", r"\1", blocks[i + 1].text); i += 1
            out.append(Block("callout", body, meta={"label": squash(strip_md(b.text)).title()}, line=b.line))
        else: out.append(b)
        i += 1
    return out

ADORN_A = re.compile(r"^\**(?:\d{1,4}|[ivxlc]{1,6})\**\s+(?P<t>[^\d*].{0,60})$", re.I)
ADORN_B = re.compile(r"^(?P<t>[^\d*].{0,60}?)\s+\**(?:\d{1,4}|[ivxlc]{1,6})\**$", re.I)

LOOSE_FIGURE_TEXT = False      # True: also drop lines with heavily repeated word pairs (many false positives on program output)
def is_figure_text(t):
    """
    Xác định xem một đoạn văn bản có phải là văn bản hình ảnh (figure text) hay không dựa trên các tiêu chí sau:
    1. Nếu đoạn văn bản có ít hơn 20 từ, chứa ký tự "`", bắt đầu bằng "- " hoặc ">>>", hoặc khớp với mẫu "[a-z]{3,}[.,] [A-Za-z]", nó không được coi là văn bản hình ảnh.
    2. Nếu đoạn văn bản là một dòng mã nguồn, nó không được coi là văn bản hình ảnh.
    3. Nếu đoạn văn bản khớp với các mẫu "In [\\d+]", "Out[\\d+]", "<class", ">>>", "Traceback", "\\d\\s=\\s\\d", hoặc "\\w\\(\\)", nó không được coi là văn bản hình ảnh.
    4. Nếu đoạn văn bản có ít hơn 3 từ hợp lệ (theo mẫu "[A-Za-z][A-Za-z\\-]{2,}"), nó không được coi là văn bản hình ảnh.
    5. Nếu đoạn văn bản có ít nhất 4 số nguyên trùng lặp liên tiếp và tỷ lệ số nguyên trùng lặp so với tổng số từ lớn hơn hoặc bằng 0.1, nó được coi là văn bản hình ảnh.
    6. Nếu LOOSE_FIGURE_TEXT được đặt thành True, đoạn văn bản có ít nhất 20 từ và có ít nhất 20% cặp từ liên tiếp trùng lặp, nó được coi là văn bản hình ảnh.
    Args:
        t (str): Đoạn văn bản cần kiểm tra.
    """
    toks = t.split()
    if len(toks) < 20 or "`" in t or t.startswith(("- ", ">>>")) or re.search(r"[a-z]{3,}[.,] [A-Za-z]", t): return False
    if is_code_line(t): return False
    if re.search(r"\bIn \[\d+\]|\bOut\[\d+\]|<class|>>>|Traceback|\d\s=\s\d|\w\(\)", t): return False
    if sum(1 for k in toks if re.fullmatch(r"[A-Za-z][A-Za-z\-]{2,}", k)) < 3: return False    # pure numbers = data
    dup_int = sum(1 for a, b in zip(toks, toks[1:]) if a == b and re.fullmatch(r"-?\d{1,4}", a))
    if dup_int >= 4 and dup_int / len(toks) >= 0.1: return True
    if LOOSE_FIGURE_TEXT:
        big = list(zip(toks, toks[1:]))
        return 1 - len(set(big)) / max(1, len(big)) >= 0.2
    return False

def stage_page_noise(blocks, log):
    """
    Xử lý các khối văn bản để loại bỏ nhiễu do ngắt trang: số trang đứng riêng, dòng "Contents" lặp lại, header/footer chạy (in đậm, in nghiêng, IN HOA, dòng "Chapter N ...", bản quyền, URL), dòng lặp lại tiêu đề đã có, tiền tố header IN HOA dính vào đầu đoạn văn và văn bản OCR của hình vẽ. Khóa so sánh dùng số trang đã chuẩn hóa nhưng giữ nguyên số mục dạng 1.9, nên "1.9. Exercises" và "2.8. Exercises" không bị coi là cùng một header. Các dòng bị loại bỏ được ghi vào nhật ký.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    """
    paras = [b for b in blocks if b.kind == "para"]
    for b in paras: b.meta["m"] = clean_inline_html(b.text)
    def key_of(text):
        """Trả về khóa chuẩn hóa của một dòng có số trang ở đầu hoặc cuối (header chạy); trả về None nếu không phải."""
        for rx in (ADORN_A, ADORN_B):
            m = rx.match(text)
            if m and len(text) <= 70 and not re.search(r"[=()\[\]{}:;]", m["t"]): return squash(strip_md(m["t"]))   # 'index = 0' is code
        return None
    key_count = collections.Counter(k for b in paras if (k := key_of(b.meta["m"])))
    verbatim = collections.Counter(strip_md(b.meta["m"]) for b in paras if len(b.meta["m"]) <= 50)
    rep_key = collections.Counter(norm_key(b.meta["m"]) for b in paras if 8 <= len(b.meta["m"]) <= 120)
    caps = collections.Counter(re.sub(r"\d+", "#", strip_md(b.meta["m"])) for b in paras
                               if len(b.meta["m"]) <= 90 and CAPS_HDR.match(strip_md(b.meta["m"])))
    heads = {squash(LEAD.sub("", strip_md(b.text))) for b in blocks if b.kind == "heading"}
    out = []
    for b in blocks:
        if b.kind != "para": out.append(b); continue
        t = b.meta["m"]
        mp = CAPS_PREFIX.match(t)                         # '6.2. SECTION TITLE the text continues...'
        if mp and squash(LEAD.sub("", mp["h"])) in heads:
            log.drop("running_header_prefix", mp["h"], b.line)
            b.text = b.meta["m"] = t = mp["rest"]
        k = key_of(t)
        base = squash(LEAD.sub("", re.sub(r"\s+\**\d{1,4}\**$", "", strip_md(t))))
        if re.fullmatch(r"\d{1,4}", t): log.drop("page_number", t, b.line); continue
        if re.fullmatch(r"(?i)\**contents\**", t.strip()): log.drop("running_header_contents", t, b.line); continue
        if k and key_count[k] >= 3:     log.drop("running_header_repeat", t, b.line); continue
        italic = bool(re.fullmatch(r"_[^_].*_", t))
        caps_line = bool(CAPS_HDR.match(strip_md(t)))
        if base and base in heads and not FILELIKE.search(strip_md(t)) and (italic or b.meta.get("from_table") or k or caps_line):
            log.drop("running_header_echo", t, b.line); continue
        st = strip_md(t)
        wrapped = WRAPPED.match(t) is not None
        nk = norm_key(t)
        if wrapped and len(st.split()) >= 2 and not FILELIKE.search(st) and rep_key[nk] >= 5:
            log.drop("running_header_emph", t, b.line); continue
        if CHAPTER_LINE.match(st) and len(st) <= 110 and rep_key[nk] >= 5:
            log.drop("running_header_chapter", t, b.line); continue
        if FOOTER.search(st) and len(st) <= 120 and rep_key[nk] >= 3:
            log.drop("running_footer", t, b.line); continue
        if re.search(r"www\.|https?://", st) and len(st) <= 70 and rep_key[nk] >= 5:
            log.drop("running_url", t, b.line); continue
        if CAPS_HDR.match(st) and len(st.split()) >= 2 and caps[re.sub(r"\d+", "#", st)] >= 3:
            log.drop("running_header_caps", t, b.line); continue
        if is_figure_text(st) and not re.search(r"(?<!\w)_\S", t):
            log.drop("figure_text", t, b.line); continue
        if (len(t) <= 50 and verbatim[st] >= 4 and italic and "~~" not in t
                and not FILELIKE.search(st) and not re.fullmatch(r"\(?[a-z ]+\)?", st)):
            log.drop("running_header_verbatim", t, b.line); continue
        out.append(b)
    return out


# ---------------------------------- stage 6: join, html, drop sections -----
END_PUNCT = re.compile(r"[.!?:;)\"\u201d\u2019\]`]$")
FLOAT = re.compile(r"^(>\s*\d+\S|(Figure|Table|Algorithm)\s+\d+(\.\d+)?:)")
def stage_join(blocks, log):
    '''
    Thêm các đoạn văn bản liên tiếp thành một đoạn văn bản duy nhất nếu chúng không kết thúc bằng dấu câu kết thúc. Nếu một đoạn văn bản bắt đầu bằng một số hoặc một từ khóa như "Figure", "Table" hoặc "Algorithm", nó sẽ được giữ lại cho đến khi đoạn văn bản hiện tại kết thúc bằng dấu câu kết thúc. Các đoạn văn bản được giữ lại sẽ được thêm vào danh sách đầu ra khi gặp một đoạn văn bản mới hoặc khi đoạn văn bản hiện tại kết thúc bằng dấu câu kết thúc.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    '''
    out, held = [], []
    for b in blocks:
        open_para = out and out[-1].kind == "para" and not END_PUNCT.search(out[-1].text) and not out[-1].text.startswith(">")
        if b.kind == "para" and FLOAT.match(b.text) and open_para:
            held.append(b); log.note("floats_held_until_paragraph_ends"); continue
        if held and not (b.kind == "para" and open_para and re.match(r"[a-z]", b.text)):
            out.extend(held); held = []
        if held:
            out[-1].text += " " + b.text; log.note("paragraphs_joined")
            if END_PUNCT.search(out[-1].text): out.extend(held); held = []
            continue
        if (b.kind == "para" and out and out[-1].kind == "para"
                and not END_PUNCT.search(out[-1].text) and re.match(r"[a-z]", b.text)
                and not re.match(r"^(- |\d+\. |>|Listing|_)", b.text)
                and not re.match(r"^(- |\d+\. |>|Listing|_)", out[-1].text)):
            out[-1].text += " " + b.text; out[-1].meta["end"] = b.line; log.note("paragraphs_joined")
        else: out.append(b)
    return out + held

DEHYPH = re.compile(r"([a-z]{2})- ([a-z]{3,})")
def stage_html(blocks, log):
    '''
    Xử lý các khối văn bản để loại bỏ các thẻ HTML inline và dehyphenate các từ bị ngắt quãng. Các khối văn bản có loại "para", "callout" hoặc "heading" sẽ được xử lý để loại bỏ các thẻ HTML inline. Ngoài ra, các từ bị ngắt quãng bằng dấu gạch nối sẽ được nối lại nếu từ tiếp theo không phải là một từ dừng như "and", "or", "the", hoặc "for". Các khối văn bản đã được xử lý sẽ được trả về.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
    '''
    for b in blocks:
        if b.kind in ("para", "callout", "heading"): b.text = clean_inline_html(b.text)
        if b.kind in ("para", "callout"):
            new = DEHYPH.sub(lambda m: m.group(0) if m.group(2) in ("and", "or", "the", "for") else m.group(1) + m.group(2), b.text)
            if new != b.text: log.note("dehyphenated"); b.text = new
    return blocks

def stage_drop_sections(blocks, log, cfg):
    '''
    Loại bỏ các phần không mong muốn (lời cảm ơn, giới thiệu tác giả, chỉ mục...) dựa trên các quy tắc trong cấu hình. Một phần bắt đầu từ heading khớp quy tắc và kết thúc ở heading tiếp theo có cấp bằng hoặc cao hơn. Quy tắc "to_end" (loại đến hết sách) chỉ có hiệu lực ở 30% cuối sách (drop_to_end_min_position); ở nửa đầu sách, ví dụ "About the Author" nằm trước Part I, chỉ loại đúng phần đó. Có thêm một giới hạn an toàn: phần khớp quy tắc nhưng lớn hơn drop_section_max_ratio tổng độ dài sách sẽ được GIỮ LẠI và ghi vào nhật ký, vì gần như chắc chắn là do thiếu heading kết thúc.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
        log (Audit): Đối tượng Audit để ghi lại các hành động loại bỏ.
        cfg (dict): Cấu hình chứa các quy tắc loại bỏ phần và các giới hạn an toàn.
    '''
    rules = [(squash(r["phrase"]), r.get("exact", False), r.get("to_end", False)) for r in cfg["drop_sections"]]
    if cfg["drop_further_reading"]: rules.append((squash("further reading"), False, False))
    n = len(blocks)
    total = sum(len(b.text) for b in blocks) or 1
    out, i = [], 0
    while i < n:
        b = blocks[i]
        rule = None
        if b.kind == "heading":
            s = squash(LEAD.sub("", b.text))
            rule = next((r for r in rules if ((s == r[0]) if r[1] else s.startswith(r[0]))), None)
        if rule is None:
            out.append(b); i += 1; continue
        to_end = rule[2] and i >= cfg["drop_to_end_min_position"] * n      # 'to_end' only makes sense in the back matter
        j = n if to_end else i + 1
        while j < n and not to_end and not (blocks[j].kind == "heading" and blocks[j].level <= b.level): j += 1
        size = sum(len(x.text) for x in blocks[i:j])
        if size > cfg["drop_section_max_ratio"] * total:
            log.keep("dropped_section_skipped", f"{b.text} ({size / total:.0%} of the book)", b.line)
            out.append(b); i += 1; continue
        for x in blocks[i:j]: log.drop("dropped_section", x.text, x.line, x.meta.get("end"))
        i = j
    return out



# -------------------------------------------------------- render + outline --
def normalize_levels(blocks):
    """
    Chuẩn hóa cấp độ heading để cấp nông nhất đang dùng luôn là 1. Sách không có Part thì Chapter ở cấp 2, nếu không dịch lên thì bộ tách markdown cấu hình cho "#", "##", "###" sẽ gần như không tìm thấy heading nào và chỉ trả về rất ít chunk.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
    """
    used = sorted({b.level for b in blocks if b.kind == "heading"})
    mp = {lv: k + 1 for k, lv in enumerate(used)}
    for b in blocks:
        if b.kind == "heading": b.level = mp[b.level]
    return blocks

def render(blocks):
    '''
    Chuyển đổi danh sách các khối văn bản thành một chuỗi văn bản Markdown. Mỗi khối văn bản sẽ được chuyển đổi dựa trên loại của nó: tiêu đề sẽ được chuyển đổi thành định dạng tiêu đề Markdown, khối mã nguồn sẽ được đặt trong cặp dấu ``` với ngôn ngữ tương ứng, và các khối callout sẽ được định dạng với ký hiệu > và nhãn tương ứng. Các khối văn bản khác sẽ được giữ nguyên. Kết quả cuối cùng là một chuỗi văn bản Markdown được nối từ các khối văn bản đã xử lý.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
    '''
    parts = []
    for b in blocks:
        if b.kind == "heading": parts.append("#" * b.level + " " + b.text)
        elif b.kind == "code":  parts.append(f"```{b.meta.get('lang', '')}\n{b.text}\n```")
        elif b.kind == "callout": parts.append(f"> **{b.meta['label']}:** {b.text}".rstrip())
        else: parts.append(b.text)
    return "\n\n".join(parts) + "\n"

def outline(blocks):
    '''
    Tạo một danh sách các mục lục từ danh sách các khối văn bản. Mỗi mục lục sẽ chứa thông tin về cấp độ tiêu đề, tiêu đề, đường dẫn đến tiêu đề đó, số ký tự trong phần đó và số khối mã nguồn trong phần đó. Các mục lục sẽ được tạo ra dựa trên các khối tiêu đề trong danh sách các khối văn bản.
    Args:
        blocks (list): Danh sách các khối văn bản đầu vào.
    '''
    items, stack, cur = [], [], None
    for b in blocks:
        if b.kind == "heading":
            while stack and stack[-1][0] >= b.level: stack.pop()
            stack.append((b.level, b.text))
            cur = {"level": b.level, "title": b.text, "path": [t for _, t in stack], "chars": 0, "code_blocks": 0}
            items.append(cur)
        elif cur is not None:
            cur["chars"] += len(b.text)
            cur["code_blocks"] += b.kind == "code"
    return items


# ------------------------------------------------------------------- QA ---
def retention(src_text, out_text, audit):
    """Các dòng mã nguồn dài có nội dung bị thiếu trong kết quả đầu ra VÀ không được giải thích trong nhật ký kiểm tra.
    Args:
        src_text (str): Văn bản nguồn ban đầu.
        out_text (str): Văn bản đầu ra đã được xử lý.
        audit (Audit): Đối tượng Audit chứa các mục kiểm tra."""
    out_sq = squash(out_text)
    logged = set()
    for it in audit.items: logged.update(range(it["line"], it["end"] + 1))
    missing = []
    for n, l in enumerate(src_text.split("\n"), 1):
        if len(l) < 80 or l[0] in "#|>`" or n in logged: continue
        l2 = re.sub(r"^_[\w./-]+\.\w{1,5}_\s+", "", l)            # file caption is split from its code
        keys = {squash(strip_md(clean_inline_html(x)))[:40] for x in (l, l2)} | {squash(strip_md(x))[:40] for x in (l, l2)}
        if all(len(k) >= 30 and k not in out_sq for k in keys): missing.append((n, l[:90]))
    return missing

def qa(chars_in, text_out, blocks, items, audit, cfg, src_text=""):
    """
    Thực hiện kiểm tra chất lượng (QA) trên văn bản đầu ra đã được xử lý. Các kiểm tra bao gồm: dòng nguồn bị mất mà không có lý do trong nhật ký, tỷ lệ ký tự bị loại bỏ, một lý do loại bỏ chiếm quá 10% nguồn (nghi cắt quá mức), quá ít heading cấp 1-3 so với độ dài sách (bộ tách markdown sẽ cho rất ít chunk), số lượng heading theo cấp độ, phần trống, phần quá lớn, dòng nhiễu còn sót, tiêu đề viết cách chữ chưa khôi phục, khối code mất xuống dòng, heading quá dài. Tài liệu ngắn (dưới 60.000 ký tự) không bị FAIL vì thiếu cấu trúc chương. Kết quả trả về là một từ điển chứa trạng thái (PASS, WARN, FAIL), cảnh báo và các chỉ số.
    Args:
        chars_in (int): Số lượng ký tự trong văn bản đầu vào.
        text_out (str): Văn bản đầu ra đã được xử lý.
        blocks (list): Danh sách các khối văn bản đầu ra.
        items (list): Danh sách các mục lục từ văn bản đầu ra.
        audit (Audit): Đối tượng Audit chứa các mục kiểm tra.
        cfg (dict): Cấu hình chứa các cài đặt liên quan đến QA.
        src_text (str, optional): Văn bản nguồn ban đầu. Mặc định là chuỗi rỗng.
    """
    w, m = [], {}
    miss = retention(src_text, text_out, audit) if src_text else []
    m["unexplained_missing_lines"] = len(miss); m["missing_samples"] = miss[:5]
    if len(miss) > 5: w.append(f"{len(miss)} source lines missing from output without an audit entry - possible over-cutting")
    m["chars_in"], m["chars_out"] = chars_in, len(text_out)
    m["removed_ratio"] = round(1 - len(text_out) / max(1, chars_in), 3)
    if m["removed_ratio"] > cfg["max_removed_ratio"]: w.append(f"removed ratio {m['removed_ratio']} is high - check dropped.jsonl")
    lv = collections.Counter(i["level"] for i in items); m["headings_by_level"] = dict(sorted(lv.items()))
    if not items: w.append("no headings found")
    m["empty_sections"] = sum(1 for i in items if i["chars"] == 0)
    if m["empty_sections"] > max(5, 0.1 * len(items)): w.append("many empty sections")
    big = [i for i in items if i["chars"] > cfg["max_section_chars"]]
    m["oversized_sections"] = len(big)
    sizes = [i["chars"] for i in items if i["chars"]]
    if sizes: m["section_chars_median"] = int(statistics.median(sizes)); m["section_chars_max"] = max(sizes)
    prose = re.sub(r"```.*?```", "", text_out, flags=re.S)
    resid = re.findall(r"^_?\**\d+\.\d+\. .*_\s*$|\(cid:|^\d{1,4}$", prose, re.M)
    m["residual_noise_lines"] = len(resid)
    if resid: w.append(f"{len(resid)} residual page-noise lines")
    m["spaced_headings_left"] = sum(1 for i in items if spaced_letters(i["title"]))
    if m["spaced_headings_left"]: w.append("unresolved spaced-letter headings: " + "; ".join(i["title"] for i in items if spaced_letters(i["title"]))[:200])
    m["code_blocks"] = sum(b.kind == "code" for b in blocks)
    m["flattened_code_blocks"] = sum(1 for b in blocks if b.kind == "code" and b.meta.get("flattened"))
    if m["flattened_code_blocks"]: w.append(f"{m['flattened_code_blocks']} code blocks had no line breaks in the source (structure not recoverable)")
    m["unknown_html_tags"] = len(re.findall(r"<[a-z]+>", re.sub(r"```.*?```", "", text_out, flags=re.S)))
    m["audit_counts"] = dict(audit.counts)
    NOISE = ("page_number", "watermark", "running_")
    for reason, ch in audit.chars.items():
        share = ch / max(1, chars_in)
        if share > 0.10 and not reason.startswith(NOISE):
            w.append(f"'{reason}' removed {share:.0%} of the source - possible over-cut, check dropped.jsonl")
    if audit.counts.get("dropped_section_skipped"):
        kept = [it["text"] for it in audit.items if it["reason"] == "dropped_section_skipped"]
        w.append(f"{len(kept)} section(s) matching a drop rule were KEPT because they are too large (missing end heading?): " + "; ".join(kept)[:200])
    split_pts = sum(1 for i in items if i["level"] <= 3)
    m["split_points_levels_1_3"] = split_pts
    if len(text_out) / max(1, split_pts) > 25000:
        w.append(f"only {split_pts} headings at levels 1-3 for {len(text_out):,} chars - a markdown header splitter will give very few chunks")
    long_h = sum(1 for i in items if len(i["title"].split()) > 12)
    m["long_headings"] = long_h
    if items and long_h / len(items) > 0.05: w.append(f"{long_h} headings have >12 words - code/sentences promoted to headings?")
    fail = []
    codey = sum(1 for i in items if re.fullmatch(r"[a-z0-9_ ]{1,30}", i["title"]) and i["level"] >= 2)
    if items and codey / len(items) > 0.4: fail.append("most headings look like code comments - source has no real headings")
    if items and not any(re.match(r"(Chapter|Part|Appendix|\d+\.\d+)", i["title"]) for i in items):
        if len(lv) < 2 or len(items) < 20: fail.append("no chapter/part/numbered headings and no hierarchy - structure not recoverable")
        else: w.append("no chapter/part/numbered headings - hierarchy comes from heading levels only")
    if items and sizes and statistics.median(sizes) > 3 * cfg["max_section_chars"]: fail.append("sections are huge - headings too sparse")
    if fail and chars_in < 60000:           # slides / notes / papers: no chapter structure is expected
        w = ["short document - chaptering not applicable, chunk by page/slide instead"] + fail + w; fail = []
    status = "FAIL" if fail else ("WARN" if w else "PASS")
    return {"status": status, "warnings": fail + w, "metrics": m}


# --------------------------------------------------------------- profile ---
def profile(text):
    '''
    Tạo hồ sơ thống kê cơ bản về văn bản đầu vào. Hồ sơ này bao gồm số lượng ký tự, số lượng dòng, số lượng tiêu đề theo cấp độ, số lượng khối fenced code, số lượng hàng trong bảng, số lượng số trang trần, số lượng tiêu đề có khoảng cách chữ cái, các thẻ HTML phổ biến nhất và tỷ lệ dòng trống.
    Args:
        text (str): Văn bản đầu vào cần tạo hồ sơ.
    '''
    t = normalize(text); L = t.split("\n")
    hs = [HEADING.match(l) for l in L]
    return {
        "chars": len(t), "lines": len(L),
        "heading_levels": dict(collections.Counter(len(h.group(1)) for h in hs if h)),
        "fences": sum(1 for l in L if l.startswith("```")) // 2,
        "table_rows": sum(1 for l in L if l.startswith("|")),
        "bare_page_numbers": sum(1 for l in L if re.fullmatch(r"\s*\d{1,4}\s*", l)),
        "spaced_letter_headings": sum(1 for h in hs if h and spaced_letters(strip_md(h.group(2)))),
        "html_tags": dict(collections.Counter(re.findall(r"</?[a-zA-Z]+/?>", t)).most_common(5)),
        "blank_line_ratio": round(sum(1 for l in L if not l.strip()) / max(1, len(L)), 3),
    }


# -------------------------------------------------------------- pipeline ---
def run(text, cfg):
    """
    Chạy toàn bộ quy trình làm sạch văn bản đầu vào theo thứ tự: loại watermark, chuẩn hóa, phân tích thành khối, xử lý bảng, chỉ mục cuối sách, mục lục dạng text, front matter, khôi phục heading từ mục lục, chuẩn hóa heading, callout, nhiễu trang, mã nguồn, nối đoạn bị ngắt trang, dọn HTML, loại các mục không cần (lời cảm ơn, giới thiệu tác giả...), bỏ phần dư trước heading đầu tiên, chuẩn hóa cấp heading rồi render Markdown, tạo outline và báo cáo QA.
    Args:
        text (str): Văn bản đầu vào cần làm sạch.
        cfg (dict): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch.
    Returns:
        tuple: (out, items, report, audit) gồm văn bản Markdown đã làm sạch, outline, báo cáo QA và nhật ký loại bỏ.
    """
    audit, lexicon, toc_entries = Audit(), {}, []
    t = strip_watermarks(normalize(text), audit)
    blocks = parse(t)
    blocks = stage_tables(blocks, audit, lexicon, toc_entries)
    blocks = stage_index_entries(blocks, audit)
    blocks = stage_toc_plain(blocks, audit, toc_entries)
    blocks = stage_front_matter(blocks, audit, lexicon, cfg)
    blocks = stage_inject_headings(blocks, audit, toc_entries)
    blocks = stage_headings(blocks, audit, lexicon, cfg)
    blocks = stage_callouts(blocks, audit, cfg)
    blocks = stage_page_noise(blocks, audit)
    blocks = stage_code(blocks, audit, cfg)
    blocks = stage_join(blocks, audit)
    blocks = stage_html(blocks, audit)      # after join so PDF hyphenation across lines is repaired
    blocks = stage_drop_sections(blocks, audit, cfg)
    k = next((i for i, b in enumerate(blocks) if b.kind == "heading"), len(blocks))
    if 0 < k and sum(len(b.text) for b in blocks[:k]) < 800:     # stray TOC/header lines above the first heading
        for b in blocks[:k]: audit.drop("preamble", b.text, b.line)
        blocks = blocks[k:]
    blocks = normalize_levels(blocks)
    out = render(blocks)
    items = outline(blocks)
    return out, items, qa(len(t), out, blocks, items, audit, cfg, t), audit


def clean_markdown(text, name, cfg=None):
    """Trả về nội dung Markdown đã được làm sạch để sử dụng cho quy trình nạp tài liệu của hệ thống RAG.
    Args:
        text (str): Văn bản đầu vào cần làm sạch.
        name (str): Tên của tệp đầu vào, được sử dụng để tạo thư mục đầu ra.
        cfg (dict, optional): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch. Nếu không được cung cấp, sẽ sử dụng cấu hình mặc định.
    """
    settings = copy.deepcopy(DEFAULT_CONFIG)
    name = os.path.splitext(os.path.basename(name))[0]
    if cfg:
        settings.update(cfg)
    out, items, report, audit = run(text, settings)
    os.makedirs("./data/md/", exist_ok=True)
    book_dir = os.path.join("./data/md", name)
    os.makedirs(book_dir, exist_ok=True)
    with open(os.path.join(book_dir, "clean.md"), "w", encoding="utf-8") as f:
        f.write(out)

    with open(os.path.join(book_dir, "outline.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)

    report["profile_before"] = profile(text)
    with open(os.path.join(book_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    with open(os.path.join(book_dir, "dropped.jsonl"), "w", encoding="utf-8") as f:
        for it in audit.items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    return out


def load_cfg(path):
    '''
    Tải cấu hình từ tệp JSON nếu được cung cấp, hoặc sử dụng cấu hình mặc định nếu không có tệp. Cấu hình này sẽ được sử dụng trong quá trình làm sạch văn bản.
    Args:
        path (str): Đường dẫn đến tệp JSON chứa cấu hình. Nếu không được cung cấp, sẽ sử dụng cấu hình mặc định.
    '''
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if path:
        with open(path, encoding="utf-8") as f: cfg.update(json.load(f))
    return cfg

def process(path, outdir, cfg):
    '''
    Thực hiện toàn bộ quy trình làm sạch văn bản từ tệp đầu vào và lưu kết quả vào thư mục đầu ra. Quy trình này bao gồm việc đọc tệp đầu vào, chạy các bước làm sạch, và lưu các tệp kết quả như Markdown đã được làm sạch, mục lục, báo cáo QA và nhật ký kiểm tra.
    Args:
        path (str): Đường dẫn đến tệp đầu vào cần làm sạch.
        outdir (str): Thư mục đầu ra để lưu các tệp kết quả.
        cfg (dict): Cấu hình chứa các cài đặt liên quan đến quy trình làm sạch.
    '''
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, encoding="utf-8", errors="replace") as f: text = f.read()
    out, items, report, audit = run(text, cfg)
    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir, name)
    open(base + ".clean.md", "w", encoding="utf-8").write(out)
    json.dump(items, open(base + ".outline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    report["profile_before"] = profile(text)
    json.dump(report, open(base + ".report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(base + ".dropped.jsonl", "w", encoding="utf-8") as f:
        for it in audit.items: f.write(json.dumps(it, ensure_ascii=False) + "\n")
    return name, out, report