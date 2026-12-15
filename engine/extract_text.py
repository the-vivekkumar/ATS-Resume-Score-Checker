#!/usr/bin/env python3
"""Optional helper (Resume ATS Score Checker 2.0.0): get text and layout facts from a resume.

Self-contained, no network, writes no files. DOCX and TXT need only the standard library.
PDF works only if pypdf or pdfplumber is already installed; otherwise use your agent's
file reader. Prints JSON that analyze_resume.py accepts as --resume.
  extract_text.py resume.docx > resume.json
"""
import sys

sys.path[:] = [p for p in sys.path if p not in ("", ".")]  # never import from the working folder

import io
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PART_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 15
MAX_CHARS = 100_000
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


class InputError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def walk(element):
    """Visit elements in document order, skipping the duplicate copy of each text box."""
    for child in element:
        if child.tag != FALLBACK:
            yield child
            yield from walk(child)


def read_part(archive, name):
    if archive.getinfo(name).file_size > MAX_PART_BYTES:
        raise InputError("file_too_large", "The DOCX expands to too much data.")
    data = archive.read(name)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise InputError("invalid_file", "The DOCX contains XML that is not allowed.")
    return ET.fromstring(data)


def read_docx(data):
    layout = {"format": "docx", "tables": 0, "text_boxes": 0, "images": 0, "columns": 1,
              "contact_only_in_header": False}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        extras = sorted(n for n in names if re.fullmatch(r"word/(?:header|footer)\d*\.xml", n))
        texts = []
        for name in ["word/document.xml"] + extras:
            pieces = []
            for el in walk(read_part(archive, name)):
                if el.tag == W + "p":
                    pieces.append("\n")
                elif el.tag == W + "t":
                    pieces.append(el.text or "")
                elif el.tag in (W + "tab", W + "br"):
                    pieces.append(" ")
                elif el.tag == W + "tbl":
                    layout["tables"] += 1
                elif el.tag == W + "txbxContent":
                    layout["text_boxes"] += 1
                elif el.tag in (W + "drawing", W + "pict"):
                    layout["images"] += not any(c.tag == W + "txbxContent" for c in walk(el))
                elif el.tag == W + "cols":
                    count = el.get(W + "num", "1")
                    layout["columns"] = max(layout["columns"], int(count) if count.isdigit() else 1)
            texts.append("".join(pieces).strip())
    body, extra = texts[0], "\n".join(t for t in texts[1:] if t)
    email = re.compile(r"[\w.+-]+@[\w-]+\.\w+")
    layout["contact_only_in_header"] = bool(email.search(extra)) and not email.search(body)
    return (extra + "\n" + body).strip(), layout


def read_pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            import pdfplumber
        except ImportError:
            raise InputError("pdf_reader_unavailable", "No PDF library is installed. Read the PDF with "
                             "your agent's file reader and save its text to a .txt file.")
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = pdf.pages
            if len(pages) <= MAX_PDF_PAGES:
                return "\n".join(p.extract_text() or "" for p in pages), {"format": "pdf"}
    else:
        pages = PdfReader(io.BytesIO(data)).pages
        if len(pages) <= MAX_PDF_PAGES:
            return "\n".join(p.extract_text() or "" for p in pages), {"format": "pdf"}
    raise InputError("too_many_pages", f"The PDF has more than {MAX_PDF_PAGES} pages.")


def extract(data, filename):
    """Return (text, layout facts) for a resume given its bytes and name."""
    ext = os.path.splitext(filename.lower())[1]
    if ext not in (".pdf", ".docx", ".txt", ".md"):
        raise InputError("unsupported_type", "Use a .pdf, .docx or .txt resume.")
    if len(data) > MAX_FILE_BYTES:
        raise InputError("file_too_large", "The resume is larger than 5 MB.")
    if (ext == ".pdf" and b"%PDF-" not in data[:1024]) or (ext == ".docx" and data[:2] != b"PK"):
        raise InputError("invalid_file", f"The file is not a real {ext[1:].upper()} file.")
    try:
        if ext == ".docx":
            text, layout = read_docx(data)
        elif ext == ".pdf":
            text, layout = read_pdf(data)
        else:
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            text, layout = data.decode(encoding, errors="replace"), {"format": "text"}
    except InputError:
        raise
    except Exception:  # parser errors can quote file contents, so they are not passed on
        raise InputError("invalid_file", "The resume could not be read. It may be damaged or password-protected.")
    text = text.strip()
    if not text:
        raise InputError("no_text", "No text found. Scanned or image-only resumes are not supported.")
    if len(text) > MAX_CHARS:
        raise InputError("file_too_large", "The resume contains too much text.")
    return text, layout


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        if len(args) != 1 or args[0].startswith("-"):
            raise InputError("bad_arguments", "Usage: extract_text.py RESUME_FILE")
        if not os.path.isfile(args[0]):
            raise InputError("file_not_found", f"No file at: {args[0]}")
        with open(args[0], "rb") as handle:
            data = handle.read(MAX_FILE_BYTES + 1)
        text, layout = extract(data, args[0])
        print(json.dumps({"ok": True, "text": text, "layout": layout}))
        return 0
    except InputError as error:
        failure, status = {"code": error.code, "message": str(error)}, 2
    except Exception as error:
        failure, status = {"code": "internal_error", "message": type(error).__name__}, 1
    print(json.dumps({"ok": False, "error": failure}))
    return status


if __name__ == "__main__":
    sys.exit(main())
