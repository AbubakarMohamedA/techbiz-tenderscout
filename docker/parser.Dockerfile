# The parser container (FR-048, ADR 0052): the only place on the servers where tender documents are
# opened. It holds the code that parses and its programs; no settings, no secrets, no Django.
#   podman build -f docker/parser.Dockerfile -t tenderscout-parser .
# docker/compose.parser.yml runs it. tests/security/test_parser_container.py checks both files.
FROM docker.io/library/python:3.14-slim@sha256:03d49e06b761277805c529646a538515c22d7b1e2240fc62b704b0e027a2ae2e

# What documents/programs.py starts, and fonts for the pages LibreOffice makes.
RUN apt-get update \
  && apt-get install --yes --no-install-recommends \
    libreoffice-writer libreoffice-calc tesseract-ocr tesseract-ocr-eng ghostscript \
    fonts-liberation fonts-dejavu-core \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app/src
COPY requirements-parser.txt /app/requirements-parser.txt
RUN pip install --no-cache-dir --no-deps --require-hashes -r /app/requirements-parser.txt
COPY src/tenderscout/__init__.py tenderscout/__init__.py
COPY src/tenderscout/documents tenderscout/documents
COPY src/tenderscout/parser tenderscout/parser
RUN python -m compileall -q tenderscout

# A new volume at /run/parser gets this owner.
RUN install -d -o 10001 -g 10001 -m 0755 /run/parser
USER 10001:10001
CMD ["python", "-m", "tenderscout.parser.server", "/run/parser/parser.sock"]
