#!/usr/bin/env python3

import csv
import argparse
from pathlib import Path


def escape_latex(text: str) -> str:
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


def normalize_row(row):
    return {
        str(k).strip().lower().replace(" ", "").replace("_", "").replace(".", ""): (
            str(v).strip() if v is not None else ""
        )
        for k, v in row.items()
    }


def get_value(row, *keys):
    for key in keys:
        value = row.get(key, "")
        if value:
            return value

    return ""


def fix_team_tex_includes():
    team_tex_path = Path("REPORT/2025/team.tex")

    if not team_tex_path.exists():
        return

    content = team_tex_path.read_text(encoding="utf-8")
    updated = False

    if r"\include{2025/team-table.tex}" in content:
        content = content.replace(
            r"\include{2025/team-table.tex}",
            r"\input{2025/team-table.tex}"
        )
        updated = True

    elif r"\include{2025/team-table}" in content:
        content = content.replace(
            r"\include{2025/team-table}",
            r"\input{2025/team-table}"
        )
        updated = True

    if updated:
        team_tex_path.write_text(content, encoding="utf-8")
        print(
            "Auto-fixed REPORT/2025/team.tex: "
            "changed \\include to \\input"
        )


def read_csv(csv_path: str):
    path = Path(csv_path)

    if not path.exists():
        raise FileNotFoundError(
            f"CSV file not found: {csv_path}"
        )

    with open(
        path,
        mode="r",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError(
                f"CSV file has no header: {csv_path}"
            )

        return [
            normalize_row(row)
            for row in reader
        ]


def generate_members_tex(csv_path: str, out_tex_path: str):
    rows = read_csv(csv_path)

    member_rows = []

    for idx, row in enumerate(rows, start=1):
        sr_no = get_value(row, "srno") or str(idx)

        enrollment = get_value(
            row,
            "enrollmentno",
            "studentcode",
            "enrollment"
        )

        name = get_value(
            row,
            "nameofstudent",
            "fullname",
            "name"
        )

        department = get_value(
            row,
            "department",
            "dept"
        )

        class_name = get_value(
            row,
            "class",
            "year"
        )

        member_rows.append(
            (
                sr_no,
                enrollment,
                name,
                department,
                class_name
            )
        )

    tex_content = r"""
\section*{ACM Student Chapter Members}
\addcontentsline{toc}{section}{ACM Student Chapter Members}

\subsection*{Membership Overview}
\bigskip

The AISSMS IOIT ACM Student Chapter proudly comprises \textbf{690 active ACM student members} across various undergraduate programs. Our membership spans multiple departments, fostering interdisciplinary collaboration and a vibrant technical community.

\bigskip

\subsection*{ACM Student Members Directory}
\bigskip

\scriptsize
\noindent
\textbf{Note:} The complete membership directory with Membership IDs, names, email addresses, and departmental affiliations is maintained in the official chapter records. The following section provides an organized reference.

\bigskip
\normalsize

\newpage

\section*{Membership Directory}
\addcontentsline{toc}{section}{Membership Directory}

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

    for sr_no, enrollment, name, department, class_name in member_rows:
        tex_content += (
            f"{escape_latex(sr_no)} & "
            f"{escape_latex(enrollment)} & "
            f"{escape_latex(name)} & "
            f"{escape_latex(department)} & "
            f"{escape_latex(class_name)} "
            r"\\"
            "\n\\hline\n"
        )

    tex_content += r"""
\end{longtable}
"""

    out_path = Path(out_tex_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        tex_content,
        encoding="utf-8"
    )

    print(
        f"Successfully generated Members Table: "
        f"{out_tex_path} ({len(member_rows)} entries)"
    )


def generate_team_tex(csv_path: str, out_tex_path: str):
    rows = read_csv(csv_path)

    team_rows = []

    for idx, row in enumerate(rows, start=1):
        sr_no = get_value(row, "srno") or str(idx)

        enrollment = get_value(
            row,
            "enrollmentno",
            "studentcode",
            "enrollment"
        )

        name = get_value(
            row,
            "nameofstudent",
            "fullname",
            "name"
        )

        position = get_value(
            row,
            "position",
            "post"
        )

        department = get_value(
            row,
            "department",
            "dept"
        )

        class_name = get_value(
            row,
            "class",
            "year"
        )

        team_rows.append(
            (
                sr_no,
                enrollment,
                name,
                position,
                department,
                class_name
            )
        )

    tex_content = r"""
\section*{Team Directory}

\footnotesize
\renewcommand{\arraystretch}{1.3}
\setlength{\tabcolsep}{4pt}

\begin{tabularx}{\textwidth}{|
>{\centering\arraybackslash}p{0.03\textwidth}|
>{\centering\arraybackslash}p{0.11\textwidth}|
>{\raggedright\arraybackslash}p{0.28\textwidth}|
>{\raggedright\arraybackslash}p{0.29\textwidth}|
>{\raggedright\arraybackslash}p{0.12\textwidth}|
>{\raggedright\arraybackslash}p{0.07\textwidth}|}
\hline
\textbf{Sr. No.} & \textbf{Enrollment No.} & \textbf{Name} & \textbf{Position} & \textbf{Department} & \textbf{Class} \\
\hline
"""

    for (
        sr_no,
        enrollment,
        name,
        position,
        department,
        class_name
    ) in team_rows:

        tex_content += (
            f"{escape_latex(sr_no)} & "
            f"{escape_latex(enrollment)} & "
            f"{escape_latex(name)} & "
            f"{escape_latex(position)} & "
            f"{escape_latex(department)} & "
            f"{escape_latex(class_name)} "
            r"\\"
            "\n\\hline\n"
        )

    tex_content += r"""
\hline
\end{tabularx}
"""

    out_path = Path(out_tex_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        tex_content,
        encoding="utf-8"
    )

    print(
        f"Successfully generated Team Table: "
        f"{out_tex_path} ({len(team_rows)} entries)"
    )

    fix_team_tex_includes()


def main():
    parser = argparse.ArgumentParser(
        description="Generate LaTeX tables from CSV source files."
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    cmd_members = subparsers.add_parser(
        "members",
        help="Generate Members Directory LaTeX table"
    )

    cmd_members.add_argument(
        "--csv",
        required=True,
        help="Input members CSV file"
    )

    cmd_members.add_argument(
        "--out",
        default="REPORT/2025/members-table.tex",
        help="Output LaTeX file"
    )

    cmd_team = subparsers.add_parser(
        "team",
        help="Generate Team Directory LaTeX table"
    )

    cmd_team.add_argument(
        "--csv",
        required=True,
        help="Input team CSV file"
    )

    cmd_team.add_argument(
        "--out",
        default="REPORT/2025/team-table.tex",
        help="Output LaTeX file"
    )

    args = parser.parse_args()

    if args.command == "members":
        generate_members_tex(
            args.csv,
            args.out
        )

    elif args.command == "team":
        generate_team_tex(
            args.csv,
            args.out
        )


if __name__ == "__main__":
    main()
