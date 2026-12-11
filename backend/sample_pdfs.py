def build_simple_pdf(title: str, subject: str, semester: str, unit: int, body_lines: list[str]) -> bytes:
    """Generate a valid, readable single-page PDF in pure Python for sample notes."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    lines = [
        f"NoteNest Academic Study Notes (Sample)",
        f"Title: {title}",
        f"Subject: {subject} | {semester} | Unit {unit}",
        "-" * 64,
        *body_lines,
    ]

    content_ops = ["BT", "/F1 14 Tf", "50 760 Td", f"({esc(lines[0])}) Tj", "/F1 11 Tf"]
    y_step = -20
    for idx, line in enumerate(lines[1:], start=1):
        step = -24 if idx == 1 else y_step
        content_ops.append(f"0 {step} Td")
        content_ops.append(f"({esc(line[:92])}) Tj")
    content_ops.append("ET")
    stream_data = "\n".join(content_ops).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
        + stream_data
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(buf)
