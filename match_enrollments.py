#!/usr/bin/env python3
"""
match_enrollments.py
---------------------
Matches a list of student names (from an input CSV) against the master
"Student Profile Report for QS1.xlsx" file, and exports a single CSV
containing, for every input name, the best matching student record(s)
including Enrollment No, Student Code, and other identifying details.

HOW TO USE
----------
1. Put this script, your input CSV, and the QS1 xlsx file in the same folder
  (or edit the paths in the CONFIG section below).
2. Your input CSV must have a column named "Name" (case-insensitive).
3. Run:  python match_enrollments.py
4. Output will be written to: matched_enrollments_output.csv
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import pandas as pd

# ----------------------------- CONFIG ---------------------------------- #

INPUT_CSV = ".sisyphus/originalmembers.csv"                      # CSV with a "Name" column
QS1_FILE = ".sisyphus/RAW/Student Profile Report for QS1.xlsx"   # master data file
OUTPUT_CSV = ".sisyphus/matched_enrollments_output.csv"

# Fuzzy match acceptance threshold (0-100). Below this -> "Not Found".
FUZZY_THRESHOLD = 80

# If top score and next-best score are within this margin, export both
AMBIGUITY_MARGIN = 3

# Columns to carry over from QS1 into the output
OUTPUT_QS1_COLUMNS = [
    "STUDENT CODE",
    "ENROLLMENT NO",
    "STUDENT ID",
    "ROLL NUMBER",
    "BRANCH DESCRIPTION",
    "ADMISSION YEAR",
    "SESSION",
    "STUDENT EMAIL ID",
]

# ------------------------------------------------------------------------ #

try:
    from rapidfuzz import fuzz

    def similarity(a: str, b: str) -> float:
        return float(fuzz.ratio(a, b))

    print("[INIT] Using rapidfuzz engine for fuzzy matching.", flush=True)
except ImportError:
    from difflib import SequenceMatcher

    def similarity(a: str, b: str) -> float:
        return SequenceMatcher(None, a, b).ratio() * 100

    print("[INIT] rapidfuzz not installed - using built-in difflib fallback.", flush=True)


def normalize_name(name: str) -> str:
    """Lowercase, strip accents/punctuation, collapse whitespace."""
    if pd.isna(name):
        return ""
    name = str(name)
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = name.lower()
    name = re.sub(r"[^a-z\s]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def normalize_email(email: str) -> str:
    if pd.isna(email):
        return ""
    return str(email).strip().lower()


def find_column(df: pd.DataFrame, *keywords: str) -> Optional[str]:
    """Find a column whose header contains all given keywords (case-insensitive)."""
    for col in df.columns:
        col_norm = str(col).strip().lower()
        if all(kw.lower() in col_norm for kw in keywords):
            return str(col)
    return None


def load_input_names(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)

    name_col = find_column(df, "name")
    if not name_col:
        sys.exit(
            f"ERROR: Missing required 'Name' column in {path}. "
            f"Columns found: {list(df.columns)}"
        )

    mem_col = (
        find_column(df, "membership", "id")
        or find_column(df, "membership id")
        or find_column(df, "sr", "no")
    )
    email_col = find_column(df, "email")

    column_map = {name_col: "Name"}
    if mem_col and mem_col != name_col:
        column_map[mem_col] = "Membership ID"
    if email_col and email_col != name_col:
        column_map[email_col] = "Email"

    df = df.rename(columns=column_map)

    if "Membership ID" not in df.columns:
        df["Membership ID"] = ""
    if "Email" not in df.columns:
        df["Email"] = ""

    df["Membership ID"] = df["Membership ID"].fillna("").astype(str).str.strip()
    df["Name"] = df["Name"].fillna("").astype(str).str.strip()
    df["Email"] = df["Email"].fillna("").astype(str).str.strip()

    df["__norm_name__"] = df["Name"].apply(normalize_name)
    df["__norm_email__"] = df["Email"].apply(normalize_email)

    return df


def load_qs1(path: str) -> Tuple[pd.DataFrame, Dict[str, Optional[str]]]:
    raw_df = pd.read_excel(path, dtype=str, header=None)

    header_idx = None
    for idx in range(min(30, len(raw_df))):
        row_vals = [
            str(val).strip().lower()
            for val in raw_df.iloc[idx]
            if pd.notna(val) and str(val).strip()
        ]

        # Ignore banner/title rows (rows 1-7) that don't have multiple table columns
        if len(row_vals) < 4:
            continue

        has_first = any("first" in v for v in row_vals)
        has_last = any("last" in v for v in row_vals)
        has_id = any(
            "student id" in v or "enrollment" in v or "student code" in v
            for v in row_vals
        )

        if (has_first and has_last) or (has_first and has_id) or (has_last and has_id):
            header_idx = idx
            break

    if header_idx is not None:
        df = raw_df.iloc[header_idx + 1:].reset_index(drop=True).copy()
        df.columns = [
            str(c).strip() if pd.notna(c) else ""
            for c in raw_df.iloc[header_idx]
        ]
    else:
        df = pd.read_excel(path, dtype=str)
        df.columns = [str(c).strip() for c in df.columns]

    first_col = find_column(df, "first", "name") or find_column(df, "first name")
    middle_col = find_column(df, "middle", "name")
    last_col = find_column(df, "last", "name")
    full_name_col = find_column(df, "student", "name") or find_column(df, "name")

    if not (first_col and last_col) and not full_name_col:
        sys.exit(
            f"ERROR: Could not locate Name columns in {path}. "
            f"Columns found: {list(df.columns)}"
        )

    qs1_email_col = (
        find_column(df, "student", "email", "id")
        or find_column(df, "email")
    )

    def safe(row: pd.Series, col: Optional[str]) -> str:
        if col is None:
            return ""
        val = row.get(col, "")
        return "" if pd.isna(val) else str(val).strip()

    full_first_last = []
    tokens_list = []

    for _, row in df.iterrows():
        if first_col and last_col:
            f, m, l = safe(row, first_col), safe(row, middle_col), safe(row, last_col)
            full_str = " ".join(x for x in [f, m, l] if x)
        else:
            full_str = safe(row, full_name_col)

        full_first_last.append(full_str)

        norm_full = normalize_name(full_str)
        tokens_list.append(set(norm_full.split()))

    df["__full_name_fml__"] = full_first_last
    df["__tokens__"] = tokens_list

    if qs1_email_col:
        df["__norm_email__"] = df[qs1_email_col].apply(normalize_email)
    else:
        df["__norm_email__"] = ""

    resolved_cols: Dict[str, Optional[str]] = {}

    for wanted in OUTPUT_QS1_COLUMNS:
        col: Optional[str] = None

        if wanted in df.columns:
            col = wanted
        else:
            keywords = wanted.lower().split()
            col = find_column(df, *keywords)

        resolved_cols[wanted] = col

    return df, resolved_cols


def best_matches_for_name(
    norm_input_name: str,
    qs1: pd.DataFrame
) -> List[Tuple[float, Any, str, str]]:
    if not norm_input_name:
        return []

    input_tokens = set(norm_input_name.split())

    if not input_tokens:
        return []

    exact_candidates = []

    for i, row in qs1.iterrows():
        cand_tokens = row["__tokens__"]

        if cand_tokens and input_tokens.issubset(cand_tokens):
            exact_candidates.append(
                (
                    100.0,
                    i,
                    str(row["__full_name_fml__"]),
                    "Exact",
                )
            )

    if exact_candidates:
        return exact_candidates

    scores = []
    input_token_list = list(input_tokens)

    for i, row in qs1.iterrows():
        cand_tokens = list(row["__tokens__"])

        if not cand_tokens:
            continue

        token_scores = []

        for it in input_token_list:
            best_s = 0.0

            for ct in cand_tokens:
                if it == ct:
                    s = 100.0
                elif len(it) == 1 or len(ct) == 1:
                    s = 90.0 if it[0] == ct[0] else 0.0
                else:
                    s = similarity(it, ct)

                if s > best_s:
                    best_s = s

                    if best_s == 100.0:
                        break

            token_scores.append(best_s)

        avg_score = (
            sum(token_scores) / len(token_scores)
            if token_scores
            else 0.0
        )

        if avg_score >= FUZZY_THRESHOLD:
            scores.append(
                (
                    avg_score,
                    i,
                    str(row["__full_name_fml__"])
                )
            )

    if not scores:
        return []

    scores.sort(key=lambda x: x[0], reverse=True)

    top_score = scores[0][0]

    candidates = [
        s for s in scores
        if top_score - s[0] <= AMBIGUITY_MARGIN
    ]

    return [
        (s, i, name, "Fuzzy")
        for (s, i, name) in candidates
    ]


def main() -> None:
    if not Path(INPUT_CSV).exists():
        sys.exit(f"ERROR: Input CSV not found: {INPUT_CSV}")

    if not Path(QS1_FILE).exists():
        sys.exit(f"ERROR: QS1 file not found: {QS1_FILE}")

    print(
        f"\n[STEP 1/3] Loading input names from: {INPUT_CSV}",
        flush=True
    )

    input_df = load_input_names(INPUT_CSV)
    total_names = len(input_df)

    print(
        f"  -> {total_names} input name(s) loaded.",
        flush=True
    )

    print(
        f"\n[STEP 2/3] Loading master records from: {QS1_FILE}",
        flush=True
    )

    qs1_df, resolved_cols = load_qs1(QS1_FILE)

    print(
        f"  -> {len(qs1_df)} master record(s) loaded.",
        flush=True
    )

    qs1_email_col = resolved_cols.get("STUDENT EMAIL ID")

    if qs1_email_col:
        print(f"  -> QS1 email column: {qs1_email_col}", flush=True)
    else:
        print("  -> QS1 email column not found (email disambiguation disabled).", flush=True)

    print(
        f"\n[STEP 3/3] Matching input names against master records...",
        flush=True
    )

    print("=" * 75, flush=True)

    output_rows = []

    for i, (_, in_row) in enumerate(input_df.iterrows(), start=1):
        input_name = str(in_row["Name"])
        norm_name = str(in_row["__norm_name__"])
        input_email = normalize_email(in_row["Email"])

        progress_prefix = f"[{i}/{total_names}] Match for '{input_name}'"

        matches = best_matches_for_name(norm_name, qs1_df)

        if not matches:
            print(
                f"{progress_prefix} -> [NOT FOUND]",
                flush=True
            )

            row: Dict[str, Any] = {
                "Membership ID": in_row.get("Membership ID", ""),
                "Name": input_name,
                "Email": in_row.get("Email", ""),
                "Matched Name": "",
                "Match Type": "Not Found",
                "Match Score": "",
                "Source File": QS1_FILE,
            }

            for wanted in OUTPUT_QS1_COLUMNS:
                row[wanted] = ""

            output_rows.append(row)
            continue

        if len(matches) > 1:
            email_matches = []

            if input_email and qs1_email_col:
                for score, idx, matched_name, match_type in matches:
                    qs1_email = normalize_email(
                        qs1_df.loc[idx, qs1_email_col]
                    )

                    if qs1_email and qs1_email == input_email:
                        email_matches.append(
                            (
                                score,
                                idx,
                                matched_name,
                                match_type
                            )
                        )

            if len(email_matches) == 1:
                matches = email_matches

                print(
                    f"{progress_prefix} -> [EMAIL MATCH] "
                    f"'{matches[0][2]}' "
                    f"(Email: {in_row['Email']})",
                    flush=True
                )

            elif len(email_matches) > 1:
                matches = email_matches[:1]

                print(
                    f"{progress_prefix} -> [MULTIPLE EMAIL MATCHES] "
                    f"Using first exact email match: "
                    f"'{matches[0][2]}'",
                    flush=True
                )

            else:
                print(
                    f"\n{progress_prefix} -> "
                    f"[DUPLICATE / AMBIGUOUS MATCHES FOUND]",
                    flush=True
                )

                if input_email:
                    print(
                        f"Input Email: {in_row['Email']}",
                        flush=True
                    )

                print(
                    "Candidates:",
                    flush=True
                )

                for candidate_no, (
                    score,
                    idx,
                    matched_name,
                    match_type
                ) in enumerate(matches, start=1):

                    qs1_email = qs1_df.loc[idx, qs1_email_col] if qs1_email_col else ""

                    enrollment = (
                        qs1_df.loc[
                            idx,
                            resolved_cols["ENROLLMENT NO"]
                        ]
                        if resolved_cols.get("ENROLLMENT NO")
                        else ""
                    )

                    student_code = (
                        qs1_df.loc[
                            idx,
                            resolved_cols["STUDENT CODE"]
                        ]
                        if resolved_cols.get("STUDENT CODE")
                        else ""
                    )

                    print(
                        f"  [{candidate_no}] {matched_name} | "
                        f"Email: {qs1_email} | "
                        f"Enrollment: {enrollment} | "
                        f"Student Code: {student_code} | "
                        f"Score: {round(score, 1)}",
                        flush=True
                    )

                try:
                    if not sys.stdin.isatty():
                        print("Non-interactive session: selecting top candidate automatically.", flush=True)
                        matches = [matches[0]]
                    else:
                        while True:
                            choice = input(
                                f"Select the correct student "
                                f"[1-{len(matches)}]: "
                            ).strip()

                            if (
                                choice.isdigit()
                                and 1 <= int(choice) <= len(matches)
                            ):
                                matches = [
                                    matches[int(choice) - 1]
                                ]
                                break

                            print(
                                "Invalid selection. "
                                "Please enter a valid candidate number.",
                                flush=True
                            )
                except (EOFError, KeyboardInterrupt):
                    print("\nNo interactive input available. Defaulting to candidate 1.", flush=True)
                    matches = [matches[0]]

        else:
            score, _, matched_name, m_type = matches[0]

            if m_type == "Exact":
                print(
                    f"{progress_prefix} -> [EXACT MATCH] "
                    f"'{matched_name}'",
                    flush=True
                )
            else:
                print(
                    f"{progress_prefix} -> [FUZZY MATCH] "
                    f"'{matched_name}' "
                    f"(Score: {round(score, 1)})",
                    flush=True
                )

        score, idx, matched_name, match_type = matches[0]

        row = {
            "Membership ID": in_row.get("Membership ID", ""),
            "Name": input_name,
            "Email": in_row.get("Email", ""),
            "Matched Name": matched_name,
            "Match Type": match_type,
            "Match Score": round(score, 1) if isinstance(score, (int, float)) else score,
            "Source File": QS1_FILE,
        }

        for wanted, col in resolved_cols.items():
            row[wanted] = (
                qs1_df.loc[idx, col]
                if col and idx in qs1_df.index
                else ""
            )

        output_rows.append(row)

    print("=" * 75, flush=True)

    print(
        "Saving matches to output file...",
        flush=True
    )

    out_df = pd.DataFrame(output_rows)

    out_df.to_csv(
        OUTPUT_CSV,
        index=False
    )

    exact_count = (
        out_df["Match Type"]
        .str.startswith("Exact")
        .sum()
    )

    fuzzy_count = (
        out_df["Match Type"]
        .str.startswith("Fuzzy")
        .sum()
    )

    email_count = (
        out_df["Match Type"]
        .str.startswith("Email")
        .sum()
    )

    not_found_count = (
        out_df["Match Type"] == "Not Found"
    ).sum()

    print("\n--- Summary ---")
    print(f"Total Input Names:  {total_names}")
    print(f"Exact Matches:      {exact_count}")
    print(f"Email Matches:      {email_count}")
    print(f"Fuzzy Matches:      {fuzzy_count}")
    print(f"Not Found:          {not_found_count}")
    print(
        f"\nDone! Output saved to: {OUTPUT_CSV}\n",
        flush=True
    )


if __name__ == "__main__":
    main()
