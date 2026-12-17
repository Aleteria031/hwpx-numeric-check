"""Build synthetic HWPX files and run check_hwpx.py on each.

Every document is generated here with the standard library: no real file is
used. Each case states the exit code check_hwpx.py must return.

    python examples/demo.py                  # run all cases
    python examples/demo.py --write OUT_DIR  # also keep the files and specs

Exit code: 0 every case behaved as expected, 1 otherwise.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, os.pardir, "check_hwpx.py")
NS = ('xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
      'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section"')


def para(text):
    return "<hp:p><hp:run><hp:t>%s</hp:t></hp:run></hp:p>" % text


def cell(r, c, inner):
    return ('<hp:tc><hp:subList>%s</hp:subList><hp:cellAddr colAddr="%d" rowAddr="%d"/>'
            '<hp:cellSpan colSpan="1" rowSpan="1"/></hp:tc>' % (inner, c, r))


def table(rows, nested_at=None):
    """rows: list of lists of cell text. nested_at: (r, c) cell that also holds a 2x2 table."""
    trs = []
    for r, row in enumerate(rows):
        tcs = []
        for c, text in enumerate(row):
            inner = para(text)
            if nested_at == (r, c):
                inner += "<hp:p><hp:run>%s</hp:run></hp:p>" % table([["n1", "n2"], ["n3", "n4"]])
            tcs.append(cell(r, c, inner))
        trs.append("<hp:tr>%s</hp:tr>" % "".join(tcs))
    return '<hp:tbl rowCnt="%d" colCnt="%d">%s</hp:tbl>' % (len(rows), len(rows[0]), "".join(trs))


def document(path, body):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/hwp+zip")
        z.writestr("Contents/section0.xml", "<hs:sec %s>%s</hs:sec>" % (NS, body))


def build(share_a="40.0%", share_b="60.0%", percent="80%", nested=False):
    rows = [["group", "count", "share"], ["A", "12", share_a], ["B", "18", share_b]]
    body = (para("A 15people of which 12people (%s) agreed" % percent)
            + "<hp:p><hp:run>%s</hp:run></hp:p>" % table(rows, (0, 0) if nested else None)
            + para("all groups total 30people"))
    spec = {
        "blocks": {"intro": 1, "tbl": 2, "total": 3},
        "facts": {
            "agreed": {"group": "A", "value": "12", "unit": "people"},
            "asked": {"group": "A", "value": "15", "unit": "people"},
            "count_a": {"group": "all", "value": "12", "unit": "people"},
            "count_b": {"group": "all", "value": "18", "unit": "people"},
            "share_a": {"group": "all", "value": share_a.rstrip("%"), "unit": "%"},
            "share_b": {"group": "all", "value": share_b.rstrip("%"), "unit": "%"},
        },
        "checks": [
            {"id": "agree-rate", "op": "percent", "group": "A", "unit": "%",
             "inputs": [{"block": "intro", "key": "agreed", "prefix": "which"},
                        {"block": "intro", "key": "asked", "prefix": "A", "suffix": "of"}],
             "target": {"block": "intro"}},
            {"id": "total-count", "op": "sum", "group": "all", "unit": "people",
             "inputs": [{"block": "tbl", "row": 2, "col": 2, "key": "count_a", "label": "A",
                         "implicit_unit": "people"},
                        {"block": "tbl", "row": 3, "col": 2, "key": "count_b", "label": "B",
                         "implicit_unit": "people"}],
             "target": {"block": "total"}},
            {"id": "share-100", "op": "total100", "group": "all", "unit": "%", "places": 1,
             "inputs": [{"block": "tbl", "row": 2, "col": 3, "key": "share_a", "label": "A"},
                        {"block": "tbl", "row": 3, "col": 3, "key": "share_b", "label": "B"}]},
        ],
    }
    return body, spec


# name, document changes, expected exit code, checks that must fail (and only those)
CASES = [
    ("match", {}, 0, set()),
    ("wrong-percent", {"percent": "75%"}, 1, {"agree-rate"}),
    ("shares-not-100", {"share_b": "50.0%"}, 1, {"share-100"}),
    ("nested-table", {"nested": True}, 0, set()),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", metavar="OUT_DIR", help="keep the generated files and specs here")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = args.write or tempfile.mkdtemp(prefix="hwpx-numeric-demo-")
    os.makedirs(out, exist_ok=True)
    passed = 0
    for name, kw, want, want_failed in CASES:
        body, spec = build(**kw)
        doc, sp = os.path.join(out, name + ".hwpx"), os.path.join(out, name + "_spec.json")
        document(doc, body)
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
        run = subprocess.run([sys.executable, CLI, doc, sp, "--json"], capture_output=True,
                             text=True, encoding="utf-8")
        try:
            failed = {r["id"] for r in json.loads(run.stdout) if r["rc"] != 0}
        except ValueError:
            failed = None
        ok = run.returncode == want and failed == want_failed
        passed += ok
        print("%s  %-15s expected exit %d, got %d; failing checks %s" % (
            "PASS" if ok else "FAIL", name, want, run.returncode,
            sorted(failed) if failed is not None else "unreadable"))
        if not ok:
            print("      " + (run.stdout + run.stderr).strip().replace("\n", "\n      "))
    print("RESULT: %s (%d/%d)" % ("PASS" if passed == len(CASES) else "FAIL", passed, len(CASES)))
    if args.write:
        print("files kept in %s" % out)
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
