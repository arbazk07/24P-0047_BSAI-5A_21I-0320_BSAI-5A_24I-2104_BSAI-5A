"""Render the two Markdown reports as simple, portable two-page PDFs."""

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent


def wrap(text, width=105):
    words = text.split()
    result, line = [], ""
    for word in words:
        if len(line) + len(word) + bool(line) > width:
            result.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        result.append(line)
    return result


def markdown_pages(path, page_count=2):
    source = path.read_text(encoding="utf-8")
    if path.name == "proposal.md" and "## Page 2:" in source:
        first, second = source.split("## Page 2:", 1)
        sections = [first, "## Page 2: " + second]
        result = []
        for section in sections:
            lines = []
            for raw in section.splitlines():
                s = raw.strip()
                if not s or s.startswith("|---"):
                    continue
                if s.startswith("|"):
                    s = "  |  ".join(x.strip() for x in s.strip("|").split("|"))
                s = re.sub(r"[*#`]", "", s)
                lines.extend(wrap(s, 105))
            result.append(lines)
        return result
    lines = []
    for raw in source.splitlines():
        s = raw.strip()
        if not s or s.startswith("|---"):
            continue
        if s.startswith("|"):
            cells = [x.strip() for x in s.strip("|").split("|")]
            s = "  |  ".join(cells)
        s = re.sub(r"[*#`]", "", s)
        lines.extend(wrap(s))
    # Fixed two-page output, with balanced page lengths.
    per_page = (len(lines) + page_count - 1) // page_count
    pages = [lines[i*per_page:(i+1)*per_page] for i in range(page_count)]
    return pages


def make_pdf(source, destination):
    pages = markdown_pages(source)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>"]
    page_ids = []
    for idx, lines in enumerate(pages):
        page_id = 3 + idx * 2
        stream_id = page_id + 1
        page_ids.append(page_id)
        text_ops = ["BT", "/F1 7 Tf", "40 752 Td", "10 TL"]
        for line in lines[:70]:
            safe = line.encode("ascii", "replace").decode("ascii").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            text_ops.append(f"({safe}) Tj T*")
        text_ops.append("ET")
        stream = "\n".join(text_ops).encode("ascii")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 7 0 R >> >> /Contents {stream_id} 0 R >>".encode("ascii"))
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    destination.write_bytes(pdf)


if __name__ == "__main__":
    make_pdf(ROOT / "approach.md", ROOT / "approach.pdf")
    make_pdf(ROOT / "proposal.md", ROOT / "proposal.pdf")

