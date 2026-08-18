"""
format_report.py
----------------
Converts matched enrollment CSV data into the exact table layout:
Columns: Sr. No. | Enrollment no. | Name of student | Department | Class

HOW TO USE
----------
1. Ensure `.sisyphus/matched_enrollments_output.csv` exists.
2. Run: python format_report.py
3. Output saved to: .sisyphus/final_student_table.csv
"""

import re
from pathlib import Path
import pandas as pd

# ----------------------------- CONFIG ---------------------------------- #

INPUT_MATCHED_CSV = ".sisyphus/matched_enrollments_output.csv"
OUTPUT_CSV = ".sisyphus/final_student_table.csv"

# ------------------------------------------------------------------------ #


def clean_student_name(name: str) -> str:
    """Formats student name into clean Title Case (e.g. 'Devdatt Sonkusare')."""
    if pd.isna(name) or not str(name).strip():
        return ""
    name_str = str(name).strip()
    return " ".join(word.capitalize() for word in name_str.split())


def extract_enrollment_no(row: pd.Series) -> str:
    """
    Extracts the Enrollment No.
    Falls back to STUDENT CODE (e.g., XI-23146) or STUDENT ID if Enrollment No is blank.
    """
    student_code = str(row.get("STUDENT CODE", "")).strip()
    if student_code and student_code.lower() != "nan":
        return student_code

    student_id = str(row.get("STUDENT ID", "")).strip()
    if student_id and student_id.lower() != "nan":
        return student_id

    return ""


def derive_department(branch_desc: str) -> str:
    """Maps full branch description to standard department abbreviations."""
    if pd.isna(branch_desc) or not str(branch_desc).strip():
        return ""

    desc = str(branch_desc).lower()

    if "artificial intelligence" in desc or "ai&ds" in desc or "ai & ds" in desc:
        return "AI&DS"
    elif "computer" in desc or "cs" in desc:
        return "CS"
    elif "information tech" in desc or "it" in desc:
        return "IT"
    elif "electrical" in desc:
        return "Electrical"
    elif "electronics" in desc or "entc" in desc or "telecommunication" in desc:
        return "ENTC"
    elif "instrumentation" in desc:
        return "Instrumentation"
    elif "mechanical" in desc or "mech" in desc:
        return "Mechanical"
    elif "civil" in desc:
        return "Civil"

    return str(branch_desc).strip()


def derive_class(row: pd.Series) -> str:
    """
    Determines academic class (BTech, T.Y., S.Y., F.Y.) based on Admission Year
    or Student Code digits (e.g., '-22' -> BTech, '-23' -> T.Y., '-24' -> S.Y., '-25' -> F.Y.).
    """
    year_str = str(row.get("ADMISSION YEAR", "")).strip()
    code_str = str(row.get("STUDENT CODE", "")).strip()

    extracted_year = None

    # Check Admission Year (e.g. 2024-2025)
    match_year = re.search(r"20(2[0-9])", year_str)
    if match_year:
        extracted_year = int(match_year.group(1))  # e.g., 22, 23, 24, 25

    # Fallback to Student Code (e.g. CI-24080, XI-23146)
    if extracted_year is None and code_str:
        match_code = re.search(r"-([0-9]{2})", code_str)
        if match_code:
            extracted_year = int(match_code.group(1))

    if extracted_year is not None:
        if extracted_year <= 22:
            return "BTech"
        elif extracted_year == 23:
            return "T.Y."
        elif extracted_year == 24:
            return "S.Y."
        elif extracted_year == 25:
            return "F.Y."

    return ""


def main() -> None:
    if not Path(INPUT_MATCHED_CSV).exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_MATCHED_CSV}")

    df = pd.read_csv(INPUT_MATCHED_CSV, dtype=str)

    output_rows = []

    for idx, row in df.iterrows():
        # Prefer Matched Name if available; fallback to Input Name
        matched_name = row.get("Matched Name", "")
        input_name = row.get("Input Name", "")
        chosen_name = matched_name if pd.notna(matched_name) and str(matched_name).strip() else input_name

        clean_name = clean_student_name(chosen_name)
        enrollment_no = extract_enrollment_no(row)
        dept = derive_department(row.get("BRANCH DESCRIPTION", ""))
        cls = derive_class(row)

        output_rows.append({
            "Sr. No.": f"{idx + 1}.",
            "Enrollment no.": enrollment_no,
            "Name of student": clean_name,
            "Department": dept,
            "Class": cls,
        })

    out_df = pd.DataFrame(output_rows)
    out_df.to_csv(OUTPUT_CSV, index=False)

    print(f"Successfully formatted {len(out_df)} student record(s)!")
    print(f"Final output written to: {OUTPUT_CSV}\n")
    print(out_df.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
