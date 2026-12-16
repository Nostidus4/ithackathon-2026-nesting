#!/bin/bash
# Rebuild ThuyetMinh_ITHackathon2026_BTC.docx/.pdf (+ .doc) from the BTC template. Requires: node, python3, zip, soffice.
set -e
cd "$(dirname "$0")"
HERE=$PWD; OUTDIR=$(dirname "$HERE")
mkdir -p _work
rm -rf _work/tpl && mkdir _work/tpl && (cd _work/tpl && unzip -q "$OUTDIR/btc_template/ITHackathon-KAS.docx")
../../../.venv/bin/python make_product_fig.py >/dev/null   # composite product figure (needs matplotlib, PIL)
python3 mk.py                      # content_b.js + head.js + tail.js -> all.js
node all.js                        # -> _work/btc_parts.json (B-section XML + image list)
python3 assemble.py                # patch template -> _work/out
rm -f _work/ThuyetMinh_ITHackathon2026_BTC.docx
(cd _work/out && zip -q -X -D -r ../ThuyetMinh_ITHackathon2026_BTC.docx '[Content_Types].xml' _rels docProps word)
# separate LibreOffice profile so a running soffice does not swallow the conversion
soffice -env:UserInstallation=file://$HERE/_work/lo_profile --headless --convert-to pdf --outdir _work _work/ThuyetMinh_ITHackathon2026_BTC.docx >/dev/null 2>&1
cp _work/ThuyetMinh_ITHackathon2026_BTC.docx _work/ThuyetMinh_ITHackathon2026_BTC.pdf "$OUTDIR/"
pdfinfo "$OUTDIR/ThuyetMinh_ITHackathon2026_BTC.pdf" | grep Pages

# Section-B-only variant (for pasting into a document that already has section A)
PARTB=1 python3 assemble.py >/dev/null
rm -f _work/ThuyetMinh_PhanB_de_dan.docx
(cd _work/outB && zip -q -X -D -r ../ThuyetMinh_PhanB_de_dan.docx '[Content_Types].xml' _rels docProps word)
soffice -env:UserInstallation=file://$HERE/_work/lo_profile --headless --convert-to pdf --outdir _work _work/ThuyetMinh_PhanB_de_dan.docx >/dev/null 2>&1
cp _work/ThuyetMinh_PhanB_de_dan.docx _work/ThuyetMinh_PhanB_de_dan.pdf "$OUTDIR/"
pdfinfo "$OUTDIR/ThuyetMinh_PhanB_de_dan.pdf" | grep Pages
