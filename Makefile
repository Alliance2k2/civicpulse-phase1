PYTHON ?= python
INPUT_DIR ?= data/raw
OUTPUT_DIR ?= data
ARGS ?=

.PHONY: install ingest validate warehouse dashboard test rebuild demo demo-dashboard

install:
	"$(PYTHON)" -m pipeline install $(ARGS)

ingest:
	"$(PYTHON)" -m pipeline ingest --input-dir "$(INPUT_DIR)" --output-dir "$(OUTPUT_DIR)" $(ARGS)

validate:
	"$(PYTHON)" -m pipeline validate --output-dir "$(OUTPUT_DIR)" $(ARGS)

warehouse:
	"$(PYTHON)" -m pipeline warehouse --input-dir "$(INPUT_DIR)" --output-dir "$(OUTPUT_DIR)" $(ARGS)

dashboard:
	"$(PYTHON)" -m pipeline dashboard $(ARGS)

test:
	"$(PYTHON)" -m pipeline test $(ARGS)

rebuild:
	"$(PYTHON)" -m pipeline rebuild --input-dir "$(INPUT_DIR)" --output-dir "$(OUTPUT_DIR)" $(ARGS)

demo:
	"$(PYTHON)" -m pipeline demo --output-dir "$(OUTPUT_DIR)/demo" $(ARGS)

demo-dashboard:
	"$(PYTHON)" -m pipeline demo-dashboard $(ARGS)
