#!/usr/bin/env python3
"""LaTeX asset audit tool to cross-check image references against disk.

Scans LaTeX (`.tex`) files for `\\includegraphics{...}` references and compares
them directly against actual image files found on disk within a directory tree.

Key Audit Checks:
  - Broken References : LaTeX `\\includegraphics` calls pointing to missing files.
  - Unused Images     : Image files residing on disk that are never referenced.
  - Matched Images    : Successfully resolved image paths.
  - Audit Summary     : Total counts for files scanned, references, and status breakdown.

Usage:
    python check_assets.py
    python check_assets.py --root /path/to/project
    python check_assets.py --report-dir /path/to/REPORT
    python check_assets.py --ext png,jpg,jpeg,pdf,eps

Arguments:
    --root        Project root directory containing REPORT/ (Default: current directory).
    --report-dir  Path to REPORT folder (Default: <root>/REPORT).
    --ext         Comma-separated list of image extensions to scan.
                  (Default: .png, .jpg, .jpeg, .gif, .bmp, .eps)
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


DEFAULT_IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".eps"]

# Matches \includegraphics, \includegraphics[options]{path}
INCLUDEGRAPHICS_RE = re.compile(
    r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}"
)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def strip_latex_comments(text: str) -> str:
    """Remove LaTeX comments (unescaped %) line by line, keeping line numbers intact."""
    out_lines = []
    for line in text.split("\n"):
        idx = None
        i = 0
        while i < len(line):
            if line[i] == "%" and (i == 0 or line[i - 1] != "\\"):
                idx = i
                break
            i += 1
        out_lines.append(line if idx is None else line[:idx])
    return "\n".join(out_lines)


def rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def candidate_paths(reference: str, tex_file: Path, report_dir: Path, root: Path,
                     image_extensions: list[str]) -> list[Path]:
    """Build plausible absolute paths for a raw \\includegraphics argument."""
    reference = reference.strip()
    ref_path = Path(reference)

    bases = [
        tex_file.parent / ref_path,   # relative to the .tex file's own folder (LaTeX's real order)
        report_dir / ref_path,        # relative to REPORT/
        root / ref_path,              # relative to project root
    ]
    if reference.replace("\\", "/").startswith("REPORT/"):
        stripped = Path(reference.replace("\\", "/")[len("REPORT/"):])
        bases.append(report_dir / stripped)

    candidates: list[Path] = []
    for base in bases:
        candidates.append(base)
        if ref_path.suffix == "":  # LaTeX allows omitting the extension
            for ext in image_extensions:
                candidates.append(Path(str(base) + ext))

    seen = set()
    unique = []
    for c in candidates:
        rc = c.resolve()
        if rc not in seen:
            seen.add(rc)
            unique.append(rc)
    return unique


def resolve_reference(reference: str, tex_file: Path, report_dir: Path, root: Path,
                       image_extensions: list[str]) -> Path | None:
    for candidate in candidate_paths(reference, tex_file, report_dir, root, image_extensions):
        if candidate.is_file():
            return candidate
    return None


def find_tex_files(report_dir: Path) -> list[Path]:
    return sorted(report_dir.rglob("*.tex"))


def extract_tex_references(tex_files: list[Path]) -> list[dict]:
    references = []
    for tex_file in tex_files:
        try:
            content = tex_file.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"WARNING: could not read {tex_file}: {e}")
            continue

        content = strip_latex_comments(content)

        for match in INCLUDEGRAPHICS_RE.finditer(content):
            raw_ref = match.group(1).strip()
            line_no = content[: match.start()].count("\n") + 1
            references.append({"tex_file": tex_file, "line": line_no, "raw_ref": raw_ref})
    return references


def find_disk_images(report_dir: Path, image_extensions: list[str]) -> list[Path]:
    images = []
    for ext in image_extensions:
        images.extend(report_dir.rglob(f"*{ext}"))
    return sorted(set(p.resolve() for p in images))


def group_by_folder(rows: list[tuple[str, str]]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for folder, line_text in rows:
        grouped.setdefault(folder, []).append(line_text)
    return grouped


def print_header(number: str, title: str) -> None:
    print()
    line = f"[{number}] {title}"
    print(line)
    print("-" * len(line))


def print_ok(message: str) -> None:
    print(f"  OK  - {message}")


def print_grouped(rows: list[tuple[str, str]]) -> None:
    grouped = group_by_folder(rows)
    for folder in sorted(grouped):
        suffix = "" if folder.endswith(".tex") else "/"
        print(f"  {folder}{suffix}")
        for line_text in grouped[folder]:
            print(f"      - {line_text}")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cross-check .tex \\includegraphics references against actual image files on disk."
    )
    parser.add_argument("--root", type=str, default=".", help="Project root folder (contains REPORT/). Default: current directory.")
    parser.add_argument("--report-dir", type=str, default=None, help="Path to REPORT folder. Default: <root>/REPORT")
    parser.add_argument(
        "--ext", type=str, default=None,
        help="Comma-separated list of image extensions to check, e.g. png,jpg,jpeg. Default: png,jpg,jpeg,gif,bmp,eps",
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    report_dir = Path(args.report_dir).resolve() if args.report_dir else (root / "REPORT")

    if args.ext:
        image_extensions = [f".{e.strip().lstrip('.')}" for e in args.ext.split(",") if e.strip()]
    else:
        image_extensions = DEFAULT_IMAGE_EXTENSIONS

    if not report_dir.is_dir():
        print(f"ERROR: REPORT directory not found: {report_dir}")
        return 1

    tex_files = find_tex_files(report_dir)
    tex_refs = extract_tex_references(tex_files)
    disk_images = find_disk_images(report_dir, image_extensions)

    # Resolve every tex reference to an absolute path (or None if unresolvable)
    for ref in tex_refs:
        ref["resolved"] = resolve_reference(ref["raw_ref"], ref["tex_file"], report_dir, root, image_extensions)

    disk_images_set = set(disk_images)
    resolved_paths = {r["resolved"] for r in tex_refs if r["resolved"] is not None}

    broken_refs = [r for r in tex_refs if r["resolved"] is None]
    matched_refs = [r for r in tex_refs if r["resolved"] is not None]
    unused_images = sorted(disk_images_set - resolved_paths)
    used_images = sorted(disk_images_set & resolved_paths)

    print("ASSET CHECK")
    print("=" * 60)
    print(f"  Project root       : {root}")
    print(f"  Report dir         : {rel(report_dir, root)}")
    print(f"  Image extensions   : {', '.join(image_extensions)}")
    print(f"  TeX files scanned  : {len(tex_files)}")
    print(f"  Images found on disk       : {len(disk_images)}")
    print(f"  \\includegraphics refs found : {len(tex_refs)}")

    # ---- 1. Broken references ----
    print_header("1", "TeX references that don't resolve to a real file")
    if broken_refs:
        rows = [
            (rel(r["tex_file"], root), f"line {r['line']}:  {{{r['raw_ref']}}}")
            for r in broken_refs
        ]
        print_grouped(rows)
    else:
        print_ok("every \\includegraphics reference resolves to a real file")

    # ---- 2. Unused images on disk ----
    print_header("2", "Images present on disk but never used in any .tex file")
    if unused_images:
        rows = []
        for p in unused_images:
            r = rel(p, root)
            if "/" in r:
                folder, name = r.rsplit("/", 1)
            else:
                folder, name = ".", r
            rows.append((folder, name))
        print_grouped(rows)
    else:
        print_ok("every image on disk is referenced by at least one .tex file")

    # ---- 3. Successfully matched images ----
    print_header("3", "Images successfully present and referenced (sample)")
    if used_images:
        print(f"  {len(used_images)} unique image file(s) are referenced correctly.")
        preview = used_images[:10]
        for p in preview:
            print(f"      - {rel(p, root)}")
        if len(used_images) > len(preview):
            print(f"      ... and {len(used_images) - len(preview)} more")
    else:
        print("  No images matched.")

    # ---- Summary ----
    print()
    print("SUMMARY")
    print("=" * 60)
    stats = {
        "Images found on disk": len(disk_images),
        "Images successfully used (present + referenced)": len(used_images),
        "Images present but UNUSED": len(unused_images),
        "\\includegraphics refs total": len(tex_refs),
        "\\includegraphics refs matched to a real file": len(matched_refs),
        "\\includegraphics refs BROKEN (no matching file)": len(broken_refs),
    }
    label_width = max(len(label) for label in stats) + 2
    for label, count in stats.items():
        print(f"  {label.ljust(label_width)} {str(count).rjust(4)}")

    total_problems = len(broken_refs) + len(unused_images)
    print("-" * 60)
    if total_problems == 0:
        print("  RESULT: PASS  -  every image on disk is used, every reference resolves.")
        return 0
    else:
        parts = []
        if broken_refs:
            parts.append(f"{len(broken_refs)} broken reference(s)")
        if unused_images:
            parts.append(f"{len(unused_images)} unused image(s)")
        print(f"  RESULT: FAIL  -  {' and '.join(parts)}. See sections above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
