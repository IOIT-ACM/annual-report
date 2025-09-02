#!/usr/bin/env python3
"""
Document Reader Agent Tool
===========================
Reads content from .docx, .doc, and .pdf files and outputs clean text.

Usage:
    python read_documents.py <file_path> [options]
    python read_documents.py <file1> <file2> ...   # batch mode

Options:
    --format     Output format: text (default), json, markdown
    --pages      PDF only: page range, e.g. "1-5" or "3"
    --tables     Include tables in output (default: True)
    --metadata   Include file metadata (default: False)
    --out        Write output to a file instead of stdout

Examples:
    python read_documents.py report.pdf
    python read_documents.py contract.docx --format json
    python read_documents.py old_doc.doc --metadata
    python read_documents.py report.pdf --pages 1-10 --out extracted.txt
    python read_documents.py *.pdf --format markdown
"""

import sys
import json
import argparse
import subprocess
import tempfile
from pathlib import Path


# ─────────────────────────────────────────────
# PDF Reading
# ─────────────────────────────────────────────

def read_pdf(file_path: str, pages: str | None = None, include_tables: bool = True, include_metadata: bool = False) -> dict:
    """Extract content from a PDF file."""
    result = {"file": file_path, "type": "pdf", "text": "", "tables": [], "metadata": {}}

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # --- Metadata ---
    if include_metadata:
        try:
            raw = subprocess.check_output(["pdfinfo", file_path], text=True, stderr=subprocess.DEVNULL)
            meta = {}
            for line in raw.splitlines():
                if ":" in line:
                    k, _, v = line.partition(":")
                    meta[k.strip()] = v.strip()
            result["metadata"] = meta
        except Exception:
            pass

    # --- Parse page range ---
    page_range = None
    if pages:
        parts = pages.split("-")
        try:
            if len(parts) == 1:
                page_range = (int(parts[0]), int(parts[0]))
            else:
                page_range = (int(parts[0]), int(parts[1]))
        except ValueError:
            print(f"[WARNING] Invalid page range '{pages}', reading all pages.", file=sys.stderr)

    # --- Text extraction via pdfplumber ---
    try:
        import pdfplumber
        with pdfplumber.open(file_path) as pdf:
            total = len(pdf.pages)
            result["metadata"]["page_count"] = total

            start = (page_range[0] - 1) if page_range else 0
            end   = page_range[1] if page_range else total

            text_parts = []
            for i, page in enumerate(pdf.pages[start:end], start=start + 1):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    text_parts.append(f"[Page {i}]\n{page_text}")

                if include_tables:
                    for tbl in page.extract_tables() or []:
                        result["tables"].append({"page": i, "data": tbl})

            result["text"] = "\n\n".join(text_parts)

    except ImportError:
        # Fallback to pdftotext CLI
        cmd = ["pdftotext", "-layout"]
        if page_range:
            cmd += ["-f", str(page_range[0]), "-l", str(page_range[1])]
        cmd += [file_path, "-"]
        raw = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        result["text"] = raw

    return result


# ─────────────────────────────────────────────
# DOCX Reading
# ─────────────────────────────────────────────

def read_docx(file_path: str, include_tables: bool = True, include_metadata: bool = False) -> dict:
    """Extract content from a .docx file."""
    result = {"file": file_path, "type": "docx", "text": "", "tables": [], "metadata": {}}

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        from docx import Document
        doc = Document(file_path)

        # --- Metadata ---
        if include_metadata:
            props = doc.core_properties
            result["metadata"] = {
                "author":   props.author or "",
                "title":    props.title or "",
                "subject":  props.subject or "",
                "created":  str(props.created) if props.created else "",
                "modified": str(props.modified) if props.modified else "",
                "revision": props.revision,
            }

        # --- Paragraphs ---
        paragraphs = []
        for para in doc.paragraphs:
            stripped = para.text.strip()
            if stripped:
                # Prefix headings clearly
                if para.style and para.style.name and para.style.name.startswith("Heading"):
                    level = para.style.name.split()[-1]
                    prefix = "#" * int(level) if level.isdigit() else "#"
                    paragraphs.append(f"{prefix} {stripped}")
                else:
                    paragraphs.append(stripped)

        result["text"] = "\n\n".join(paragraphs)

        # --- Tables ---
        if include_tables:
            for idx, table in enumerate(doc.tables, 1):
                rows = []
                for row in table.rows:
                    rows.append([cell.text.strip() for cell in row.cells])
                result["tables"].append({"table_index": idx, "data": rows})

    except ImportError:
        # Fallback to pandoc
        out = subprocess.check_output(
            ["pandoc", file_path, "-t", "plain", "--wrap=none"],
            text=True, stderr=subprocess.DEVNULL
        )
        result["text"] = out

    return result


# ─────────────────────────────────────────────
# DOC Reading (legacy .doc → convert first)
# ─────────────────────────────────────────────

def read_doc(file_path: str, include_tables: bool = True, include_metadata: bool = False) -> dict:
    """Extract content from a legacy .doc file by converting to .docx first."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Try pandoc directly first (fastest)
    try:
        out = subprocess.check_output(
            ["pandoc", file_path, "-t", "plain", "--wrap=none"],
            text=True, stderr=subprocess.DEVNULL
        )
        if out.strip():
            result = {"file": file_path, "type": "doc", "text": out.strip(), "tables": [], "metadata": {}}
            return result
    except Exception:
        pass

    # Fallback: try LibreOffice conversion to docx, then read
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            soffice_script = "/mnt/scripts/office/soffice.py"
            if Path(soffice_script).exists():
                subprocess.check_call(
                    ["python3", soffice_script, "--headless", "--convert-to", "docx",
                     "--outdir", tmpdir, file_path],
                    stderr=subprocess.DEVNULL
                )
            else:
                subprocess.check_call(
                    ["libreoffice", "--headless", "--convert-to", "docx",
                     "--outdir", tmpdir, file_path],
                    stderr=subprocess.DEVNULL
                )
            converted = Path(tmpdir) / (path.stem + ".docx")
            if converted.exists():
                result = read_docx(str(converted), include_tables=include_tables, include_metadata=include_metadata)
                result["file"] = file_path
                result["type"] = "doc"
                return result
        except Exception:
            pass

    raise RuntimeError(
        f"Could not extract text from '{file_path}'. "
        "Ensure pandoc or LibreOffice is installed."
    )


# ─────────────────────────────────────────────
# Output Formatters
# ─────────────────────────────────────────────

def format_text(result: dict, include_metadata: bool) -> str:
    lines = []
    lines.append(f"{'='*60}")
    lines.append(f"FILE: {result['file']}")
    lines.append(f"TYPE: {result['type'].upper()}")

    if include_metadata and result.get("metadata"):
        lines.append("\n--- Metadata ---")
        for k, v in result["metadata"].items():
            if v:
                lines.append(f"  {k}: {v}")

    lines.append(f"\n--- Content ---\n")
    lines.append(result["text"] or "(no text extracted)")

    if result.get("tables"):
        lines.append(f"\n--- Tables ({len(result['tables'])} found) ---")
        for tbl in result["tables"]:
            key = tbl.get("page") or tbl.get("table_index")
            label = "Page" if "page" in tbl else "Table"
            lines.append(f"\n[{label} {key}]")
            for row in tbl["data"]:
                lines.append("  | " + " | ".join(str(c) for c in row) + " |")

    lines.append(f"\n{'='*60}\n")
    return "\n".join(lines)


def format_markdown(result: dict, include_metadata: bool) -> str:
    lines = []
    lines.append(f"# {Path(result['file']).name}\n")

    if include_metadata and result.get("metadata"):
        lines.append("## Metadata\n")
        for k, v in result["metadata"].items():
            if v:
                lines.append(f"- **{k}**: {v}")
        lines.append("")

    lines.append("## Content\n")
    lines.append(result["text"] or "_No text extracted._")

    if result.get("tables"):
        lines.append(f"\n## Tables\n")
        for tbl in result["tables"]:
            key = tbl.get("page") or tbl.get("table_index")
            label = "Page" if "page" in tbl else "Table"
            lines.append(f"\n### {label} {key}\n")
            rows = tbl["data"]
            if rows:
                # Header row
                lines.append("| " + " | ".join(str(c) for c in rows[0]) + " |")
                lines.append("| " + " | ".join(["---"] * len(rows[0])) + " |")
                for row in rows[1:]:
                    lines.append("| " + " | ".join(str(c) for c in row) + " |")

    return "\n".join(lines)


def format_json(result: dict) -> str:
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)


# ─────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────

def read_document(file_path: str, pages: str | None = None, include_tables: bool = True,
                  include_metadata: bool = False) -> dict:
    """Dispatch to the correct reader based on file extension."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return read_pdf(file_path, pages=pages, include_tables=include_tables, include_metadata=include_metadata)
    elif ext == ".docx":
        return read_docx(file_path, include_tables=include_tables, include_metadata=include_metadata)
    elif ext == ".doc":
        return read_doc(file_path, include_tables=include_tables, include_metadata=include_metadata)
    else:
        raise ValueError(f"Unsupported file type: '{ext}'. Supported: .pdf, .docx, .doc")


def main():
    parser = argparse.ArgumentParser(
        description="Read content from .docx, .doc, and .pdf files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("files", nargs="+", help="Path(s) to document file(s)")
    parser.add_argument("--format", choices=["text", "json", "markdown"], default="text",
                        help="Output format (default: text)")
    parser.add_argument("--pages", default=None,
                        help="PDF page range, e.g. '1-5' or '3' (PDF only)")
    parser.add_argument("--no-tables", dest="tables", action="store_false", default=True,
                        help="Skip table extraction")
    parser.add_argument("--metadata", action="store_true", default=False,
                        help="Include file metadata in output")
    parser.add_argument("--out", default=None, help="Write output to this file")

    args = parser.parse_args()

    all_output = []
    errors = []

    for file_path in args.files:
        try:
            result = read_document(
                file_path,
                pages=args.pages,
                include_tables=args.tables,
                include_metadata=args.metadata,
            )

            if args.format == "json":
                all_output.append(format_json(result))
            elif args.format == "markdown":
                all_output.append(format_markdown(result, args.metadata))
            else:
                all_output.append(format_text(result, args.metadata))

            print(f"✓ Read: {file_path}", file=sys.stderr)

        except Exception as e:
            msg = f"✗ Error reading '{file_path}': {e}"
            print(msg, file=sys.stderr)
            errors.append(msg)

    final = "\n".join(all_output)

    if args.out:
        Path(args.out).write_text(final, encoding="utf-8")
        print(f"✓ Output written to: {args.out}", file=sys.stderr)
    else:
        print(final)

    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
