"""Check the numbers written in an HWPX document against their source values.

Usage:
    python check_hwpx.py DOCUMENT.hwpx SPEC.json [--pdf RENDERED.pdf] [--json]

Exit codes: 0 every check matched, 1 at least one mismatch, 2 a check needs
review (ambiguous location, missing value, unit conflict) or the input is invalid.
"""
import argparse
import json
import sys

import hwpx_numeric


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("document", help="HWPX file to check")
    ap.add_argument("spec", help="JSON spec with blocks, facts and checks")
    ap.add_argument("--pdf", help="rendered PDF; also checks clipping and overlap (needs PyMuPDF)")
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.pdf:
        try:
            try:
                import pymupdf as fitz
            except ImportError:  # PyMuPDF older than 1.24.3 has only the fitz name
                import fitz
            fitz.open(args.pdf).close()
        except Exception as exc:  # missing PyMuPDF, or a file it cannot open
            print("error: cannot read PDF %s: %s" % (args.pdf, exc), file=sys.stderr)
            return 2
    try:
        with open(args.spec, encoding="utf-8") as f:
            spec = json.load(f)
        rows = hwpx_numeric.verify_document(spec, args.document, pdf=args.pdf)
    except (OSError, ValueError, KeyError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
    else:
        for r in rows:
            extra = " (%s)" % r["reason"] if r.get("reason") else ""
            print("%-12s rc=%d %s%s" % (r["id"], r["rc"], r["state"], extra))
    return max(r["rc"] for r in rows)


if __name__ == "__main__":
    sys.exit(main())
