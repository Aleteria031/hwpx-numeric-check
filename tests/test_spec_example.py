"""Run examples/monthly_report_spec.json against a synthetic monthly report.

    python tests/test_spec_example.py                 # build in a temporary folder
    python tests/test_spec_example.py --write OUT_DIR # keep OUT_DIR/monthly-report.hwpx

The README shows the same command this script runs:
    python check_hwpx.py OUT_DIR/monthly-report.hwpx examples/monthly_report_spec.json

Cases: the report as written (exit 0) and the same report with one table count
changed (exit 1, only total-requests fails). Exit code 0 when both behave so.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "examples"))
from demo import document, para, table  # noqa: E402

SPEC = os.path.join(ROOT, "examples", "monthly_report_spec.json")
CLI = os.path.join(ROOT, "check_hwpx.py")


def report(repair="18"):
    rows = [["type", "count", "share"], ["repair", repair, "45.0%"], ["install", "22", "55.0%"]]
    return (para("Nov 40requests of which 30requests (75%) were closed")
            + "<hp:p><hp:run>%s</hp:run></hp:p>" % table(rows)
            + para("all types total 40requests"))


def run(doc):
    r = subprocess.run([sys.executable, CLI, doc, SPEC, "--json"],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        failed = sorted(row["id"] for row in json.loads(r.stdout) if row["rc"] != 0)
    except ValueError:
        failed = None
    return r.returncode, failed, r


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", metavar="OUT_DIR", help="keep monthly-report.hwpx here")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = args.write or tempfile.mkdtemp(prefix="hwpx-numeric-spec-")
    os.makedirs(out, exist_ok=True)
    cases = [("monthly-report", report(), 0, []),
             ("monthly-report-wrong-count", report(repair="19"), 1, ["total-requests"])]
    passed = 0
    for name, body, want, want_failed in cases:
        doc = os.path.join(out, name + ".hwpx")
        document(doc, body)
        code, failed, r = run(doc)
        ok = code == want and failed == want_failed
        passed += ok
        print("%s  %-27s expected exit %d, got %d; failing checks %s" % (
            "PASS" if ok else "FAIL", name, want, code, failed))
        if not ok:
            print("      " + (r.stdout + r.stderr).strip().replace("\n", "\n      "))
    print("RESULT: %s (%d/%d)" % ("PASS" if passed == len(cases) else "FAIL", passed, len(cases)))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
