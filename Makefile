TEX     := REPORT/2025-annual-report.tex
OUTPUT  := IOIT ACM Annual Report 2025-26.pdf
BUILD_DIR := REPORT/build
VENV    := .venv
PYTHON  := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip

IQAC_TEX    := REPORT/2025/iqac-acm-annual-report.tex
IQAC_OUTPUT := IQAC ACM Annual Report 2025-26.pdf

.PHONY: all build clean setup iqac

# ── IQAC Report build ─────────────────────────────────────
iqac: $(IQAC_TEX)
	@mkdir -p $(BUILD_DIR)
	@echo "Building IQAC Report PDF..."
	@cd REPORT && pdflatex -interaction=nonstopmode -output-directory=build 2025/iqac-acm-annual-report.tex
	@cd REPORT && pdflatex -interaction=nonstopmode -output-directory=build 2025/iqac-acm-annual-report.tex
	@cp REPORT/build/iqac-acm-annual-report.pdf "$(IQAC_OUTPUT)"
	@echo "✓ IQAC PDF built: $(IQAC_OUTPUT)"

all: $(OUTPUT)
build: $(OUTPUT)

# ── Python environment setup ──────────────────────────────
setup: $(VENV)/bin/activate

$(VENV)/bin/activate:
	@echo "Creating virtual environment in .venv ..."
	python3 -m venv $(VENV)
	@echo "Installing Python dependencies..."
	$(PIP) install --upgrade pip
	$(PIP) install pypdf pdfplumber python-docx
	@echo "✓ Setup complete. Activate with: source .venv/bin/activate"

# ── PDF build ─────────────────────────────────────────────
$(OUTPUT): $(TEX)
	@mkdir -p $(BUILD_DIR)/templates $(BUILD_DIR)/sections $(BUILD_DIR)/common $(BUILD_DIR)/2025
	@echo "Building PDF..."
	@cd REPORT && pdflatex -jobname=ar -interaction=nonstopmode -output-directory=build 2025-annual-report.tex
	@cd REPORT && pdflatex -jobname=ar -interaction=nonstopmode -output-directory=build 2025-annual-report.tex
	@cp REPORT/build/ar.pdf "$(OUTPUT)"
	@echo "✓ PDF built: $(OUTPUT)"

# ── Quick syntax check (single pass, no images) ─────────
check:
	@mkdir -p $(BUILD_DIR)
	@echo "Running quick syntax check..."
	@cd REPORT && pdflatex -jobname=ar -interaction=nonstopmode -output-directory=build 2025-annual-report.tex

# ── Cleanup ───────────────────────────────────────────────
clean:
	@rm -rf $(BUILD_DIR)
	@rm -f "$(OUTPUT)"
	@echo "✓ Cleaned build artifacts"

clean-all: clean
	@rm -rf $(VENV)
	@echo "✓ Removed .venv"
