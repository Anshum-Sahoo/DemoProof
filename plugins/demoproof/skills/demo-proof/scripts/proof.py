"""DemoProof: deterministic CSV reconciliation. Python 3.10+, standard library."""
import argparse
import csv
import io
import json
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
ASSETS = HOME / "assets"
LIMIT = 25 * 1024 * 1024
CODES = {"PASS": 0, "FAIL": 1, "BLOCKED": 2}


class Invalid(ValueError):
    pass


def read_text(path):
    if not Path(path).is_file():
        raise Invalid("Expected a regular file. Check the path.")
    with Path(path).open("rb") as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise Invalid("File exceeds 25 MiB. Use a smaller independent fixture.")
    return raw.decode("utf-8-sig")


def parse(text, key, amount, filters=()):
    if "\0" in text:
        raise Invalid("CSV contains a null byte. Check the file format.")
    parser = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = next(parser, None)
    if not header or any(not c.strip() for c in header) or len(header) != len(set(header)):
        raise Invalid("Expected a non-empty CSV with unique column names.")
    for col in [key, amount, *[k for k, _ in filters]]:
        if col not in header:
            raise Invalid("Missing required column " + repr(col))
    rows = []
    for record in parser:
        if not record:
            continue
        if len(record) != len(header):
            raise Invalid(f"Wrong number of fields on line {parser.line_num}.")
        row = dict(zip(header, record))
        if any(row[k] != value for k, value in filters):
            continue
        ident, raw = row[key], row[amount].strip()
        if not ident.strip() or any(ord(c) < 32 for c in ident):
            raise Invalid(f"Blank or invalid ID on line {parser.line_num}.")
        if not re.fullmatch(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,2})?", raw):
            raise Invalid(f"Invalid decimal amount on line {parser.line_num}. Use at most two decimal places.")
        rows.append((ident, int(Decimal(raw) * 100)))
    return rows


def money(cents):
    return f"{Decimal(cents) / 100:.2f}"


def summary(rows):
    return {"rows": len(rows), "sum": money(sum(v for _, v in rows))}


def result(status, reason, **info):
    return {"status": status, "reason": reason, **info}


def reference(text, key, amount, filters):
    if key == amount or len({k for k, _ in filters}) != len(filters):
        raise Invalid("Use distinct ID and amount columns and only one filter per column.")
    rows = parse(text, key, amount, filters)
    if len(dict(rows)) != len(rows):
        raise Invalid("The filtered source has duplicate IDs. Choose a unique row key.")
    return rows


def compare(expected, text, key, amount, show=False):
    try:
        actual = parse(text, key, amount)
    except (Invalid, csv.Error) as exc:
        return result("FAIL", "Invalid export. " + str(exc), expected=summary(expected))
    want = dict(expected)
    counts = Counter(k for k, _ in actual)
    aliases = {}
    def label(k):
        if show:
            return k[:96]
        return aliases.setdefault(k, f"row-{len(aliases)+1}")
    problems = []
    count = 0
    def issue(k, why):
        nonlocal count
        count += 1
        if len(problems) < 12:
            problems.append(why + " · " + label(k))
    for k in want:
        if k not in counts:
            issue(k, "Missing ID")
    for k, n in counts.items():
        if k not in want:
            issue(k, "Unexpected ID")
        if n > 1:
            issue(k, f"Duplicate ID ({n} copies)")
    for k, value in actual:
        if k in want and want[k] != value:
            issue(k, f"Expected {money(want[k])}, received {money(value)}")
    good = count == 0
    why = "IDs, multiplicities and amounts match." if good else f"{count} discrepancies detected."
    if not good and summary(expected) == summary(actual):
        why += " Counts and totals match despite different records."
    return result("PASS" if good else "FAIL", why, expected=summary(expected),
                  actual=summary(actual), issues=problems, issue_count=count)


def check(args):
    try:
        filters = []
        for pair in args.where:
            if "=" not in pair or pair.startswith("="):
                raise Invalid("Use --where COLUMN=VALUE.")
            filters.append(tuple(pair.split("=", 1)))
        if args.export and args.export.exists() and args.source.samefile(args.export):
            raise Invalid("Source and export must be independent files.")
        expected = reference(read_text(args.source), args.key, args.amount, filters)
    except (OSError, UnicodeError, Invalid, csv.Error) as exc:
        return result("BLOCKED", "Cannot establish expected data. " + safe(exc))
    try:
        if args.url or args.sample:
            from capture import capture
            with tempfile.TemporaryDirectory() as folder:
                dest = Path(folder) / "download.csv"
                capture(args, dest, ASSETS)
                text = read_text(dest)
        else:
            text = read_text(args.export)
    except UnicodeError:
        return result("BLOCKED", "Use UTF-8 input for the export.")
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        return result("BLOCKED", "Cannot read the export. " + safe(exc))
    return compare(expected, text, args.key, args.amount, args.show_ids)


def safe(exc):
    if isinstance(exc, OSError):
        return exc.strerror or type(exc).__name__
    return str(exc)[:240]


def examples():
    fixture = read_text(ASSETS / "rides.csv")
    expected = reference(fixture, "ride_id", "fare", [("status", "Completed")])
    scenarios = [
        ("Wrong ride, same total", "A101,200\nA103,300", "FAIL"),
        ("Filter ignored", "A101,200\nA102,300\nA103,300\nA104,150", "FAIL"),
        ("First page only", "A101,200", "FAIL"),
        ("Duplicate row", "A101,200\nA102,300\nA102,300", "FAIL"),
        ("Wrong fare", "A101,200\nA102,310", "FAIL"),
        ("Correct, reordered", "A102,300\nA101,200", "PASS"),
        ("No matches", "", "PASS"),
        ("All matching pages", "A101,200\nA102,300", "PASS")
    ]
    cases = []
    for title, data, goal in scenarios:
        rows = expected if title != "No matches" else reference(fixture, "ride_id", "fare", [("status", "Refunded")])
        cases.append(dict(compare(rows, "ride_id,fare\n" + data, "ride_id", "fare", True),
                          title=title, target=goal))
    with tempfile.TemporaryDirectory() as tmp:
        for title, source, export in [
            ("Missing source", Path(tmp)/"absent.csv", ASSETS/"rides.csv"),
            ("Missing download", ASSETS/"rides.csv", Path(tmp)/"absent.csv")]:
            args = argparse.Namespace(where=[], key="ride_id", amount="fare", show_ids=True,
                                      source=source, export=export, url=None, sample=None)
            cases.append(dict(check(args), title=title, target="BLOCKED"))
    return cases


def report(cases, example=False):
    ok = sum(x["status"] == x.get("target", "PASS") for x in cases)
    if example:
        title = f"{ok} of {len(cases)} examples behaved as expected"
        intro = "Synthetic CSV self-test · Deliberately broken exports should fail. No website was tested."
    else:
        title = f"{ok} of {len(cases)} checks passed"
        intro = "Scope is limited to the listed checks. Blocked items still need evidence."
    def h(v):
        return escape(str(v))
    cards = []
    for c in cases:
        parts = []
        for key in ("expected", "actual"):
            if key in c:
                part = c[key]
                parts.append(f'<div><small>{key.title()}</small><strong>{h(part["rows"])} rows · {h(part["sum"])}</strong></div>')
        rows = "".join("<li>"+h(s)+"</li>" for s in c.get("issues", []))
        target = "Expected " + h(c["target"]) if example else ""
        cards.append(f'<article><header><b class="{c["status"]}">{c["status"]}</b><small>{target}</small></header>'
                     f'<h2>{h(c["title"])}</h2><p>{h(c["reason"])}</p><section>{"".join(parts)}</section><ul>{rows}</ul></article>')
    css = """*{box-sizing:border-box}body{margin:0 auto;max-width:1060px;background:#f3f5ef;color:#173933;padding:5%;font:16px/1.5 system-ui,sans-serif}
h1{font:clamp(31px,5vw,54px)/1.1 Georgia,serif;margin:20px 0}h2{font-size:21px;margin:16px 0 4px}p{margin:8px 0 18px}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(350px,100%),1fr));gap:14px}article{border:1px solid #d5ded5;background:#fff;border-radius:15px;padding:22px;break-inside:avoid;overflow-wrap:anywhere}
header,section{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center}section{background:#f6f8f4;border-radius:8px}section div{padding:10px}
small,b{font:700 12px/1.6 monospace;letter-spacing:.06em;text-transform:uppercase}strong{display:block;font-size:15px}
b{border-radius:6px;padding:4px 10px}.PASS{background:#d4f6e5;color:#07573e}.FAIL{background:#ffe3d9;color:#983418}.BLOCKED{background:#fff0bd;color:#75470d}
ul{font-size:14px;padding-left:18px}ul:empty{display:none}footer{margin-top:22px;font-size:14px}"""
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DemoProof report</title><style>'+css+'</style><body><header><small>DemoProof / Evidence report</small><small>'
            +datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")+'</small></header><h1>'+h(title)+'</h1><p>'+h(intro)
            +'</p><main>'+''.join(cards)+'</main><footer>DemoProof · At most 12 discrepancies shown per check.</footer></body></html>')


def cli():
    parser = argparse.ArgumentParser(description="Check a filtered CSV independently or run a synthetic demonstration.")
    modes = parser.add_subparsers(dest="mode", required=True)
    demo = modes.add_parser("demo", help="Run the built-in synthetic examples")
    audit = modes.add_parser("check", help="Compare a trusted source to a file or a local web download")
    for p in (demo, audit):
        p.add_argument("--html", type=Path, help="Write a new standalone report (no overwrite)")
    audit.add_argument("--source", type=Path, help="Trusted CSV. Required except with --sample")
    group = audit.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path)
    group.add_argument("--url", help="Local HTTP(S) page. Requires Playwright and Chromium")
    group.add_argument("--sample", choices=["swap","all","first","dup","amount","good"], help="Download from built-in sample via Playwright")
    audit.add_argument("--key", default="ride_id")
    audit.add_argument("--amount", default="fare")
    audit.add_argument("--where", action="append", default=[], help="Filter source only. Repeat COLUMN=VALUE for AND")
    audit.add_argument("--show-ids", action="store_true", help="Only for non-sensitive identifiers")
    audit.add_argument("--button", default="#export", help="CSS download button selector")
    audit.add_argument("--select", help="CSS selector for a native select in a local app")
    audit.add_argument("--value", help="Option value for --select")
    audit.add_argument("--title", default="CSV reconciliation")
    args = parser.parse_args()
    if args.mode == "demo":
        cases = examples()
        code = int(any(c["status"] != c["target"] for c in cases))
    else:
        if args.sample:
            if args.source or args.where or args.key != "ride_id" or args.amount != "fare":
                parser.error("--sample uses the supplied rides fixture and Completed filter")
            args.source = ASSETS / "rides.csv"
            args.where = ["status=Completed"]
            args.show_ids = True
        if args.source is None:
            parser.error("--source is required")
        if (args.select is None) != (args.value is None) or (args.select is not None and not args.url):
            parser.error("Use --select and --value together with --url")
        cases = [dict(check(args), title=args.title)]
        code = CODES[cases[0]["status"]]
    if args.html:
        try:
            with args.html.open("x", encoding="utf-8") as f:
                f.write(report(cases, args.mode=="demo"))
        except OSError as exc:
            print("Report could not be created. " + safe(exc), file=sys.stderr)
            code = 2
    print(json.dumps(cases, indent=2, ensure_ascii=True))
    return code


if __name__ == "__main__":
    sys.exit(cli())
