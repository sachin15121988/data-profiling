#!/usr/bin/env python3
"""Profile tabular data files and write a shareable report.

Outputs (in --out folder):
  report.html   self-contained visual report (open in any browser, no internet needed)
  summary.md    short Markdown summary (paste into Confluence, Teams, Slack, email)
  profile.json  machine-readable profile (input for future validation / DQ agents)

Supported inputs: .csv .tsv .txt .parquet .xlsx .xls .json .jsonl

Examples:
  python profile_data.py ../samples/sample_customers.csv
  python profile_data.py data/*.csv data/*.xlsx --out reports/run_01
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import pandas as pd

TOOL_VERSION = "0.2.0"
SCHEMA_VERSION = "1.0.0"    # version of the profile.json contract, see docs/profile.schema.json
SAMPLE_VALUES = 5          # example values shown per column
TOP_VALUES = 10            # most frequent values shown per column
HIGH_NULL_PCT = 20.0       # flag columns with at least this % nulls
TYPE_THRESHOLD = 0.95      # share of values that must parse to treat text as numeric/date
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
ID_NAME_HINTS = ("id", "_key", "uuid", "guid")
BOOL_STRINGS = {"true", "false", "yes", "no", "y", "n", "t", "f"}
TEXT_KINDS = {"text", "categorical", "boolean", "numeric_as_text", "datetime_as_text"}


# --------------------------------------------------------------------------- load
def load_files(path: Path) -> dict[str, pd.DataFrame]:
    """Return {dataset_name: DataFrame}. Excel workbooks give one dataset per sheet."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return {path.stem: pd.read_csv(path, low_memory=False)}
    if suffix in {".tsv", ".txt"}:
        return {path.stem: pd.read_csv(path, sep="\t", low_memory=False)}
    if suffix == ".parquet":
        return {path.stem: pd.read_parquet(path)}
    if suffix in {".xlsx", ".xls"}:
        return {f"{path.stem} / {sheet}": df for sheet, df in pd.read_excel(path, sheet_name=None).items()}
    if suffix in {".json", ".jsonl"}:
        return {path.stem: pd.read_json(path, lines=(suffix == ".jsonl"))}
    raise ValueError(f"unsupported file type '{suffix}'")


# --------------------------------------------------------------------- type logic
def infer_kind(s: pd.Series) -> str:
    """Logical type: boolean, numeric, datetime, numeric_as_text, datetime_as_text,
    categorical, text, or empty."""
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    non_null = s.dropna()
    if non_null.empty:
        return "empty"
    sample = non_null.astype(str).str.strip().head(1000)
    lowered = set(sample.str.lower().unique())
    if len(lowered) <= 2 and lowered <= BOOL_STRINGS:
        return "boolean"
    if pd.to_numeric(sample, errors="coerce").notna().mean() >= TYPE_THRESHOLD:
        return "numeric_as_text"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    if parsed.notna().mean() >= TYPE_THRESHOLD:
        return "datetime_as_text"
    distinct = non_null.nunique()
    if distinct <= 20 or 100 * distinct / len(non_null) <= 50:
        return "categorical"
    return "text"


# ------------------------------------------------------------------ column profile
def profile_column(name, s: pd.Series, n_rows: int) -> dict:
    kind = infer_kind(s)
    nulls = int(s.isna().sum())
    non_null = s.dropna()
    n_non_null = len(non_null)
    try:
        distinct = int(non_null.nunique())
    except TypeError:  # unhashable cells such as nested lists
        non_null = non_null.astype(str)
        distinct = int(non_null.nunique())
    null_pct = round(100 * nulls / n_rows, 2) if n_rows else 0.0
    distinct_pct = round(100 * distinct / n_non_null, 2) if n_non_null else 0.0

    prof = {
        "name": str(name),
        "dtype": str(s.dtype),
        "inferred_type": kind,
        "rows": n_rows,
        "nulls": nulls,
        "null_pct": null_pct,
        "distinct": distinct,
        "distinct_pct": distinct_pct,
        "sample_values": [str(v) for v in non_null.head(SAMPLE_VALUES).tolist()],
        "stats": {},
        "top_values": [],
        "issues": [],
        "notes": [],
    }
    stats, issues, notes = prof["stats"], prof["issues"], prof["notes"]

    if n_non_null and kind in {"numeric", "numeric_as_text"}:
        num_all = pd.to_numeric(non_null, errors="coerce").astype(float)
        bad = int(num_all.isna().sum())
        infinite = int(num_all.isin([float("inf"), float("-inf")]).sum())
        num = num_all.replace([float("inf"), float("-inf")], float("nan")).dropna()
        if bad:
            issues.append(f"{bad:,} non-numeric values in a numeric column")
        if infinite:
            issues.append(f"{infinite:,} infinite values (inf / -inf)")
        if len(num):
            q1, med, q3 = (float(v) for v in num.quantile([0.25, 0.5, 0.75]))
            iqr = q3 - q1
            outliers = int(((num < q1 - 1.5 * iqr) | (num > q3 + 1.5 * iqr)).sum())
            stats.update(
                min=float(num.min()), max=float(num.max()), mean=round(float(num.mean()), 4),
                std=round(float(num.std()), 4), p25=q1, median=med, p75=q3,
                zeros=int((num == 0).sum()), negatives=int((num < 0).sum()),
                outliers_iqr=outliers,
            )
            if outliers:
                issues.append(f"{outliers:,} outliers outside IQR fences")
        if kind == "numeric_as_text":
            issues.append("Numbers stored as text: cast to numeric type")

    elif n_non_null and kind in {"datetime", "datetime_as_text"}:
        if kind == "datetime":
            dates = non_null
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                dates = pd.to_datetime(non_null.astype(str).str.strip(), errors="coerce", format="mixed")
            bad = int(dates.isna().sum())
            if bad:
                issues.append(f"{bad:,} values are not parseable as dates")
            issues.append("Dates stored as text: cast to date type")
            dates = dates.dropna()
        if len(dates):
            stats.update(min=str(dates.min()), max=str(dates.max()))

    elif n_non_null and kind in TEXT_KINDS:
        str_vals = non_null.astype(str)
        lengths = str_vals.str.len()
        stats.update(min_length=int(lengths.min()), max_length=int(lengths.max()),
                     avg_length=round(float(lengths.mean()), 1))
        ws = int((str_vals != str_vals.str.strip()).sum())
        if ws:
            issues.append(f"{ws:,} values have leading/trailing whitespace")
        lowered = set(str_vals.str.strip().str.lower().unique())
        if len(lowered) > 2 and lowered <= BOOL_STRINGS:
            issues.append(f"Inconsistent boolean encodings: {', '.join(sorted(lowered))}")
        if "email" in str(name).lower():
            bad = int((~str_vals.str.match(EMAIL_PATTERN)).sum())
            if bad:
                issues.append(f"{bad:,} values are not valid email format")
        numeric_share = float(pd.to_numeric(str_vals, errors="coerce").notna().mean())
        if 0.5 <= numeric_share < TYPE_THRESHOLD:
            issues.append(f"Mixed types: {numeric_share:.0%} of values look numeric")
        vc = str_vals.value_counts().head(TOP_VALUES)
        prof["top_values"] = [[str(k), int(v), round(100 * v / n_rows, 2)] for k, v in vc.items()]


    # ------------------------------------------------------- generic findings
    if n_rows and nulls == n_rows:
        issues.append("Column is entirely empty")
    elif null_pct >= HIGH_NULL_PCT:
        issues.append(f"High null rate ({null_pct:.1f}%)")
    if n_non_null > 1 and distinct == 1:
        issues.append("Constant column (single value)")
    lname = str(name).lower()
    if any(h in lname for h in ID_NAME_HINTS):
        if nulls:
            issues.append("Identifier-like column contains nulls")
        if n_non_null and distinct < n_non_null:
            issues.append(f"Identifier-like column has repeated values ({n_non_null - distinct:,} repeats)")
    if n_non_null > 1 and nulls == 0 and distinct == n_non_null:
        notes.append("Unique on every row: candidate key")
    return prof


# ----------------------------------------------------------------- dataset profile
def profile_dataset(name: str, df: pd.DataFrame) -> dict:
    n_rows = len(df)
    columns = [profile_column(col, df.iloc[:, i], n_rows) for i, col in enumerate(df.columns)]
    try:
        dup = int(df.duplicated().sum())
    except TypeError:
        dup = None
    issues = []
    if n_rows == 0:
        issues.append("Dataset has no rows")
    unnamed = [str(c) for c in df.columns if str(c).startswith("Unnamed:")]
    if unnamed:
        issues.append(f"{len(unnamed)} unnamed column(s): often a leftover index from an export")
    if dup and n_rows:
        issues.append(f"{dup:,} fully duplicated rows ({100 * dup / n_rows:.1f}%)")
    return {
        "name": name,
        "rows": n_rows,
        "columns_count": int(df.shape[1]),
        "memory_mb": round(float(df.memory_usage(deep=True).sum()) / 1024 ** 2, 3),
        "duplicate_rows": dup,
        "dataset_issues": issues,
        "column_names": [str(c) for c in df.columns],
        "columns": columns,
        "preview": [[str(v) for v in row] for row in df.head(5).itertuples(index=False)],
    }


def all_issues(d: dict) -> list[tuple[str, str]]:
    out = [("dataset", i) for i in d["dataset_issues"]]
    out += [(c["name"], i) for c in d["columns"] for i in c["issues"]]
    return out


# ------------------------------------------------------------------------ renderers
def esc(x) -> str:
    return html.escape(str(x))


def fmt_num(v) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return esc(v)


def html_table(headers, rows) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def column_detail(c: dict) -> str:
    stats_html = ""
    if c["stats"]:
        stats_html = html_table(["Statistic", "Value"], [[k, fmt_num(v)] for k, v in c["stats"].items()])
    bars = ""
    for value, count, pct in c["top_values"]:
        bars += (f'<div class="bar"><span>{esc(value[:40])}</span>'
                 f'<span class="bt"><i style="width:{min(pct, 100):.1f}%"></i></span>'
                 f'<span class="muted">{count:,} ({pct:.1f}%)</span></div>')
    notes = "".join(f'<li class="note">{esc(n)}</li>' for n in c["issues"] + c["notes"])
    return (f'<details><summary><b>{esc(c["name"])}</b> <span class="tag">{esc(c["inferred_type"])}</span> '
            f'<span class="muted">dtype {esc(c["dtype"])}</span></summary>'
            f'<ul class="issues">{notes}</ul>{stats_html}'
            + (f'<h4>Top values</h4>{bars}' if bars else '') + '</details>')


def render_html(run: dict) -> str:
    toc, sections = [], []
    for idx, d in enumerate(run["datasets"]):
        anchor = f"ds{idx}"
        toc.append(f'<a href="#{anchor}">{esc(d["name"])}</a>')
        issues = all_issues(d)
        n_cols_flagged = sum(1 for c in d["columns"] if c["issues"])
        cards = "".join(
            f'<div class="card"><b>{v}</b><span>{esc(k)}</span></div>' for k, v in [
                ("Rows", f'{d["rows"]:,}'),
                ("Columns", d["columns_count"]),
                ("Duplicate rows", "n/a" if d["duplicate_rows"] is None else f'{d["duplicate_rows"]:,}'),
                ("Columns flagged", n_cols_flagged),
                ("Findings", len(issues)),
                ("Memory", f'{d["memory_mb"]} MB'),
            ])
        findings = "".join(f'<li><b>{esc(col)}:</b> {esc(msg)}</li>' for col, msg in issues) \
            or '<li class="note">No findings.</li>'
        col_rows = "".join(
            f'<tr><td><b>{esc(c["name"])}</b></td><td><span class="tag">{esc(c["inferred_type"])}</span></td>'
            f'<td>{c["nulls"]:,} ({c["null_pct"]:.1f}%)</td><td>{c["distinct"]:,}</td>'
            f'<td class="muted">{esc(", ".join(c["sample_values"])[:90])}</td></tr>'
            for c in d["columns"])
        details = "".join(column_detail(c) for c in d["columns"])
        sections.append(f"""
<section id="{anchor}">
  <h2>{esc(d["name"])}</h2>
  <div class="cards">{cards}</div>
  <h3>Findings</h3><ul class="issues">{findings}</ul>
  <h3>Column summary</h3>
  <div class="scroll"><table><thead><tr><th>Column</th><th>Type</th><th>Nulls</th>
  <th>Distinct</th><th>Examples</th></tr></thead><tbody>{col_rows}</tbody></table></div>
  <h3>Column details</h3>{details}
  <h3>Preview (first 5 rows)</h3>
  <div class="scroll">{html_table(d["column_names"], d["preview"])}</div>
</section>""")

    errors = ""
    if run["errors"]:
        errors = "<h2>Files that could not be read</h2><ul class='issues'>" + "".join(
            f'<li><b>{esc(e["file"])}</b>: {esc(e["error"])}</li>' for e in run["errors"]) + "</ul>"

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Data profile report</title>
<style>{CSS}</style></head>
<body><main>
<h1>Data profile report</h1>
<p class="muted">Generated {esc(run["generated_at"])} · profiler v{esc(run["tool_version"])} · {len(run["datasets"])} dataset(s)</p>
<nav>{"".join(toc)}</nav>
{"".join(sections)}
{errors}
</main></body></html>"""


CSS = """
:root{--bg:#f6f7f9;--fg:#1d2330;--muted:#6b7280;--card:#fff;--line:#e3e6ec;--accent:#2563eb;
--warn:#b45309;--warnbg:#fef3c7;--tag:#e0e7ff;--tagfg:#3730a3}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0f1115;--fg:#e6e8ec;
--muted:#9aa3b2;--card:#171a21;--line:#2a2f3a;--accent:#60a5fa;--warn:#fbbf24;--warnbg:#3b2f10;
--tag:#1e2a4a;--tagfg:#bfdbfe}}
body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:1100px;margin:0 auto;padding:24px 16px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:21px;margin:36px 0 12px;border-bottom:1px solid var(--line);padding-bottom:6px}
h3{font-size:16px;margin:24px 0 8px}h4{font-size:14px;margin:14px 0 6px;color:var(--muted)}
.muted{color:var(--muted);font-size:13px}
nav a{margin-right:14px;color:var(--accent)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card b{display:block;font-size:20px}.card span{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
table{width:100%;border-collapse:collapse;background:var(--card);font-size:14px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-weight:600;color:var(--muted)}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:10px}
.tag{background:var(--tag);color:var(--tagfg);border-radius:6px;padding:1px 7px;font-size:12px}
.issues{list-style:none;padding:0;margin:0}
.issues li{background:var(--warnbg);border-left:3px solid var(--warn);padding:6px 10px;margin:4px 0;border-radius:4px;font-size:14px}
.issues li.note{background:var(--card);border-left-color:var(--accent)}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:8px 0}
summary{cursor:pointer}
.bar{display:grid;grid-template-columns:minmax(100px,240px) 1fr 140px;gap:8px;align-items:center;font-size:13px;margin:4px 0}
.bt{background:var(--line);height:10px;border-radius:5px;overflow:hidden}.bt i{display:block;height:100%;background:var(--accent)}
@media (max-width:600px){.bar{grid-template-columns:1fr}}
"""


def render_markdown(run: dict) -> str:
    lines = ["# Data profile summary",
             f"Generated {run['generated_at']} · profiler v{run['tool_version']}", ""]
    for d in run["datasets"]:
        dup = "n/a" if d["duplicate_rows"] is None else f"{d['duplicate_rows']:,}"
        lines += [f"## {d['name']}", f"- Rows: {d['rows']:,}", f"- Columns: {d['columns_count']}",
                  f"- Duplicate rows: {dup}", "",
                  "| Column | Type | Nulls % | Distinct | Findings |", "|---|---|---|---|---|"]
        for c in d["columns"]:
            notes = "; ".join(c["issues"] + c["notes"]).replace("|", "\\|") or "-"
            lines.append(f"| {c['name']} | {c['inferred_type']} | {c['null_pct']} | {c['distinct']:,} | {notes} |")
        lines += ["", "**Dataset findings:** " + ("; ".join(d["dataset_issues"]) or "none"), ""]
    if run["errors"]:
        lines += ["## Files that could not be read"] + [f"- {e['file']}: {e['error']}" for e in run["errors"]]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Profile data files into an HTML/Markdown/JSON report.")
    ap.add_argument("files", nargs="+", help="input files (csv, tsv, txt, parquet, xlsx, json, jsonl)")
    ap.add_argument("--out", default="profile_reports", help="output folder (default: profile_reports)")
    ap.add_argument("--sample-rows", type=int, default=None,
                    help="profile only the first N rows (for very large files)")
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    datasets, errors = [], []
    for f in args.files:
        path = Path(f)
        try:
            for name, df in load_files(path).items():
                if args.sample_rows:
                    df = df.head(args.sample_rows)
                datasets.append(profile_dataset(name, df))
                print(f"profiled {name}: {len(df):,} rows x {df.shape[1]} cols")
        except Exception as exc:  # keep going so one bad file doesn't stop the batch
            errors.append({"file": str(path), "error": str(exc)})
            print(f"[error] {path}: {exc}", file=sys.stderr)

    run = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
        "datasets": datasets,
        "errors": errors,
    }
    (out / "profile.json").write_text(json.dumps(run, indent=2, default=str), encoding="utf-8")
    (out / "report.html").write_text(render_html(run), encoding="utf-8")
    (out / "summary.md").write_text(render_markdown(run), encoding="utf-8")

    n_findings = sum(len(all_issues(d)) for d in datasets)
    print(f"\nDone: {len(datasets)} dataset(s), {n_findings} finding(s), {len(errors)} error(s)")
    print(f"Report:  {(out / 'report.html').resolve()}")
    print(f"Summary: {(out / 'summary.md').resolve()}")
    return 0 if datasets and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
