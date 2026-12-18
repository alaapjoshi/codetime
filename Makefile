PYTHON ?= python3
NAME := codetime
VERSION := 1.0.0

.PHONY: install run test lint

install:
	mkdir -p $(HOME)/.local/bin
	cp codetime $(HOME)/.local/bin/codetime
	chmod +x $(HOME)/.local/bin/codetime

run:
	$(PYTHON) codetime --help

test:
	$(PYTHON) -m unittest discover -s tests -v

lint:
	$(PYTHON) -m compileall -q src tests codetime
