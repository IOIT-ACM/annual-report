#!/usr/bin/env python3
"""
Generate LaTeX Tables from CSV Source Files for IOIT ACM Annual Report
======================================================================
Generates:
  1. REPORT/2025/members-table.tex (IQAC Compliant Members Directory)
  2. REPORT/2025/team-table.tex    (Team Directory Table included in team.tex)

Usage:
  python generate_tex_tables.py members --csv members.csv --out REPORT/2025/members-table.tex
  python generate_tex_tables.py team --csv team.csv --out REPORT/2025/team-table.tex
"""

import sys
import csv
import argparse
from pathlib import Path

def escape_latex(text: str) -> str:
    """Escape LaTeX special characters in string inputs."""
    if text is None:
        return ""
    text = str(text).strip()
    replacements = [
        ('\\', r'\textbackslash{}'),
        ('&', r'\&'),
        ('%', r'\%'),
        ('$', r'\$'),
        ('#', r'\#'),
        ('_', r'\_'),
        ('{', r'\{'),
        ('}', r'\}'),
        ('~', r'\textasciitilde{}'),
        ('^', r'\textasciicircum{}'),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text

def fix_team_tex_includes():
    """Auto-fix illegal \\include{2025/team-table.tex} to \\input{2025/team-table.tex} inside REPORT/2025/team.tex."""
    team_tex_path = Path("REPORT/2025/team.tex")
    if team_tex_path.exists():
        content = team_tex_path.read_text(encoding='utf-8')
        updated = False
        if r"\include{2025/team-table.tex}" in content:
            content = content.replace(r"\include{2025/team-table.tex}", r"\input{2025/team-table.tex}")
            updated = True
        elif r"\include{2025/team-table}" in content:
            content = content.replace(r"\include{2025/team-table}", r"\input{2025/team-table}")
            updated = True

        if updated:
            team_tex_path.write_text(content, encoding='utf-8')
            print("  ℹ Auto-fixed: Changed illegal '\\include' to '\\input{2025/team-table.tex}' in REPORT/2025/team.tex")

def generate_members_tex(csv_path: str, out_tex_path: str):
    """Generate IQAC-compliant members-table.tex from CSV."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    rows = []
    with open(path, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            normalized = {k.strip().lower().replace(" ", "").replace("_", "").replace(".", ""): v for k, v in row.items()}

            sr_no = normalized.get("srno") or str(idx)
            enrollment = normalized.get("enrollmentno") or normalized.get("studentcode") or normalized.get("enrollment") or ""
            name = normalized.get("nameofstudent") or normalized.get("fullname") or normalized.get("name") or ""
            dept = normalized.get("department") or normalized.get("dept") or ""
            cls = normalized.get("class") or normalized.get("year") or ""

            rows.append((sr_no, enrollment, name, dept, cls))

    tex_content = r"""\section*{List of Student Members}
\addcontentsline{toc}{section}{List of Student Members}

\medskip

\begin{longtable}{|c|p{3.2cm}|>{\raggedright\arraybackslash}p{5.5cm}|c|c|}
\hline
\textbf{Sr. No.} & \textbf{Enrollment no.} & \textbf{Name of student} & \textbf{Department} & \textbf{Class} \\
\hline
\endfirsthead

\hline
\textbf{Sr. No.} & \textbf{Enrollment no.} & \textbf{Name of student} & \textbf{Department} & \textbf{Class} \\
\hline
\endhead

\hline
\endfoot

\hline
\endlastfoot
"""

    for sr, enr, name, dept, cls in rows:
        tex_content += f"{escape_latex(sr)} & {escape_latex(enr)} & {escape_latex(name)} & {escape_latex(dept)} & {escape_latex(cls)} \\\\\n\\hline\n"

    tex_content += "\\end{longtable}\n"

    out_path = Path(out_tex_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tex_content, encoding='utf-8')
    print(f"✓ Successfully generated Members Table: {out_tex_path} ({len(rows)} entries)")


def generate_team_tex(csv_path: str, out_tex_path: str):
    """Generate team directory table section from CSV."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    rows = []
    with open(path, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            normalized = {k.strip().lower().replace(" ", "").replace("_", ""): v for k, v in row.items()}
            name = normalized.get("name") or ""
            position = normalized.get("position") or normalized.get("post") or ""
            email = normalized.get("email") or normalized.get("emailid") or ""
            year = normalized.get("year") or ""
            rows.append((name, position, email, year))

    tex_content = r"""\section*{Team Directory}

\footnotesize
\renewcommand{\arraystretch}{1.3}
\setlength{\tabcolsep}{4pt}

\begin{tabularx}{\textwidth}{|>{\raggedright\arraybackslash}X|>{\raggedright\arraybackslash}X|>{\raggedright\arraybackslash}X|c|}
\hline
\textbf{Name} & \textbf{Position} & \textbf{Email ID} & \textbf{Year} \\
\hline
"""

    for name, pos, email, yr in rows:
        tex_content += f"{escape_latex(name)} & {escape_latex(pos)} & {escape_latex(email)} & {escape_latex(yr)} \\\\\n\\hline\n"

    tex_content += "\\end{tabularx}\n"

    out_path = Path(out_tex_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tex_content, encoding='utf-8')
    print(f"✓ Successfully generated Team Table: {out_tex_path} ({len(rows)} entries)")

    # Ensure team.tex doesn't crash on LaTeX build due to \include
    fix_team_tex_includes()


def main():
    parser = argparse.ArgumentParser(description="Generate LaTeX tables for Members and Team from CSV source files.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Members command
    cmd_members = subparsers.add_parser("members", help="Generate IQAC Members List LaTeX Table")
    cmd_members.add_argument("--csv", required=True, help="Input members CSV file path")
    cmd_members.add_argument("--out", default="REPORT/2025/members-table.tex", help="Output .tex file path (default: REPORT/2025/members-table.tex)")

    # Team command
    cmd_team = subparsers.add_parser("team", help="Generate Team Directory LaTeX Table")
    cmd_team.add_argument("--csv", required=True, help="Input team CSV file path")
    cmd_team.add_argument("--out", default="REPORT/2025/team-table.tex", help="Output .tex file path (default: REPORT/2025/team-table.tex)")

    args = parser.parse_args()

    if args.command == "members":
        generate_members_tex(args.csv, args.out)
    elif args.command == "team":
        generate_team_tex(args.csv, args.out)

if __name__ == "__main__":
    main()
