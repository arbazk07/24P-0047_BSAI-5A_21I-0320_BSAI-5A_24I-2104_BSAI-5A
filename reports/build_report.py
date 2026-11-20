"""Build reports/report.pdf from reports/report.md.

The Markdown subset used by report.md (headings, paragraphs, lists, pipe
tables, code blocks, images, **bold**, `code`) is converted to HTML here and
printed to PDF with a locally installed Chromium-based browser in headless
mode (Microsoft Edge or Google Chrome). Figures (``![caption](path)``) and
tables (a ``Table: caption`` line before the table) are numbered
automatically. ``<!-- pagebreak -->`` starts a new page.

    python reports/build_report.py
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "msedge", "google-chrome", "chromium", "chromium-browser",
]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; line-height: 1.42; color: #111; }
h1 { font-size: 19pt; margin: 0 0 6pt; }
h2 { font-size: 14pt; margin: 16pt 0 5pt; border-bottom: 1px solid #ccc; padding-bottom: 2pt; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 11pt 0 3pt; break-after: avoid; }
p { margin: 4pt 0 6pt; text-align: justify; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 10pt; font-size: 8.6pt; break-inside: auto; }
th, td { border: 1px solid #bbb; padding: 2.5pt 4pt; vertical-align: top; text-align: left; }
th { background: #f1f5f9; }
tr { break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f3f4f6; padding: 0 2px; }
pre { font-family: Consolas, monospace; font-size: 8.4pt; background: #f8fafc; border: 1px solid #e2e8f0; padding: 6pt; white-space: pre-wrap; break-inside: avoid; }
figure { margin: 8pt 0 12pt; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 105mm; }
figure.half { display: inline-block; width: 49%; vertical-align: top; margin: 4pt 0 8pt; }
figure.half img { max-height: 70mm; }
li::marker { font-family: Arial, sans-serif; }
figcaption, .tcap { font-size: 9pt; color: #333; margin-top: 3pt; }
.tcap { font-weight: bold; margin: 8pt 0 2pt; break-after: avoid; }
.title { text-align: center; padding-top: 55mm; }
.title h1 { font-size: 26pt; }
.title .sub { font-size: 14pt; color: #333; margin-bottom: 26pt; }
.title table { width: 70%; margin: 18pt auto; font-size: 11pt; }
.pb { break-after: page; }
ul, ol { margin: 3pt 0 6pt 18pt; padding: 0; }
li { margin: 1.5pt 0; }
"""


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?!\w)", r"<i>\1</i>", text)
    return text


def convert(markdown):
    lines = markdown.splitlines()
    out, i, figure, table_no, pending_caption = [], 0, 0, 0, None
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped == "<!-- pagebreak -->":
            out.append('<div class="pb"></div>'); i += 1; continue
        if stripped.startswith("<") and not stripped.startswith("<!--"):
            block = []
            while i < len(lines) and lines[i].strip():
                block.append(lines[i]); i += 1
            out.append("\n".join(block)); continue
        if stripped.startswith("```"):
            i += 1; block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i]); i += 1
            i += 1
            out.append("<pre>" + html.escape("\n".join(block)) + "</pre>"); continue
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            out.append(f"<h{level}>{inline(stripped[level:].strip())}</h{level}>"); i += 1; continue
        image = re.match(r"!\[(.*)\]\(([^)]+)\)(\{half\})?$", stripped)
        if image:
            figure += 1
            css = ' class="half"' if image.group(3) else ""
            out.append(f'<figure{css}><img src="{image.group(2)}"><figcaption><b>Figure {figure}.</b> {inline(image.group(1))}</figcaption></figure>')
            i += 1; continue
        if stripped.startswith("Table:"):
            table_no += 1
            pending_caption = f'<div class="tcap">Table {table_no}. {inline(stripped[6:].strip())}</div>'
            i += 1; continue
        if stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([cell.strip() for cell in lines[i].strip().strip("|").split("|")]); i += 1
            body = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
            html_rows = ["<tr>" + "".join(f"<th>{inline(c)}</th>" for c in body[0]) + "</tr>"]
            html_rows += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body[1:]]
            out.append((pending_caption or "") + "<table>" + "".join(html_rows) + "</table>")
            pending_caption = None; continue
        if re.match(r"^(\- |\* |\d+\. )", stripped):
            ordered = bool(re.match(r"^\d+\. ", stripped))
            items = []
            while i < len(lines) and re.match(r"^(\- |\* |\d+\. )", lines[i].strip()):
                items.append(re.sub(r"^(\- |\* |\d+\. )", "", lines[i].strip())); i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^(\- |\* |\d+\. )", lines[i].strip()):
                    items[-1] += " " + lines[i].strip(); i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + f"</{tag}>"); continue
        if not stripped:
            i += 1; continue
        paragraph = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||```|!\[|Table:|<|\- |\* |\d+\. )", lines[i].strip()):
            paragraph.append(lines[i].strip()); i += 1
        out.append(f"<p>{inline(' '.join(paragraph))}</p>")
    return "\n".join(out)


def browser():
    for candidate in BROWSERS:
        if Path(candidate).is_file() or shutil.which(candidate):
            return candidate
    raise SystemExit("No Chromium-based browser found to print the PDF")


def run_browser(args, target, timeout=600):
    """Run the headless browser and wait for ``target`` to be written.

    On Windows msedge.exe can hand the job to another process and return at
    once, so the call waits until the output file exists and stops growing."""
    import time
    target = Path(target)
    if target.exists():
        target.unlink()
    subprocess.run([browser(), "--headless", "--disable-gpu", f"--user-data-dir={HERE / '_edge_profile'}", *args],
                   check=True, capture_output=True, timeout=timeout)
    deadline, last = time.time() + timeout, -1
    while time.time() < deadline:
        if target.exists():
            size = target.stat().st_size
            if size > 0 and size == last:
                return target
            last = size
        time.sleep(1)
    raise SystemExit(f"The browser did not write {target}")


def build(source=HERE / "report.md", target=HERE.parent / "report.pdf"):
    body = convert(source.read_text(encoding="utf-8"))
    page = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>LIFELINE final report</title><style>{CSS}</style></head><body>{body}</body></html>"
    html_path = HERE / "report.html"
    html_path.write_text(page, encoding="utf-8")
    return run_browser(["--no-pdf-header-footer", "--allow-file-access-from-files", f"--print-to-pdf={target}", html_path.as_uri()], target)


if __name__ == "__main__":
    print(build(*(Path(arg) for arg in sys.argv[1:3])))
