# hwpx-numeric-check

A small Python command-line tool that checks the numbers written in an HWPX document (the XML-based format of the Hangul word processor) against the values they came from. You describe where each number sits and what it should be; the tool reads the document and reports, per check, whether the written number, percentage, total, or 100% sum agrees with the source.

It catches mistakes that a proofreader rarely sees: "12 of 15 (75%)" where the rate should be 80%, table shares that add up to 99.9%, a total that no longer matches its rows after an edit, or a count written with the wrong unit.

The repository also includes `korean_doc_text.py`, a few helpers that write numbers the way Korean official documents do (won amounts in figures and Korean numerals, dates with the weekday, age, increase/decrease phrases).

## Install

Requirements: Python 3.10 or newer (tested with 3.14). The checker uses the standard library only. Optional: [PyMuPDF](https://pypi.org/project/PyMuPDF/) (`pip install pymupdf`) for `--pdf`.

```
git clone https://github.com/Aleteria031/hwpx-numeric-check.git
cd hwpx-numeric-check
python examples/demo.py
```

## Usage

```
python check_hwpx.py DOCUMENT.hwpx SPEC.json [--pdf RENDERED.pdf] [--json]
```

Exit codes: `0` every check matched, `1` at least one number disagrees with its source, `2` a check needs review (the number could not be located uniquely, a value is missing or undecided, units conflict) or the input is invalid. Each output line shows the check id, its `rc`, and a short state label. The state labels are Korean words; use `rc` and `reason` (English) in scripts.

To see a working spec, write the demo files and run the checker on one:

```
python examples/demo.py --write demo-out
python check_hwpx.py demo-out/match.hwpx demo-out/match_spec.json
```

The spec is a JSON object with three keys:

- `blocks`: `{id: paragraph number}`. Paragraphs are the top-level paragraphs of all sections, counted from 1. A paragraph that holds one table is read as that table (rows and columns counted from 1); a table nested inside a cell stays part of that cell.
- `facts`: `{key: {"group", "value", "unit"}}`, the source values. `value` is a number written as a string.
- `checks`: a list. Each check has `id`, `op`, `group`, `unit`, and `inputs`; `percent`, `sum` and `value` also take a `target`.
  - `op`: `percent` (first input divided by second, times 100), `sum`, `value` (one input), or `total100` (inputs must add up to 100%).
  - Optional: `places` (decimal places the result must show, default 0), `rounding` (`half_up` or `half_even`), `conversion` (`{unit: factor}` to sum mixed units), `calc_only`, `multiple` (multiple-response percentages, sum not required to be 100).
  - Each input and the target point to a location: `block`, and for tables `row`, `col` and `label` (the text of the row's first cell). `prefix` and `suffix` pick one number when the text holds several. `implicit_unit` declares the unit of a table cell that holds a bare number. `key` names the fact an input must equal.

A number is accepted only when it appears exactly once at its location, followed by its unit and then a boundary character (`( ) , . ; / · [ ]`) or the end of the text. Anything less exact is reported for review rather than guessed.

`korean_doc_text.py` is a plain module: `won_korean`, `date_kr`, `man_age`, `change_phrase`, `pp_phrase`.

## Self-test

```
python hwpx_numeric.py
python korean_doc_text.py
python examples/demo.py
```

The demo builds four synthetic documents with the standard library (no real files) and checks the exit code and the set of failing checks for each: all matching, a wrong percentage, shares that do not add up to 100%, and a table with a nested table in one cell. It prints `RESULT: PASS (4/4)` and exits 0.

## Limitations

- The tool does not find numbers by itself. Every number you want checked must be described in the spec.
- Paragraphs are counted at the top level only. A number inside a text box or a nested table cannot be addressed separately.
- A paragraph that holds two or more tables is rejected (exit 2). Addressing a cell covered by a merge is reported as an input error (rc 1).
- `--pdf` matches rendered text by character position and table rules drawn as lines; it reports clipping and overlap but has only been used with PDFs exported by the Hangul word processor.
- The state labels in the output are Korean.

## Related tools

- [python-hwpx](https://github.com/airmang/python-hwpx): full HWPX reading and editing library. Use it to build or modify documents; this tool only reads them.
- [num2words](https://pypi.org/project/num2words/) (`lang="ko"`) and [korean-number](https://pypi.org/project/korean-number/): convert numbers to Korean words. `won_korean` covers the same ground for the one format official documents use.

## License

MIT. See `LICENSE`.
