"""Numeric verification for synthetic tests. Spec positions are 1-based, and only XML addresses are 0-based."""
import re
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_HALF_EVEN, localcontext
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NUMBER = re.compile(r"(?<![\d.+\-−])(?<!\d,)([+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?!\d)")
ROUND = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}


class Issue(Exception):
    def __init__(self, rc, state, reason):
        self.rc, self.state, self.reason = rc, state, reason


def require(condition, reason, rc=2, state="needs review"):
    if not condition:
        raise Issue(rc, state, reason)


def compact(s):
    return "".join(s.replace("\u200b", "").split())


def content(node):
    return compact("".join(s for t in node.iterfind(".//{*}t") for s in t.itertext()))


def grid(table, rows):
    nr, nc = len(rows), len(rows[0])
    require((int(table.get("rowCnt")), int(table.get("colCnt"))) == (nr, nc), "Table dimensions do not match")
    origins, occupied = {}, set()
    for i, tr in enumerate(table.findall("{*}tr"), 1):
        for tc in tr.findall("{*}tc"):
            a, s = tc.find("{*}cellAddr"), tc.find("{*}cellSpan")
            r, c = (int(a.get(k+"Addr"))+1 for k in ("row", "col"))
            h, w = (int(s.get(k+"Span")) for k in ("row", "col"))
            require(r == i and 1 <= c <= nc and 1 <= h <= nr-r+1 and 1 <= w <= nc-c+1,
                    f"Invalid cell range at {r},{c}", 1, "input error")
            for x in range(r, r+h):
                for y in range(c, c+w):
                    require((x, y) not in occupied, f"Overlapping cells at {x},{y}", 1, "input error")
                    occupied.add((x, y))
            origins[r, c] = (content(tc), [h, w])
    require(len(occupied) == nr*nc, "Missing cells")
    return origins


def pdf_lines(path):
    try:
        import pymupdf as fitz
    except ImportError:  # PyMuPDF older than 1.24.3 has only the fitz name
        import fitz
    lines = []
    with fitz.open(path) as doc:
        for page in doc:
            bands = {}
            rules = [tuple(d["rect"]) for d in page.get_drawings()
                     if d["rect"].height == 0 or d["rect"].width == 0]
            for block in page.get_text("rawdict", clip=fitz.INFINITE_RECT())["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        for ch in span["chars"]:
                            if compact(ch["c"]):
                                y = ch["origin"][1]
                                key = next((k for k in bands if abs(k-y) < 2), y)
                                bands.setdefault(key, []).append((ch["c"], ch["bbox"]))
            for band in bands.values():
                band.sort(key=lambda v: v[1][0])
                lines.append((page.number+1, tuple(page.rect), "".join(c for c, _ in band), band, rules))
    return lines


def locate(lines, context, start, end, row):
    # Use the entire row as an anchor. Stop verification if line breaks or duplicates make the location ambiguous.
    matches = [(pg, rect, band, m.start(), rules) for pg, rect, text, band, rules in lines
               for m in re.finditer(re.escape(context), text)
               if not row or text == context]
    require(len(matches) == 1, "PDF location missing or duplicated")
    pg, rect, band, offset, rules = matches[0]
    boxes = [b for _, b in band[offset+start:offset+end]]
    require(boxes and all(rect[0] <= x < u <= rect[2] and rect[1] <= y < v <= rect[3]
                          for x, y, u, v in boxes), "Text outside PDF page bounds", 1, "clipped")
    for a, b in zip(boxes, boxes[1:]):
        require(a[2]-b[0] < .45*min(a[2]-a[0], b[2]-b[0]), "Overlapping PDF characters", 1, "overlap")
    result = dict(page=pg, boxes=boxes)
    if row:
        ymid = (boxes[0][1]+boxes[0][3])/2
        xs = sorted({x for x,y,u,v in rules if x == u and y < ymid < v})
        require(len(xs) == len(row)+1, "Ambiguous PDF column boundaries")
        i = 0
        for j, text in enumerate(row):
            mid = (xs[j]+xs[j+1])/2
            ys = [y for x,y,u,v in rules if y == v and x < mid < u]
            require(any(y < ymid for y in ys) and any(y > ymid for y in ys), "Missing PDF row boundaries")
            top, bottom = max(y for y in ys if y < ymid), min(y for y in ys if y > ymid)
            require(all(xs[j] <= x < u <= xs[j+1] and top <= y < v <= bottom
                        for _, (x,y,u,v) in band[i:i+len(text)]), "Text crosses PDF cell boundaries", 1, "clipped")
            i += len(text)
        result["columns"] = xs
    return result


def read(loc, group, blocks, lines, entry, unit):
    block, p, index = blocks[loc["block"]]
    entry["paragraph"] = index
    prefix, suffix = [compact(loc.get(k, "")) for k in ("prefix", "suffix")]
    offset = 0
    table = block["t"] == "table"
    if table:
        rows = block["rows"]
        r, c = loc["row"], loc["col"]
        require(type(r) is type(c) is int and 1 <= r <= len(rows) and 1 <= c <= len(rows[r-1]),
                "Invalid row or column", 2, "needs review")
        tbl, = p.findall("{*}run/{*}tbl")  # direct tables only; nested tables stay inside their cell
        cells = grid(tbl, rows)
        require((r, c) in cells, "Address points to a non-origin position in a merged cell", 1, "input error")
        saved, entry["span"] = cells[r, c]
        expected = compact(str(rows[r-1][c-1]))
        label = compact(loc.get("label", group))
        require((label or c == 1) and cells[r, 1][0] == compact(str(rows[r-1][0])) == label,
                "Row group mismatch", 1, "mismatch")
        actual = [cells[r, j][0] if (r, j) in cells else "" for j in range(1, len(rows[r-1])+1)]
        offset, context = len("".join(actual[:c-1])), "".join(actual)
    else:
        require("row" not in loc and "col" not in loc, "Invalid paragraph address")
        expected = compact(block["text"])
        saved = content(p)
        require(saved.count(expected) == 1 and compact(group) in expected, "Invalid or ambiguous paragraph context")
        saved = context = expected
    entry.update(display=saved, spec=expected)
    require(saved or not expected, "Displayed value missing")
    require(saved == expected, "Saved content differs from the specification", 1, "mismatch")
    require(saved, "Blank value", 2, "blank")
    require(saved not in ("?", "미정", "미확정", "-"), "Unconfirmed value", 2, "unconfirmed")
    if table and unit and NUMBER.fullmatch(saved):
        require(loc.get("implicit_unit") == unit and unit != "%", "No supporting declaration for the table unit")
        entry["declared_unit"] = unit
        unit = ""
    matches = [m for m in NUMBER.finditer(saved) if saved[:m.start()].endswith(prefix)
               and saved[m.end():].startswith(compact(unit)+suffix)]
    if not matches and NUMBER.search(saved) and not prefix and not suffix:
        raise Issue(1, "sum skipped", "Conflicting units")
    require(len(matches) == 1, "No matching number or multiple matches")
    m, = matches
    end = m.end()+len(compact(unit))
    require(end == len(saved) or saved[end] in "(),.;/·[]" or suffix, "Invalid unit boundary", 1, "sum skipped")
    token = m.group().replace(",", "").replace("−", "-")
    entry.update(token=token, unit=unit, start=m.start()+1, end=end)
    if lines is not None:
        entry["pdf"] = locate(lines, context, offset+m.start(), offset+end, actual if table else None)
    return D(token)


def check(c, facts, blocks, lines, row):
    op, group, unit = c["op"], c["group"], c["unit"]
    require(op in ("percent", "sum", "value", "total100") and compact(group) and isinstance(unit, str), "Invalid operation, group, or unit")
    require(isinstance(c["inputs"], list) and c["inputs"], "Missing or invalid inputs")
    for key in ("calc_only", "multiple"):
        require(type(c.get(key, False)) is bool, key)
    require("multiple" not in c or op == "total100", "The multiple-response option applies only to total100")
    places = c.get("places", 0)
    require(type(places) is int and 0 <= places <= 12, "Invalid number of decimal places")
    mode = ROUND[c.get("rounding", "half_up")]
    values, keys, positions, units = [], set(), set(), []
    for loc in c["inputs"]:
        item = dict(location=loc)
        row["observations"].append(item)
        key = loc["key"]
        fact = facts[key]
        item["source"] = fact
        require(all(isinstance(fact[k], str) for k in ("group", "value", "unit"))
                and NUMBER.fullmatch(fact["value"]), "Invalid source data type or numeric format")
        require(fact["group"] == group, "Source group mismatch", 1, "mismatch")
        u = fact["unit"]
        observed = read(loc, group, blocks, lines, item, u)
        pos = (loc["block"], loc.get("row"), loc.get("col"), item["start"])
        require(key not in keys and pos not in positions, "Duplicate input would cause double counting", 1, "input error")
        keys.add(key)
        positions.add(pos)
        raw = D(fact["value"].replace(",", "").replace("−", "-"))
        require(observed == raw, "Displayed value differs from the source value", 1, "mismatch")
        require(u != "명" or raw >= 0 and raw == raw.to_integral_value(), "Headcount must be a nonnegative integer", 1, "input error")
        require(type(loc.get("subtotal", False)) is bool, "Invalid subtotal flag")
        if loc.get("subtotal"):
            require(op == "sum" and values and u == unit and sum(values) == raw, "Invalid subtotal", 1, "input error")
            item["state"] = "subtotal excluded"
            continue
        if op != "percent" and u != unit:
            factor = c.get("conversion", {}).get(u)
            require(isinstance(factor, str) and NUMBER.fullmatch(factor) and D(factor) > 0, "Missing or invalid conversion factor", 1, "sum skipped")
            raw *= D(factor)
        units.append(u)
        values.append(raw)
    if op == "percent":
        require(len(values) == 2, "Expected one numerator and one denominator")
        require(unit == "%" and units[0] == units[1], "Incompatible units for percentage calculation", 1, "sum skipped")
        require(values[1] != 0, "Zero denominator", 2, "not computable")
        result = 100*values[0]/values[1]
    else:
        require(op != "value" or len(values) == 1, "Expected exactly one raw value")
        result = sum(values)
    expected = result.quantize(D(1).scaleb(-places), rounding=mode)
    row.update(calculated=str(expected), unit=unit)
    if c.get("calc_only"):
        require(op == "sum" and "target" not in c, "Calculation-only mode requires a sum without a target")
        return "no total to compare"
    if op == "total100":
        require(unit == "%" and "target" not in c, "A percentage total requires the % unit and no target")
        if c.get("multiple"):
            return "multi-answer sum not checked"
        require(expected == 100, "Percentages do not sum to 100%", 1, "mismatch")
    else:
        target = c["target"]
        item = dict(location=target)
        row["observations"].append(item)
        observed = read(target, group, blocks, lines, item, unit)
        row.update(delta=str(observed-expected), delta_unit="%p" if unit == "%" else unit)
        require(observed == expected and observed.as_tuple().exponent == -places, "Value or decimal precision mismatch", 1, "mismatch")
    return "zero" if op == "value" and expected == 0 else "match"


SECTION = re.compile(r"^Contents/section(\d+)\.xml$")
DOCTYPE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)", re.I)


def paragraphs(path):
    """Top-level paragraphs of every section, in document order (1-based numbering).

    Paragraphs inside table cells are not counted; they belong to their table.
    """
    with ZipFile(path) as z:
        names = sorted((n for n in z.namelist() if SECTION.match(n)),
                       key=lambda n: int(SECTION.match(n).group(1)))
        if not names:
            raise ValueError("no Contents/section*.xml: not an HWPX file")
        ps = []
        for n in names:
            raw = z.read(n)
            if DOCTYPE.search(raw[:4096]):
                raise ValueError("%s: DOCTYPE/ENTITY declaration rejected" % n)
            ps.extend(ET.fromstring(raw).findall("{*}p"))
    return ps


def table_rows(tbl):
    """Rectangular text grid of a table; merged cells hold their text at the origin only."""
    nr, nc = int(tbl.get("rowCnt")), int(tbl.get("colCnt"))
    rows = [[""] * nc for _ in range(nr)]
    for tr in tbl.findall("{*}tr"):
        for tc in tr.findall("{*}tc"):
            a = tc.find("{*}cellAddr")
            r, c = int(a.get("rowAddr")), int(a.get("colAddr"))
            if 0 <= r < nr and 0 <= c < nc:
                rows[r][c] = content(tc)
    return rows


def load_blocks(path, refs):
    """Map spec block ids to (block, paragraph element, paragraph number).

    *refs* is ``{id: paragraph_number}``. A paragraph holding exactly one table
    becomes a table block; any other paragraph becomes a text block.
    """
    ps = paragraphs(path)
    blocks = {}
    for bid, n in refs.items():
        if not (type(n) is int and 1 <= n <= len(ps)):
            raise ValueError("block %r: paragraph %r out of range 1..%d" % (bid, n, len(ps)))
        p = ps[n-1]
        tbls = p.findall("{*}run/{*}tbl")
        if len(tbls) == 1:
            block = dict(t="table", rows=table_rows(tbls[0]))
        elif tbls:
            raise ValueError("block %r: paragraph %d holds %d tables" % (bid, n, len(tbls)))
        else:
            block = dict(t="p", text=content(p))
        blocks[bid] = (block, p, n)
    return blocks


def verify_document(spec, path, pdf=None):
    """Run every check in *spec* against the HWPX file at *path*.

    *spec* keys: ``blocks`` ({id: paragraph number}), ``facts``, ``checks``.
    Returns one result row per check; ``rc`` 0 = match, 1 = mismatch, 2 = needs review.
    """
    blocks = load_blocks(path, spec["blocks"])
    facts = spec["facts"]
    lines = pdf_lines(pdf) if pdf is not None else None
    result = []
    with localcontext() as ctx:
        ctx.prec = 80
        for c in spec["checks"]:
            row = dict(id=c["id"], observations=[], rc=0)
            try:
                row["state"] = check(c, facts, blocks, lines, row)
            except Issue as e:
                row.update(rc=e.rc, state=e.state, reason=e.reason)
            except (ValueError, KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as e:
                row.update(rc=2, state="needs review", reason=str(e))
            result.append(row)
    if not result:
        raise ValueError("No checks specified")
    return result


def selftest():
    p = ET.fromstring("<p><t>□<fwSpace/>A 15명 중 12명(80%)</t></p>")
    blocks = {"p": (dict(t="l1", text=p[0][0].tail), p, 1)}
    facts = {k: dict(group="A", value=v, unit="명") for k, v in [("n", "12"), ("d", "15")]}
    c = dict(op="percent", group="A", unit="%", inputs=[dict(block="p", prefix="중", key="n"),
             dict(block="p", prefix="A", key="d", suffix="중")], target=dict(block="p"))
    assert check(c, facts, blocks, None, dict(observations=[])) == "match"
    facts["n"]["value"] = "11"
    try:
        check(c, facts, blocks, None, dict(observations=[]))
    except Issue as e:
        assert e.rc == 1
    else:
        raise AssertionError("Source value mismatch was not detected")
    print("numeric 2/2")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    selftest()
