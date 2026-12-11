import io
import re
from typing import Any
from pypdf import PdfReader

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "with",
    "by", "from", "notes", "note", "pdf", "unit", "chapter", "module", "sem",
    "semester", "part", "lecture", "study", "guide", "handout",
}

SUBJECT_KEYWORDS: dict[str, list[str]] = {
    "data structures": [
        "array", "linked list", "stack", "queue", "tree", "binary", "bst",
        "avl", "graph", "bfs", "dfs", "hashing", "heap", "sorting", "recursion",
        "complexity", "big o", "traversal", "pointer",
    ],
    "database management systems": [
        "sql", "relational", "er diagram", "normalization", "1nf", "2nf", "3nf",
        "bcnf", "transaction", "acid", "concurrency", "locking", "index", "b+ tree",
        "schema", "primary key", "foreign key", "join", "dbms",
    ],
    "operating systems": [
        "process", "thread", "scheduling", "cpu", "deadlock", "semaphore",
        "mutex", "paging", "segmentation", "virtual memory", "page replacement",
        "file system", "kernel", "interrupt", "synchronization",
    ],
    "computer networks": [
        "osi", "tcp", "udp", "ip", "routing", "subnet", "dns", "http", "https",
        "mac", "ethernet", "arp", "congestion", "flow control", "socket", "packet",
    ],
    "software engineering": [
        "sdlc", "agile", "scrum", "waterfall", "requirement", "uml", "testing",
        "unit test", "integration", "design pattern", "architecture", "maintenance",
    ],
    "discrete mathematics": [
        "set", "relation", "function", "logic", "proposition", "predicate",
        "induction", "combinatorics", "permutation", "graph theory", "boolean",
        "lattice", "group", "recurrence",
    ],
    "machine learning": [
        "regression", "classification", "supervised", "unsupervised", "neural",
        "gradient descent", "overfitting", "decision tree", "svm", "clustering",
        "k-means", "loss function", "training", "validation",
    ],
    "web technologies": [
        "html", "css", "javascript", "dom", "http", "rest", "api", "json",
        "flask", "react", "node", "responsive", "session", "cookie",
    ],
}

ROMAN_NUMERALS = {
    1: "i", 2: "ii", 3: "iii", 4: "iv", 5: "v",
    6: "vi", 7: "vii", 8: "viii", 9: "ix", 10: "x",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def verify_pdf_content(
    file_bytes: bytes,
    filename: str,
    title: str,
    subject: str,
    semester: str,
    unit: int,
) -> dict[str, Any]:
    """
    Validate that file_bytes is a readable PDF and verify consistency between:
    - filename and entered title
    - extracted PDF text and selected subject + unit
    Returns a structured verification report. If any check is uncertain or fails,
    status is set to 'needs_review' with clear explanations.
    """
    review_reasons: list[str] = []
    checks = {
        "valid_pdf": False,
        "readable_text": False,
        "filename_title_match": False,
        "subject_match": False,
        "unit_match": False,
    }

    if not file_bytes or not file_bytes[:5].startswith(b"%PDF-"):
        return {
            "status": "rejected",
            "match_status": "invalid_pdf",
            "checks": checks,
            "page_count": 0,
            "extracted_char_count": 0,
            "extracted_preview": "",
            "review_reasons": ["Uploaded file is not a valid PDF (missing %PDF header)."],
        }

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        page_count = len(reader.pages)
        if page_count == 0:
            return {
                "status": "rejected",
                "match_status": "invalid_pdf",
                "checks": checks,
                "page_count": 0,
                "extracted_char_count": 0,
                "extracted_preview": "",
                "review_reasons": ["PDF contains 0 pages."],
            }
        checks["valid_pdf"] = True
    except Exception as exc:
        return {
            "status": "rejected",
            "match_status": "invalid_pdf",
            "checks": checks,
            "page_count": 0,
            "extracted_char_count": 0,
            "extracted_preview": "",
            "review_reasons": [f"Could not parse PDF structure: {exc}"],
        }

    # Extract text from up to first 15 pages
    extracted_chunks: list[str] = []
    for page in reader.pages[:15]:
        try:
            txt = page.extract_text() or ""
            if txt.strip():
                extracted_chunks.append(txt.strip())
        except Exception:
            continue

    full_text = "\n".join(extracted_chunks).strip()
    lower_text = full_text.lower()
    char_count = len(full_text)
    word_count = len(re.findall(r"\b\w+\b", full_text))
    preview = full_text[:320].replace("\n", " ").strip()

    # 1. Check readable text
    if char_count >= 80 and word_count >= 15:
        checks["readable_text"] = True
    else:
        review_reasons.append(
            "PDF appears scanned, image-only, or has too little readable text "
            f"({word_count} words extracted). Sent to admin review queue."
        )

    # 2. Check filename vs title consistency
    base_filename = re.sub(r"\.pdf$", "", filename or "", flags=re.IGNORECASE)
    file_tokens = set(_tokenize(base_filename))
    title_tokens = set(_tokenize(title))

    if not title_tokens:
        review_reasons.append("Note title lacks descriptive keywords to compare with filename.")
    elif not file_tokens:
        review_reasons.append(
            f"Filename '{filename}' has no descriptive keywords matching title '{title}'."
        )
    else:
        overlap = file_tokens & title_tokens
        ratio = len(overlap) / max(1, min(len(file_tokens), len(title_tokens)))
        if overlap and ratio >= 0.4:
            checks["filename_title_match"] = True
        else:
            review_reasons.append(
                f"Filename '{filename}' does not clearly match entered title '{title}'. "
                "Please rename the file or update the title for clarity."
            )

    # 3. Check subject & unit in extracted text (only meaningful if text is readable)
    if checks["readable_text"]:
        subject_lower = subject.strip().lower()
        subject_tokens = _tokenize(subject_lower)
        domain_terms = SUBJECT_KEYWORDS.get(subject_lower, [])

        # Match either explicit subject phrase/tokens or domain keywords
        direct_phrase = subject_lower in lower_text
        token_hits = sum(1 for t in subject_tokens if re.search(rf"\b{re.escape(t)}\b", lower_text))
        domain_hits = sum(1 for kw in domain_terms if kw in lower_text)

        if direct_phrase or (subject_tokens and token_hits >= len(subject_tokens)) or domain_hits >= 2:
            checks["subject_match"] = True
        else:
            review_reasons.append(
                f"PDF text does not strongly confirm subject '{subject}'. "
                "Verify that the correct subject was selected."
            )

        # Unit check: look for "unit 2", "unit-2", "unit ii", "module 2", "chapter 2"
        roman = ROMAN_NUMERALS.get(unit, "")
        unit_patterns = [
            rf"\bunit\s*[-:]?\s*0*{unit}\b",
            rf"\bmodule\s*[-:]?\s*0*{unit}\b",
            rf"\bchapter\s*[-:]?\s*0*{unit}\b",
        ]
        if roman:
            unit_patterns.append(rf"\bunit\s*[-:]?\s*{roman}\b")

        if any(re.search(pat, lower_text) for pat in unit_patterns):
            checks["unit_match"] = True
        else:
            review_reasons.append(
                f"Could not find a clear reference to Unit {unit} in the PDF text. "
                "Confirm the unit number matches the document."
            )
    else:
        review_reasons.append(
            "Subject and unit could not be automatically verified because readable text was insufficient."
        )

    all_passed = all(checks.values())
    status = "published" if all_passed else "needs_review"
    match_status = "verified" if all_passed else "needs_review"

    return {
        "status": status,
        "match_status": match_status,
        "checks": checks,
        "page_count": page_count,
        "extracted_char_count": char_count,
        "extracted_preview": preview,
        "review_reasons": review_reasons,
    }
