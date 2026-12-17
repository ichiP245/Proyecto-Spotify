"""Arma index.html (un solo archivo, sin dependencias) a partir de src/index.src.html.

Reemplaza cada <script src="vendor/..."></script> por el contenido del archivo.
Uso: python docs/build.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).parent
SRC = ROOT / "src" / "index.src.html"
OUT = ROOT / "index.html"


def inline(match: re.Match) -> str:
    js = (SRC.parent / match.group(1)).read_text(encoding="utf-8")
    return "<script>" + js.replace("</script>", "<\\/script>") + "</script>"


html = SRC.read_text(encoding="utf-8")
html = re.sub(r'<script src="(vendor/[^"]+)"></script>', inline, html)
OUT.write_text(html, encoding="utf-8", newline="\n")
print(f"index.html generado: {OUT.stat().st_size / 1e6:.2f} MB")
