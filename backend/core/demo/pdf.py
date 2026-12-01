"""A tiny PDF writer for the demo documents: Helvetica text with word wrap and headings.

Good enough for real, text-selectable PDFs that `pypdf` extracts page by page; not a general
PDF library. Text must be Latin-1 (the demo content is English).
"""

import textwrap

PAGE_WIDTH, PAGE_HEIGHT = 612, 792  # US Letter, points
MARGIN = 72
BODY_SIZE, HEADING_SIZE = 11, 15
LEADING = 1.45
WRAP_CHARS = 88


def _escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(text):
    """Content stream for one page: the first paragraph is a heading, the rest is wrapped body text."""
    ops = []
    y = PAGE_HEIGHT - MARGIN
    for i, paragraph in enumerate(p for p in text.split("\n\n") if p.strip()):
        heading = i == 0 or (len(paragraph) < 40 and "." not in paragraph)
        size = HEADING_SIZE if heading else BODY_SIZE
        font = "/F2" if heading else "/F1"
        lines = textwrap.wrap(" ".join(paragraph.split()), WRAP_CHARS) or [""]
        for line in lines:
            ops.append(f"BT {font} {size} Tf {MARGIN} {y:.1f} Td ({_escape(line)}) Tj ET")
            y -= size * LEADING
        y -= size * 0.8  # paragraph spacing
    return "\n".join(ops).encode("latin-1")


def render_pdf(pages, title="Document"):
    """Return the bytes of a PDF with one page per item in `pages`."""
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        5: b"<< /Title (%s) /Producer (Knowledge Hub demo) >>" % _escape(title).encode("latin-1"),
    }
    kids = []
    next_id = 6
    for text in pages:
        page_id, content_id = next_id, next_id + 1
        next_id += 2
        stream = _page_stream(text)
        objects[content_id] = b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream)
        objects[page_id] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
            b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>"
            % (PAGE_WIDTH, PAGE_HEIGHT, content_id)
        )
        kids.append(b"%d 0 R" % page_id)
    objects[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))

    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for obj_id in sorted(objects):
        offsets[obj_id] = len(out)
        out += b"%d 0 obj\n%s\nendobj\n" % (obj_id, objects[obj_id])
    xref_at = len(out)
    size = max(objects) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for obj_id in range(1, size):
        out += b"%010d 00000 n \n" % offsets[obj_id]
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, xref_at)
    return bytes(out)
