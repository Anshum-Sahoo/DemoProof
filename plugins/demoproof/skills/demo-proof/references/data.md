# CSV checks

Replace PROOF below with the quoted absolute path to scripts/proof.py in this skill. The checker uses only Python 3.10+ unless capturing a browser download. Use python3 if python is unavailable.

## Check two files

    python PROOF check --source orders.csv --export downloaded.csv --key order_id --amount total --where "state=Paid" --html proof.html

The two files must contain the same named key and amount columns. Use UTF-8 comma-separated files with a header. Filters are case-sensitive exact matches on the source only. Repeat --where for different columns to combine filters with AND. The trusted selection needs a unique non-empty key per row. Amounts are signed decimals with a dot and up to two fractional digits. There is no rounding, currency conversion, date inference or spreadsheet execution. Row order is ignored. Other fields are outside this comparison.

Use a trusted independent query or fixture to prepare files for other schemas. Do not silently deduplicate, strip zeros, drop unmatched rows or re-filter the download. If a key represents multiple rows, agree a unique composite key first. An empty selection proves only the empty case. Check a known non-empty control.

The program emits JSON. Exit 0 means PASS, 1 FAIL and 2 BLOCKED or a usage error. Missing files and invalid source assumptions block the check. A malformed downloaded CSV fails the contract. The optional HTML path must be new. Reports include totals and up to 12 differences. Use --show-ids only on synthetic or explicitly non-sensitive data. Never expose sensitive paths or filter values in shared evidence.

## Local browser capture

If Python Playwright and its Chromium browser are available, try a trusted local app with a native select and a download button.

    python PROOF check --source orders.csv --key order_id --amount total --where "state=Paid" --url http://127.0.0.1:3000/orders --select "#state" --value paid --button "#download"

This uses a clean session and restricts page requests to loopback addresses. Confirm the app uses test data. Use a project-specific browser test instead for sign-in, async loading, custom controls, or multiple steps. Wait for a visible ready state and save the real download, then use --export. Independently check any displayed KPI. If capture is unavailable, prefer a supplied export and explicitly limit the verdict to that file.

## Built-in examples

    python PROOF demo --html demo-report.html
    python PROOF check --sample swap
    python PROOF check --sample good

The first command runs ten synthetic file checks and returns 0 when all expected verdicts match. The last two require Playwright and Chromium. Expect FAIL for swap and PASS for good. For manual testing open assets/rides.html in a browser, select Completed and export. Check the downloaded CSV against assets/rides.csv with --where "status=Completed" --show-ids. Reorder the rows with the correct scenario and repeat.
