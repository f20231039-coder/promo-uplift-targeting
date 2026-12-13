"""Render a Markdown report to PDF with mistune + headless Edge (both free, already on Windows)."""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mistune

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CSS = """body{font-family:Segoe UI,Arial,sans-serif;font-size:10.5pt;line-height:1.35;margin:0}
h1{font-size:16pt;color:#1b9e9e;margin:0 0 6px}h2{font-size:12pt;margin:12px 0 4px}
table{border-collapse:collapse;margin:4px 0}td,th{border:1px solid #ccc;padding:2px 8px}
p,li{margin:3px 0}code{font-size:9.5pt}@page{size:A4;margin:14mm}"""

src = Path(sys.argv[1]).resolve()
html = src.with_suffix(".html")
html.write_text(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
                f"{mistune.create_markdown(plugins=['table'])(src.read_text(encoding='utf-8'))}</body></html>", encoding="utf-8")
pdf = src.with_suffix(".pdf")
pdf.unlink(missing_ok=True)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:  # own profile, so a running Edge window can't swallow the job
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                    f"--print-to-pdf={pdf}", html.as_uri()], check=True, capture_output=True, timeout=120)
    for _ in range(60):
        if pdf.exists() and pdf.stat().st_size > 0:
            break
        time.sleep(0.5)
html.unlink()
if not pdf.exists():
    sys.exit("PDF was not produced")
print(pdf)
