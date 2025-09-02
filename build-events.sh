#!/bin/bash

# Interactive script to build PDF files for individual events

EVENTS_DIR="REPORT/2025/events"
ROOT_DIR="$(pwd)"
BUILD_DIR="$ROOT_DIR/build/2025/events"

# Ensure build directory exists
mkdir -p "$BUILD_DIR"

# Find all event directories
find_event_dirs() {
    find "$EVENTS_DIR" -mindepth 1 -maxdepth 1 -type d | sort
}

# Filter directories to only those containing an index.tex file
event_dirs=()
while IFS= read -r dir; do
    if [ -f "$dir/index.tex" ]; then
        event_dirs+=("$dir")
    fi
done < <(find_event_dirs 2>/dev/null)

if [ ${#event_dirs[@]} -eq 0 ]; then
    echo "No event directories with an 'index.tex' file found in $EVENTS_DIR"
    exit 1
fi

build_pdf() {
    local event_dir="$1"
    local event_name=$(basename "$event_dir")
    local tex_file="2025/events/$event_name/index.tex"
    local pdf_file="$BUILD_DIR/${event_name}.pdf"

    echo "Building event: $event_name..."

    # Remove old PDF to accurately check if the new build succeeds
    rm -f "$pdf_file"

    # Run pdflatex from the REPORT directory so relative paths (like common/preamble.tex) work.
    (cd REPORT && \
     pdflatex -halt-on-error -interaction=batchmode -jobname="$event_name" -output-directory="$BUILD_DIR" "$tex_file" > /dev/null 2>&1 && \
     pdflatex -halt-on-error -interaction=batchmode -jobname="$event_name" -output-directory="$BUILD_DIR" "$tex_file" > /dev/null 2>&1)

    if [ -f "$pdf_file" ]; then
        echo "  ✓ Built: build/2025/events/${event_name}.pdf"

        # Cleanup ALL auxiliary files on success
        rm -f "$BUILD_DIR/${event_name}.aux" "$BUILD_DIR/${event_name}.log" \
              "$BUILD_DIR/${event_name}.out" "$BUILD_DIR/${event_name}.toc" \
              "$BUILD_DIR/${event_name}.lof" "$BUILD_DIR/${event_name}.lot"
        return 0
    else
        echo "  ✗ Failed: $event_name (Check build/2025/events/${event_name}.log for details)"

        # Cleanup auxiliary files on failure, but KEEP the .log file for debugging
        rm -f "$BUILD_DIR/${event_name}.aux" "$BUILD_DIR/${event_name}.out" \
              "$BUILD_DIR/${event_name}.toc" "$BUILD_DIR/${event_name}.lof" \
              "$BUILD_DIR/${event_name}.lot"
        return 1
    fi
}

# Identify failed events (no PDF but log exists)
get_failed_indices() {
    local failed=()
    for i in "${!event_dirs[@]}"; do
        event_name=$(basename "${event_dirs[$i]}")
        pdf_file="$BUILD_DIR/${event_name}.pdf"
        log_file="$BUILD_DIR/${event_name}.log"
        if [ ! -f "$pdf_file" ] && [ -f "$log_file" ]; then
            failed+=($((i+1)))
        fi
    done
    echo "${failed[@]}"
}

echo "=============================================="
echo "  Event PDF Builder - IOIT ACM Annual Report"
echo "=============================================="
echo ""
echo "Found ${#event_dirs[@]} events:"
echo ""

for i in "${!event_dirs[@]}"; do
    event_name=$(basename "${event_dirs[$i]}")
    printf "  [%d] %s\n" $((i+1)) "$event_name"
done

echo ""
echo "Enter numbers (comma-separated or space-separated) to select events,"
echo "or 'all' to build all, 'failed' to build only failed reports, or 'q' to quit:"
read -p "> " selection

if [[ "$selection" =~ ^[qQ]$ ]]; then
    echo "Cancelled."
    exit 0
fi

if [[ "$selection" =~ ^[aA][lL][lL]$ ]]; then
    selected_indices=$(seq 1 ${#event_dirs[@]})
elif [[ "$selection" =~ ^[fF][aA][iI][lL][eE][dD]$ ]]; then
    selected_indices=$(get_failed_indices)
else
    selected_indices=$(echo "$selection" | tr ', ' '\n' | sort -n | uniq)
fi

echo ""
echo "Building selected PDFs..."
echo "-------------------------"

success=0
failed=0

for idx in $selected_indices; do
    if [[ "$idx" =~ ^[0-9]+$ ]] && [ "$idx" -ge 1 ] && [ "$idx" -le ${#event_dirs[@]} ]; then
        dir="${event_dirs[$((idx-1))]}"
        if build_pdf "$dir"; then
            ((success++))
        else
            ((failed++))
        fi
    elif [ -n "$idx" ]; then
        echo "Invalid selection: $idx"
    fi
done

echo ""
echo "-------------------------"
echo "Done! Built: $success, Failed: $failed"
echo "PDFs are saved in: build/2025/events/"
