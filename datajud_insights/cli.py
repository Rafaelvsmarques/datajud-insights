"""Offline report generation; exports a reproducible JSON/CSV/HTML bundle."""
from __future__ import annotations
import argparse
import csv
from html import escape
import json
from pathlib import Path
import sys

from .core import analyze, load_fixture, InputError

DEFAULT_FIXTURE = Path(__file__).parent / "fixtures" / "sample.json"
FILES = ["report.json", "cases_by_group.csv", "monthly_movements.csv", "quality.csv", "dashboard.html"]


def csv_file(path, fields, data):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def html_table(fields, entries):
    heads = "".join(f"<th>{escape(field.replace('_', ' ').title())}</th>" for field in fields)
    rows = "".join("<tr>" + "".join(f"<td>{escape(str(row[field]))}</td>" for field in fields) + "</tr>" for row in entries)
    return f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>"


def html_bars(entries, key):
    maximum = max((item["count"] for item in entries), default=1)
    return "".join(
        f'<div class="bar-row"><span>{escape(str(item[key]))}</span>'
        f'<div class="track"><div class="bar" style="width:{item["count"]/maximum*100:.1f}%"></div></div>'
        f'<strong>{item["count"]}</strong></div>'
        for item in entries
    ) or "<p>No rows in sample.</p>"


def render_dashboard(report):
    q = report["quality"]
    cards = [
        ("Received hit rows", q["received_hits"]), ("Unique accepted records", q["accepted_unique_records"]),
        ("Movements accepted", q["accepted_movements"]), ("Conflict IDs excluded", q["conflicting_record_ids"]),
    ]
    metrics = "".join(f"<article><span>{escape(label)}</span><strong>{value}</strong></article>" for label, value in cards)
    total = report["reported_total"]
    total_label = f"{total['value']} ({total['relation']})" if total else "unknown"
    timed_out = report["response_timed_out"]
    timeout_label = str(timed_out).lower() if timed_out is not None else "unknown"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DataJud Insights | Synthetic sample analytics</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f0f4f8;color:#263c51;font:14px system-ui,sans-serif}}header{{padding:20px max(20px,calc((100vw - 1180px)/2));background:#193b52;color:white;font-size:18px;font-weight:650}}main{{max-width:1180px;margin:auto;padding:28px 20px}}h1{{margin:8px 0;font-size:29px;letter-spacing:-.5px}}h2{{font-size:16px;margin:0 0 18px}}.notice{{border-left:4px solid #ba7d30;background:#fff7e8;padding:14px;color:#6e4c22;margin:20px 0}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}}article,section{{background:white;padding:18px;border:1px solid #d9e3ea;border-radius:9px}}article span{{font-size:12px;color:#526a7e}}article strong{{display:block;font-size:31px;margin-top:8px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}}section{{overflow:auto;margin-bottom:16px}}.grid section{{margin:0}}.bar-row{{display:grid;grid-template-columns:minmax(75px,1fr) 2fr 32px;gap:10px;align-items:center;margin:14px 0}}.track{{height:12px;background:#e1eaf0;border-radius:3px}}.bar{{height:12px;background:#327e9a;border-radius:3px}}table{{width:100%;border-collapse:collapse;text-align:left;font-size:13px;white-space:nowrap}}th,td{{padding:10px 9px;border-bottom:1px solid #dfe7ed}}th{{color:#516b7b;background:#f2f6f9}}p{{line-height:1.6;color:#536879}}footer{{overflow-wrap:anywhere;color:#536879;font-size:12px}}@media(max-width:680px){{.metrics{{grid-template-columns:1fr 1fr}}.grid{{grid-template-columns:1fr}}main{{padding:18px 12px}}}}
</style></head><body><header>DataJud Insights · Offline analytics</header><main>
<h1>Synthetic judicial metadata overview</h1><p>Aggregate analysis of one locally supplied Elasticsearch-shaped fixture; not a complete population.</p>
<div class="notice">{escape(report["warning"])}</div><p>Reported hit count: {escape(total_label)} · Response timed out: {escape(timeout_label)}</p><div class="metrics">{metrics}</div>
<div class="grid"><section><h2>Records by tribunal</h2>{html_bars(report["by_tribunal"],"tribunal")}</section>
<section><h2>Records by filing year</h2>{html_bars(report["by_filing_year"],"filing_year")}</section></div>
<section><h2>Monthly movements</h2>{html_bars(report["monthly_movements"],"month")}<p>Unknown dates are shown separately; absent months are not inferred as zero.</p></section>
<section><h2>Records by tribunal, class and filing year</h2>{html_table(["tribunal","class_code","filing_year","count"],report["by_tribunal_class_year"])}</section>
<section><h2>Data quality</h2>{html_table(["metric","count"],[{"metric":k,"count":v} for k,v in sorted(q.items())])}</section>
<footer>Input SHA-256: {escape(report["input_sha256"])} · No personal data · No deadline inference</footer>
</main></body></html>
"""


def export(report, output, force=False):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any((output / file).is_symlink() for file in FILES):
        raise InputError("Refusing to write through a symbolic link.")
    if not force and any((output / file).exists() for file in FILES):
        raise InputError("Output report exists; choose another output folder or explicitly use --force.")
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+"\n", encoding="utf-8")
    csv_file(output / "cases_by_group.csv", ["tribunal","class_code","filing_year","count"], report["by_tribunal_class_year"])
    csv_file(output / "monthly_movements.csv", ["month","count"], report["monthly_movements"])
    csv_file(output / "quality.csv", ["metric","count"], [{"metric":k,"count":v} for k,v in sorted(report["quality"].items())])
    (output / "dashboard.html").write_text(render_dashboard(report), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Offline DataJud-shaped synthetic metadata analyzer")
    parser.add_argument("--input", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--force", action="store_true", help="Replace the named generated report files in output.")
    args = parser.parse_args()
    try:
        data, digest = load_fixture(args.input)
        report = analyze(data, digest)
        export(report, args.output, args.force)
        print(f"Generated {len(FILES)} synthetic reports. Accepted records: {report['quality']['accepted_unique_records']}.")
    except (InputError, OSError) as exc:
        # Erros de validação são genéricos e não reproduzem valores recebidos.
        message = str(exc) if isinstance(exc, InputError) else "Unable to read or write local report files."
        print(message, file=sys.stderr)
        raise SystemExit(2)
