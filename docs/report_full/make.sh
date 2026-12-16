#!/bin/bash
# Build docx -> pdf, then fill the static TOC page numbers (two passes).
cd "$(dirname "$0")"
rm -f _toc_pages.json
nice -n 15 node build.js && nice -n 15 soffice --headless --convert-to pdf BaoCao_KyThuat_KAS-AI.docx >/dev/null 2>&1 && python3 pages.py
nice -n 15 node build.js && nice -n 15 soffice --headless --convert-to pdf BaoCao_KyThuat_KAS-AI.docx >/dev/null 2>&1 && cp _toc_pages.json _toc_prev.json && python3 pages.py && diff -q _toc_pages.json _toc_prev.json && echo "TOC stable"
