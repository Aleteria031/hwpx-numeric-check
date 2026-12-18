# hwpx-numeric-check

A small Python command-line tool that checks the numbers written in an HWPX document (the XML-based format of the Hangul word processor) against the values they came from. You describe where each number sits and what it should be; the tool reads the document and reports, per check, whether the written number, percentage, total, or 100% sum agrees with the source.

It catches mistakes that are easy to miss in a manual review: "12 of 15 (75%)" where the rate should be 80%, table shares that add up to 99.9%, a total that no longer matches its rows after an edit, or a count written with the wrong unit.

The repository also includes `korean_doc_text.py`, a separate module of text helpers for Korean official documents (see [Korean text helpers](#korean-text-helpers-separate-module)). The checker does not use it.

## Install

Requirements: Python 3.10 or newer (the code uses `X | None` type hints). Tested with Python 3.11, 3.12 and 3.14 on Windows and 3.14 on Linux (WSL2); 3.10 has not been checked. The checker uses the standard library only. Optional: [PyMuPDF](https://pypi.org/project/PyMuPDF/) (`pip install pymupdf`) for `--pdf`.

```
git clone https://github.com/Aleteria031/hwpx-numeric-check.git
cd hwpx-numeric-check
python examples/demo.py
```

## Usage

```
python check_hwpx.py DOCUMENT.hwpx SPEC.json [--pdf RENDERED.pdf] [--json]
```

- `--pdf RENDERED.pdf`: also find each checked number in a PDF exported from the same document, and check that its characters stay inside the page (and, for table cells, inside the cell rules) and do not overlap. Needs PyMuPDF.
- `--json`: print every result as JSON instead of one line per check.

### Results

Each check gets an `rc`; the exit code is the largest `rc` of all checks.

| `rc` | Meaning | Examples |
|---|---|---|
| 0 | the written number matches the source | |
| 1 | the document disagrees with the spec | wrong value or decimal places, percentages not adding up to 100, unit conflict, row label differs, an address inside a merged cell, the same input used twice |
| 2 | the check cannot be decided | number not found or found twice, blank or undecided value, zero denominator, malformed spec |

The exit code is also `2` when the document or the spec cannot be read at all (the error goes to stderr).

Default output, one line per check: id, `rc`, a state label, and in brackets the reason when `rc` is not 0.

```
agree-rate   rc=1 mismatch (Value or decimal precision mismatch)
```

The state label is a short English phrase: `match`, `zero` (a match where the value is 0), `mismatch`, `needs review`, `input error`, `blank`, `unconfirmed`, `sum skipped`, `not computable`, `clipped`, `overlap`, `no total to compare` or `multi-answer sum not checked` (an input row excluded as a subtotal shows `subtotal excluded` in `observations`). Scripts should read `rc` and `reason`; the labels are for people. With `--json` the output is a list with one object per check: `id`, `rc`, `state`, `reason` (only when `rc` is not 0), `calculated` and `unit` (the expected value), `delta` and `delta_unit` (written minus expected, for checks with a target), and `observations` (for each input and the target: where it was read, the text found, the number token and its position).

### Writing a spec

A spec is a JSON object with three keys. This one checks the first paragraph of a document whose text is `A 15people of which 12people (80%) agreed`:

```json
{
  "blocks": {"intro": 1},
  "facts": {
    "agreed": {"group": "A", "value": "12", "unit": "people"},
    "asked":  {"group": "A", "value": "15", "unit": "people"}
  },
  "checks": [
    {"id": "agree-rate", "op": "percent", "group": "A", "unit": "%",
     "inputs": [{"block": "intro", "key": "agreed", "prefix": "which"},
                {"block": "intro", "key": "asked", "prefix": "A", "suffix": "of"}],
     "target": {"block": "intro"}}
  ]
}
```

`python examples/demo.py --write demo-out` writes four complete documents and specs, including table checks, to `demo-out/`.

`blocks` maps a name to a paragraph number. Paragraphs are the top-level paragraphs of the document, counted from 1 and continuing across sections (section 2 does not restart the count). Paragraphs inside table cells are not counted. A paragraph that holds one table is read as that table; a table nested inside a cell stays part of that cell.

`facts` maps a key to a source value. All three fields are strings:

- `group`: who or what the value belongs to (for example a study arm). Every fact a check uses must have the check's `group`.
- `value`: the number, written with digits, optional thousands separators and an optional decimal part (`"1,234.5"`).
- `unit`: the unit written right after the number in the document (`"people"`, `"%"`, or `""` for none).

`checks` is a list. Each check has:

- `id`: a name for the output.
- `op`: what is calculated from the inputs and then compared with the target:
  - `percent`: exactly two inputs, first divided by second, times 100. The check's `unit` must be `"%"`, and both inputs must have the same unit.
  - `sum`: the sum of the inputs.
  - `value`: exactly one input, compared as is.
  - `total100`: the inputs must add up to 100. `unit` must be `"%"`; no target.
- `group`, `unit`: the group of every fact used, and the unit of the result.
- `inputs`: a list of locations, each with a `key` naming the fact it must equal.
- `target`: the location of the written result (not used by `total100`).
- Optional:
  - `places`: decimal places the result must show, 0 to 12, default 0.
  - `rounding`: `"half_up"` (default) or `"half_even"`.
  - `conversion`: for every `op` except `percent`, `{"unit": "factor"}`. An input in that unit is multiplied by the factor (a string) before it is added, e.g. `{"hours": "60"}` for a result in minutes.
  - `calc_only`: `true` on a `sum` without a target: report the sum, compare nothing.
  - `multiple`: `true` on a `total100` of multiple-response percentages: the 100% rule is skipped.

A location has `block` and, for a table block, `row` and `col` (both required, counted from 1). In a table, the first cell of the row must read `label`, which defaults to the check's `group`. Any location may add:

- `prefix`, `suffix`: the number used is the one directly preceded by `prefix` and directly followed by its unit and then `suffix`. Use them when the text holds more than one number.
- `implicit_unit`: for a table cell that holds a bare number, the unit it is meant to have (a string equal to the unit being read; not `"%"`).
- `subtotal`: `true` on a `sum` input that is the subtotal of the inputs before it; it is checked and then left out of the sum.

All whitespace, including line breaks, is removed before matching, so `15 people` and `15people` read the same. After the number and its unit, the next character must be one of `( ) , . ; / · [ ]` or the end of the text, unless a `suffix` is given. Anything less exact is reported rather than guessed.

### Writing a spec for a recurring report

When the same report comes out every month with the same layout, write the spec once and change only the `value` fields each month. [`examples/monthly_report_spec.json`](examples/monthly_report_spec.json) checks a report whose first paragraph reads `Nov 40requests of which 30requests (75%) were closed`, whose second paragraph is a table of request types with counts and shares, and whose third paragraph gives the total:

- `close-rate`: 30 of 40 is written as 75%.
- `total-requests`: the table counts (18 and 22) add up to the 40 in the total paragraph.
- `share-100`: the table shares (45.0% and 55.0%) add up to 100.0%.

To see it run on a synthetic report:

```
python tests/test_spec_example.py --write spec-out
python check_hwpx.py spec-out/monthly-report.hwpx examples/monthly_report_spec.json
```

The first command builds `spec-out/monthly-report.hwpx` and a copy with one wrong table count, and checks that the spec passes the first and flags `total-requests` in the second. The second command is the check you would run on your own report.

## Korean text helpers (separate module)

`korean_doc_text.py` is independent of the checker: `check_hwpx.py` and `hwpx_numeric.py` do not import it, and you can copy it into another project on its own. It writes numbers, dates and changes the way Korean official documents usually show them. It is a plain module with no dependencies; every function returns a Korean string. The exact output of each is in its self-test.

- `won_korean(n)`: a non-negative integer amount in won, written in figures and in Korean numerals.
- `date_kr("YYYYMMDD")`: the date in the official dotted form with the Korean weekday.
- `man_age(birth, today=None)`: a birth date (`"YYMMDD"` or `"YYYYMMDD"`) followed by the age in completed years.
- `change_phrase(old, new, unit="", places=0)`: the percent change and the absolute change, with an increase or decrease word and arrow.
- `pp_phrase(old_pct, new_pct, places=1)`: the change between two percentages in percentage points.

## Self-test

```
python hwpx_numeric.py
python korean_doc_text.py
python examples/demo.py
python tests/test_spec_example.py
python tests/test_pdf.py
```

The demo builds four synthetic documents with the standard library (no real files) and checks the exit code and the set of failing checks for each: all matching, a wrong percentage, shares that do not add up to 100%, and a table with a nested table in one cell. It prints `RESULT: PASS (4/4)` and exits 0. `tests/test_spec_example.py` runs the monthly report example above. `tests/test_pdf.py` needs PyMuPDF: it draws synthetic PDFs and checks that `--pdf` passes a clean layout and reports text past the page edge, text crossing a cell rule and overlapping characters; without PyMuPDF it exits 2.

## Limitations

- The tool does not find numbers by itself. Every number you want checked must be described in the spec.
- Paragraphs are counted at the top level only. A number inside a text box or a nested table cannot be addressed separately.
- A paragraph that holds two or more tables cannot be used as a block (exit 2). Addressing a cell covered by a merge gives `rc` 1.
- `--pdf` matches rendered text by character position and table rules drawn as lines; it reports clipping and overlap but has only been used with PDFs exported by the Hangul word processor.

## Support scope and no warranty

- The tool is provided as is, under the MIT license, with no warranty. A passing result means only that the numbers you described in the spec agree with the values you gave; it does not show that the document, its sources or its other numbers are correct.
- Real documents are not debugged or supported one by one. Issues are welcome when they come with a synthetic document that reproduces the problem (built like `examples/demo.py`), the spec and the exact command. Do not attach real documents.

## Related tools

- [python-hwpx](https://github.com/airmang/python-hwpx): full HWPX reading and editing library. Use it to build or modify documents; this tool only reads them.
- [num2words](https://pypi.org/project/num2words/) (`lang="ko"`) and [korean-number](https://pypi.org/project/korean-number/): convert numbers to Korean words. `won_korean` covers the won-amount format used in official documents, with figures and words side by side.

## License

MIT. See `LICENSE`.

The optional `--pdf` check and `tests/test_pdf.py` use [PyMuPDF](https://github.com/pymupdf/PyMuPDF), a separate project licensed under AGPL-3.0 or a commercial license from Artifex (checked 2026-12-18 on PyPI and in the upstream repository). It is not bundled with or vendored into this repository; you install it yourself if you want those features.
