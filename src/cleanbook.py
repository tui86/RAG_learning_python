#!/usr/bin/env python3
"""Clean PDF-extracted Markdown before it is split for RAG and GraphRAG.

The main API, :func:`clean_markdown`, accepts and returns Markdown text so it
can be used directly by the document-ingestion pipeline.  :func:`run` also
returns the generated outline, QA report, and audit log for callers that need
cleaning diagnostics.
"""
import collections, copy, json, os, re, statistics, sys, unicodedata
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
    "drop_further_reading": False,   # drop "Further Reading" sections (URLs, refs)
    "max_removed_ratio": 0.30,       # QA warning threshold
    "max_section_chars": 8000,       # QA warning threshold
}

# ------------------------------------------------------------ data model --
@dataclass
class Block:
    kind: str                      # heading | para | code | table | callout
    text: str = ""
    level: int = 0
    meta: dict = field(default_factory=dict)
    line: int = 0                  # source line (audit)


class Audit:
    def __init__(self):
        self.items = []
        self.counts = collections.Counter()

    def drop(self, reason, text, line=0):
        self.counts[reason] += 1
        self.items.append({"reason": reason, "line": line, "text": text[:200]})

    def note(self, reason, n=1):
        self.counts[reason] += n


# -------------------------------------------------------------- helpers ---
WS = re.compile(r"\s+")
def squash(s):  return re.sub(r"[^a-z0-9]", "", s.lower())
def strip_md(s): return WS.sub(" ", re.sub(r"\*\*|~~|(?<!\w)_|_(?!\w)", "", s)).strip()
def roman(s):   return bool(re.fullmatch(r"[ivxlc]{1,6}", s, re.I))

LIGATURES = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}
KNOWN_TAGS = r"(?:br|p|li|ul|ol|a|span|div|b|i|em|strong|u|img|sup|sub)"

def clean_inline_html(s):
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<sup>(.*?)</sup>", r"^\1", s)
    s = re.sub(r"<sub>(.*?)</sub>", r"_\1", s)
    s = re.sub(rf"</?{KNOWN_TAGS}(\s[^>]*)?>", "", s)
    return WS.sub(" ", s).strip()

def spaced_letters(t):
    toks = t.split()
    if len(toks) < 3: return False
    singles = sum(1 for k in toks if len(k) == 1 and k.isalpha())
    return singles >= 3 and singles / len(toks) >= 0.4

def case_chaos(t, preserve):
    for w in re.findall(r"[A-Za-z]+", t):
        if w in preserve or w.isupper() or w.islower() or w.istitle() or re.fullmatch(r"[A-Z]{2,}s?", w): continue
        inner = sum(1 for c in w[1:] if c.isupper())
        if inner >= 2 or (w[0].islower() and inner >= 1): return True
    return False

FILELIKE = re.compile(r"\w\.\w{1,4}$")
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with", "vs"}
def smart_title(t, preserve):
    out = []
    for i, w in enumerate(t.split()):
        if w in preserve or re.fullmatch(r"[A-Z]{2,}s?", w): out.append(w); continue
        lw = w.lower()
        out.append(lw if (lw in SMALL and i) else lw[:1].upper() + lw[1:])
    return " ".join(out)


# ------------------------------------------------------- stage 0: ingest --
def normalize(text):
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
LEAD = re.compile(r"^(?:(?:Part|Chapter|Appendix|Project)\s+\w+[:.]?\s*|\d+(?:\.\d+)*\.?\s+)", re.I)

def table_rows(b):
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
    """'5.3 Array Indexing' -> ('section','5.3','Array Indexing'); None if not an entry."""
    t = re.sub(r"(?:\. ?){2,}.*$", "", raw)
    t = TOC_TAIL.sub("", t).strip(" .")
    for role, rx in (("section", ENTRY_SEC), ("chapter", ENTRY_CH), ("part", ENTRY_PART)):
        m = rx.match(t)
        if m and len(m["title"]) > 2: return role, m["num"], m["title"].strip()
    return None

def stage_toc_plain(blocks, log, toc_entries):
    """TOC delivered as plain paragraphs: >=8 consecutive lines ending in page numbers."""
    out, i = [], 0
    while i < len(blocks):
        j = i
        while j < len(blocks) and blocks[j].kind == "para" and TOC_TAIL.search(blocks[j].text) and len(blocks[j].text) < 120:
            j += 1
        if j - i >= 8:
            for b in blocks[i:j]:
                e = toc_entry(b.text)
                if e: toc_entries.append(e)
            log.drop("toc_plain", f"{j - i} lines", blocks[i].line); out.append(Block("toc", line=blocks[i].line)); i = j
        else:
            out.append(blocks[i]); i += 1
    return out

def stage_inject_headings(blocks, log, toc_entries):
    """Headings lost by the converter: re-create them from TOC entries (first match, in order)."""
    if not toc_entries: return blocks
    n_head = sum(b.kind == "heading" for b in blocks)
    if n_head >= 0.3 * len(toc_entries): return blocks
    want = {squash(f"{num} {title}"): (role, num, title) for role, num, title in toc_entries}
    want.update({squash(title): (role, num, title) for role, num, title in toc_entries if role != "section"})
    done, out, injected = set(), [], 0
    for b in blocks:
        if b.kind == "para":
            raw = clean_inline_html(strip_md(b.text))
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
            if b.kind == "heading" and not b.meta.get("injected") and squash(LEAD.sub("", strip_md(b.text))) not in want:
                fixed.append(Block("para", "# " + strip_md(b.text), line=b.line)); log.note("heading_to_code_comment")
            else: fixed.append(b)
        out = fixed
    return out

def stage_tables(blocks, log, lexicon, toc_entries):
    """Drop TOC tables (and harvest titles), unwrap 'fragment' tables, tidy real ones."""
    out, toc_idx = [], []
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


def stage_front_matter(blocks, log, lexicon, cfg):
    """Cut everything before the first 'opening' heading that follows the TOC."""
    n = len(blocks)
    toc_pos = [i for i, b in enumerate(blocks) if b.kind == "toc" and i < n * 0.25]
    start_from = (toc_pos[-1] + 1) if toc_pos else 0
    phrases = [squash(p) for p in cfg["opening_phrases"]]
    cut = 0
    for i in range(start_from, int(n * 0.25) + 1):
        b = blocks[i]
        if b.kind == "heading":
            s = squash(strip_md(b.text))
            if any(s.startswith(p) for p in phrases):
                cut = i; break
    else:
        cut = start_from if toc_pos else 0
    for b in blocks[:cut]:                      # harvest title lexicon from headings
        if b.kind == "heading":
            t = LEAD.sub("", strip_md(b.text)).strip()
            if t and not spaced_letters(t): lexicon.setdefault(squash(t), t)
    if cut: log.drop("front_matter", f"{cut} blocks before body", blocks[0].line)
    return [b for b in blocks[cut:] if b.kind != "toc"]


# ------------------------------------------------ stage 3: headings --------
LABEL = re.compile(r"^(?P<label>Part|Chapter|Appendix|Project)\s+(?P<num>[IVXLC]+|\d+|[A-Z])\b[:.]?\s*(?P<rest>.*)$", re.I)
BARE = re.compile(r"^(?P<num>\d{1,2}|[A-D])$")
NUMBERED = re.compile(r"^(?P<num>(?:\d+|[A-Z])(?:\.\d+){1,3})\.?\s+\S")
CAPTION = re.compile(r"^(Listing|Figure|Table)\s+\d")

def heading_info(b):
    raw = b.text
    bold = raw.startswith("**")
    italic_only = bool(re.fullmatch(r"_[^_].*_", raw.strip()))
    bi = bool(re.search(r"\*\*_|_\*\*", raw))
    text = clean_inline_html(strip_md(raw))
    return text, bold, bi, italic_only

def stage_headings(blocks, log, lexicon, cfg):
    pres = set(cfg["preserve_words"])
    heads = [b for b in blocks if b.kind == "heading"]
    info = {id(b): heading_info(b) for b in heads}
    bold_frac = sum(1 for b in heads if info[id(b)][1]) / max(1, len(heads))
    plain_squash = {squash(info[id(b)][0]) for b in heads if not info[id(b)][3]}

    def resolve(text):
        hit = lexicon.get(squash(text))
        if hit and (spaced_letters(text) or hit != text): return hit
        if spaced_letters(text): log.note("spaced_heading_unresolved")
        return text

    # 3a. non-headings in disguise, echoes of running headers
    stage = []
    for b in blocks:
        if b.kind != "heading": stage.append(b); continue
        text, bold, bi, italic = info[id(b)]
        if italic and squash(text) in plain_squash and not FILELIKE.search(text):
            log.drop("running_header_heading", text, b.line); continue
        if squash(text) in set(cfg["callout_labels"]):
            stage.append(Block("para", f"**~~{text}~~**", line=b.line)); continue
        prev = stage[-1] if stage else None
        if (text.endswith("!") and prev is not None and prev.kind == "para" and prev.text.rstrip().endswith(":")
                and not LABEL.match(text) and not BARE.match(text)):
            stage.append(Block("para", text, line=b.line)); continue            # program output, not a heading
        if (CAPTION.match(text) or text.startswith("`") or re.search(r"\(\d+\.\d+\)$", text)):
            stage.append(Block("para", text, line=b.line)); continue
        if bold_frac >= 0.9 and not bold and (b.level == 1 or len(text) > 40 or re.search(r"[()=\[\]{}:\"']", text)):
            stage.append(Block("para", "# " + text, line=b.line, meta={"was_heading": True}))
            log.note("heading_to_code_comment"); continue
        b.meta.update(text=text, bold=bold, bi=bi, orig=b.level, display=spaced_letters(text))
        stage.append(b)

    # 3b. label + title merge, roles
    out, i = [], 0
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
            full = f"{label} {num}" + (f": {title}" if title else "")
            b.meta.update(text=full, role="part" if label in ("Part", "Project") else "chapter")
        elif m:
            b.meta.update(text=f"{m['label'].title()} {m['num']}: {resolve(m['rest'])}",
                          role="part" if m["label"].lower() in ("part", "project") else "chapter")
        else:
            b.meta["text"] = resolve(t)
            if b.meta["display"]: b.meta["role"] = "chapter"     # display-font title, e.g. Preface
        out.append(b); i += 1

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

def is_code_line(s):
    s0 = BOLD_INLINE.sub(r"\1", s)
    if s0.startswith("Listing") or s0.endswith((".", "!", "?")) and PROSE4.search(s0) : return False
    if CODE_START.match(s0):
        return not (s0.startswith("# ") is False and PROSE4.search(s0) and len(s0.split()) > 14)
    if re.fullmatch(r"_[^_].*_", s0): return False
    sym = sum(s0.count(c) for c in "()[]{}=:<>'\"") / max(1, len(s0))
    return len(s0) >= 8 and sym >= 0.14 and not PROSE4.search(s0)

def stage_code(blocks, log, cfg):
    out = []
    for b in blocks:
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
        if b.kind == "code" and b.meta.get("flattened"):
            b.meta["flattened"] = b.meta["n"] == 1 and len(b.text) > 60 and "\n" not in b.text
        if b.kind == "code" and not b.meta.get("lang"):
            b.meta["lang"] = cfg["code_lang"]
        if b.kind == "code" and ">>>" in b.text: b.meta["lang"] = "pycon"
        if b.kind == "code" and re.match(r"(\$ |C:\\>)", b.text): b.meta["lang"] = "console"
    return out


# ---------------------------------------- stage 5: callouts + page noise ---
def stage_callouts(blocks, log, cfg):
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

def stage_page_noise(blocks, log):
    paras = [b for b in blocks if b.kind == "para"]
    for b in paras: b.meta["m"] = clean_inline_html(b.text)
    def key_of(text):
        for rx in (ADORN_A, ADORN_B):
            m = rx.match(text)
            if m and len(text) <= 70: return squash(strip_md(m["t"]))
        return None
    key_count = collections.Counter(k for b in paras if (k := key_of(b.meta["m"])))
    verbatim = collections.Counter(strip_md(b.meta["m"]) for b in paras if len(b.meta["m"]) <= 50)
    heads = {squash(LEAD.sub("", strip_md(b.text))) for b in blocks if b.kind == "heading"}
    out = []
    for b in blocks:
        if b.kind != "para": out.append(b); continue
        t = b.meta["m"]
        k = key_of(t)
        base = squash(LEAD.sub("", re.sub(r"\s+\**\d{1,4}\**$", "", strip_md(t))))
        if re.fullmatch(r"\d{1,4}", t): log.drop("page_number", t, b.line); continue
        if k and key_count[k] >= 3:     log.drop("running_header_repeat", t, b.line); continue
        italic = bool(re.fullmatch(r"_[^_].*_", t))
        if base and base in heads and not FILELIKE.search(strip_md(t)) and (italic or b.meta.get("from_table") or k):
            log.drop("running_header_echo", t, b.line); continue
        st = strip_md(t)
        if (len(t) <= 50 and verbatim[st] >= 4 and italic and "~~" not in t
                and not FILELIKE.search(st) and not re.fullmatch(r"\(?[a-z ]+\)?", st)):
            log.drop("running_header_verbatim", t, b.line); continue
        out.append(b)
    return out


# ---------------------------------- stage 6: join, html, drop sections -----
END_PUNCT = re.compile(r"[.!?:;)\"\u201d\u2019\]`]$")
def stage_join(blocks, log):
    out = []
    for b in blocks:
        if (b.kind == "para" and out and out[-1].kind == "para"
                and not END_PUNCT.search(out[-1].text) and re.match(r"[a-z]", b.text)
                and not re.match(r"^(- |\d+\. |>|Listing|_)", b.text)
                and not re.match(r"^(- |\d+\. |>|Listing|_)", out[-1].text)):
            out[-1].text += " " + b.text; log.note("paragraphs_joined")
        else: out.append(b)
    return out

DEHYPH = re.compile(r"([a-z]{2})- ([a-z]{3,})")
def stage_html(blocks, log):
    for b in blocks:
        if b.kind in ("para", "callout", "heading"): b.text = clean_inline_html(b.text)
        if b.kind in ("para", "callout"):
            new = DEHYPH.sub(lambda m: m.group(0) if m.group(2) in ("and", "or", "the", "for") else m.group(1) + m.group(2), b.text)
            if new != b.text: log.note("dehyphenated"); b.text = new
    return blocks

def stage_drop_sections(blocks, log, cfg):
    rules = [(squash(r["phrase"]), r.get("exact", False), r.get("to_end", False)) for r in cfg["drop_sections"]]
    if cfg["drop_further_reading"]: rules.append((squash("further reading"), False, False))
    out, skip, skip_level, to_end = [], False, 0, False
    for b in blocks:
        if b.kind == "heading":
            s = squash(LEAD.sub("", b.text))
            if skip and not to_end and b.level <= skip_level: skip = False
            for ph, exact, end in rules:
                if (s == ph) if exact else s.startswith(ph):
                    skip, skip_level, to_end = True, b.level, end; break
        if skip: log.drop("dropped_section", b.text if b.kind == "heading" else b.text[:80], b.line)
        else: out.append(b)
    return out


# -------------------------------------------------------- render + outline --
def render(blocks):
    parts = []
    for b in blocks:
        if b.kind == "heading": parts.append("#" * b.level + " " + b.text)
        elif b.kind == "code":  parts.append(f"```{b.meta.get('lang', '')}\n{b.text}\n```")
        elif b.kind == "callout": parts.append(f"> **{b.meta['label']}:** {b.text}".rstrip())
        else: parts.append(b.text)
    return "\n\n".join(parts) + "\n"

def outline(blocks):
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

def qa(text_out, items, blocks, chars_in, cfg, audit):
# ------------------------------------------------------------------- QA ---
    w, m = [], {}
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
    fail = []
    codey = sum(1 for i in items if re.fullmatch(r"[a-z0-9_ ]{1,30}", i["title"]) and i["level"] >= 2)
    if items and codey / len(items) > 0.4: fail.append("most headings look like code comments - source has no real headings")
    if items and not any(re.match(r"(Chapter|Part|Appendix|\d+\.\d+)", i["title"]) for i in items):
        fail.append("no chapter/part/numbered headings found - structure not recoverable")
    if items and sizes and statistics.median(sizes) > 3 * cfg["max_section_chars"]: fail.append("sections are huge - headings too sparse")
    status = "FAIL" if fail else ("WARN" if w else "PASS")
    return {"status": status, "warnings": fail + w, "metrics": m}


# --------------------------------------------------------------- profile ---
def profile(text):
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
    audit, lexicon, toc_entries = Audit(), {}, []
    t = normalize(text)
    blocks = parse(t)
    blocks = stage_tables(blocks, audit, lexicon, toc_entries)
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
    out = render(blocks)
    items = outline(blocks)
    return out, items, qa(out, items, blocks, len(t), cfg, audit), audit


def clean_markdown(text, name, cfg=None):
    """Return cleaned Markdown for use by the RAG document-ingestion pipeline."""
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
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if path:
        with open(path, encoding="utf-8") as f: cfg.update(json.load(f))
    return cfg

def process(path, outdir, cfg):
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

def bookclean(paths, outdir, cfg_path=None):
    ''' Clean a set of PDF-converted text files and produce structured Markdown output.
    Args:
    paths: list of input text file paths
    outdir: output directory for cleaned files
    cfg_path: optional path to a JSON config file to override defaults'''
    cfg = load_cfg(cfg_path)
    reports = {}
    outputs = {}
    for path in paths:
        name, out, report = process(path, outdir, cfg)
        reports[name] = report
        outputs[name] = out
    return reports, outputs
