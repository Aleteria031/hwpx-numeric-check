"""Run the four synthetic PDF regression cases with python tests/test_pdf.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

try:
    try:
        import pymupdf as fitz
    except ImportError:  # PyMuPDF older than 1.24.3 has only the fitz name
        import fitz
except (ImportError, OSError):
    print("PyMuPDF (fitz) is required for the PDF regression tests.", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from demo import build, document

INTRO = "A15peopleofwhich12people(80%)agreed"
TOTAL = "allgroupstotal30people"
ROWS = (("group", "count", "share"), ("A", "12", "40.0%"), ("B", "18", "60.0%"))
FONT = {"fontname": "helv", "fontsize": 12}
CASES = {
    "normal": None,
    "outside-page": ("agree-rate", "clipped", "Text outside PDF page bounds"),
    "crosses-cell": ("share-100", "clipped", "Text crosses PDF cell boundaries"),
    "overlap": ("agree-rate", "overlap", "Overlapping PDF characters"),
}


def width(text):
    return fitz.get_text_length(text, **FONT)


def draw_intro(page, case):
    x, y = 40, 40
    token = INTRO.index("80%")
    if case == "outside-page":
        # Put the right page edge halfway through the zero in 80%.
        x = page.rect.width - width(INTRO[:token + 1]) - width("0") / 2
    if case == "overlap":
        for i, char in enumerate(INTRO):
            page.insert_text((x, y), char, **FONT)
            # Keep the origins in order while overlapping 8 and 0 by 65%.
            x += width(char) * (0.35 if i == token else 1)
    else:
        page.insert_text((x, y), INTRO, **FONT)


def draw_pdf(path, case):
    with fitz.open() as pdf:
        page = pdf.new_page(width=400, height=240)
        draw_intro(page, case)
        for i, row in enumerate(ROWS):
            top = 70 + 36 * i
            page.draw_line((40, top), (340, top))
            divider = 240
            if case == "crosses-cell" and row[0] == "A":
                divider = 250 + width("4") / 2
            for x in (40, 140, divider, 340):
                page.draw_line((x, top), (x, top + 36))
            for x, text in zip((50, 150, 250), row):
                page.insert_text((x, top + 22), text, **FONT)
        bottom = 70 + 36 * len(ROWS)
        page.draw_line((40, bottom), (340, bottom))
        page.insert_text((40, 210), TOTAL, **FONT)
        pdf.save(str(path))


def pdf_args(folder, case):
    return ["--pdf", folder / f"{case}.pdf"]


def check_case(folder, case, expected, ids):
    draw_pdf(folder / f"{case}.pdf", case)
    cmd = [sys.executable, ROOT / "check_hwpx.py", folder / "match.hwpx",
           folder / "spec.json", *pdf_args(folder, case), "--json"]
    run = subprocess.run(cmd, capture_output=True, encoding="utf-8")
    try:
        rows = json.loads(run.stdout)
    except ValueError as exc:
        raise AssertionError(f"exit {run.returncode}, invalid JSON: {exc} {run.stderr}") from exc

    actual_ids = [row["id"] for row in rows]
    if sorted(actual_ids) != sorted(ids):
        raise AssertionError(f"expected check IDs {ids}, got {actual_ids}")

    errors = []
    if expected is None:
        if run.returncode != 0:
            errors.append(f"expected exit 0, got {run.returncode}")
        wanted = {key: (0, "match") for key in ids}
    else:
        if run.returncode < 1:
            errors.append(f"expected exit >= 1, got {run.returncode}")
        key, state, reason = expected
        wanted = {key: (1, state, reason)}

    for row in rows:
        key = row["id"]
        if key in wanted:
            for field, value in zip(("rc", "state", "reason"), wanted[key]):
                if row.get(field) != value:
                    errors.append(f"{key}.{field}: expected {value!r}, got {row.get(field)!r}")
    if errors:
        raise AssertionError("; ".join(errors))
    return run.returncode


def main():
    passed = 0
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        body, spec = build()
        document(folder / "match.hwpx", body)
        (folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        ids = [check["id"] for check in spec["checks"]]
        for case, expected in CASES.items():
            try:
                code = check_case(folder, case, expected, ids)
            except Exception as exc:
                print(f"FAIL  {case}  {' '.join(str(exc).split())}")
            else:
                print(f"PASS  {case}  CLI exit {code}")
                passed += 1
    ok = passed == len(CASES)
    print(f"RESULT: {'PASS' if ok else 'FAIL'} ({passed}/{len(CASES)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
