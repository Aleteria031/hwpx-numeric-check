# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub: open the **Security** tab of this repository and choose **Report a vulnerability** (GitHub private vulnerability reporting). Do not open a public issue for a security problem, and do not attach real documents to a report; use a small synthetic HWPX, spec or PDF that shows the problem.

Examples of what to report:

- a crafted HWPX, spec JSON or PDF that makes the checker crash, hang or use unbounded memory or time
- XML in an HWPX file that gets past the DOCTYPE/ENTITY rejection and is expanded or resolved by the parser
- a way for an input file to make the checker read or write files other than the ones named on the command line

Wrong check results on ordinary documents are bugs, not security problems; please open a normal issue for those.

## What to expect

This is a small project maintained on a best-effort basis. There is no fixed response time, no guaranteed fix, and no bug bounty. Reports are read and, where possible, answered and fixed in a later commit. The software is provided "as is", without warranty (see [LICENSE](LICENSE)).

Only the latest commit on the `main` branch is supported.
