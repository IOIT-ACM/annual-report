# Skill: IOIT ACM Institutional Reporting

This skill provides the domain expertise required to maintain the AISSMS IOIT ACM Student Chapter's academic records, ensuring all reports meet the professional standards of ACM India.

## 📁 Project Architecture
- **Root Directory**: Contains `Makefile` for environment setup and PDF building.
- **`REPORT/common/`**: Contains `preamble.tex` (packages) and `event-macros.tex` (custom Logic).
- **`REPORT/2025/events/`**: The storage for all individual event reports.
- **`REPORT/templates/`**: Base `.tex` files for new reports.

## 🖋 Writing Style & Tone
- **Voice**: Professional, formal, and objective (Third Person).
- **Abstracts**: Must be informative, covering the *Who, What, Where, and Why*.
- **Outcomes**: Focus on "Knowledge Gained" and "Skills Developed."
- **Formatting**: Use `itemize` for lists and `tabularx` for data tables to ensure proper text wrapping.

## 📋 Event Type Logic

| Event Type | Required Sections | Formatting Note |
| :--- | :--- | :--- |
| **Workshop** | Resource Person Details | Include email and specific expertise. |
| **Competition** | Winner List | Table with 1st, 2nd, and 3rd place. |
| **Seminar** | Resource Person | Focus on insights and Q&A session. |
| **Social/Visit** | Collaboration | Specify the NGO/Partner (e.g., Bal Kalyan Sanstha). |

## 🛠 Tooling Integration

### `readdoc.py`
Used for parsing legacy `.doc`, modern `.docx`, and `.pdf` files.
- **Default Action**: Convert to text to analyze the abstract and participant counts.
- **Metadata Action**: Extract specific "Resource Person" contact details often found in headers/footers.

### `Makefile`
- `make setup`: Initializes the `.venv` with `pypdf`, `pdfplumber`, and `python-docx`.
- `make build`: Compiles the full annual report PDF.
- `make check`: Performs a quick syntax pass (no images) to catch LaTeX errors.

## ⚠️ Critical Constraints
1. **Macro Usage**: Do not use `\section` for the title. Use `\makecustomtitle` and `\makeconditionalfrontmatter`.
2. **Image Placeholders**: If no images are found in the event folder, use the `\includegraphics` wrapper which is configured in `preamble.tex` to show an "Image not available" box rather than crashing the build.
3. **Date Formatting**: Ensure all dates are consistent (DD/MM/YYYY).
