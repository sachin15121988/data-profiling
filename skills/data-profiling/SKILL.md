---
name: data-profiling
description: Profile CSV, TSV, Excel, Parquet or JSON data files for enterprise data engineering projects. Reports column types, null rates, distinct counts, outliers, duplicates, mixed types and other quality findings as a shareable HTML report plus Markdown summary. Use when the user asks to profile, explore, assess the quality of, or summarize a dataset or data file.
---

# Data profiling

Use the bundled tool `tools/profile_data.py` (relative to the plugin root) to profile files. Do not
write ad-hoc profiling code unless the tool fails and the failure is explained to the user.

## Steps

1. **Locate the input files.** Ask the user for paths if they are not given. Never upload the files
   or their contents to any external service. Everything runs locally.
2. **Check dependencies.** Run `python3 -c "import pandas"`. If it fails, tell the user to run
   `pip install -r tools/requirements.txt` and stop until they confirm.
3. **Run the profiler** with a fresh output folder per dataset batch:
   ```
   python3 tools/profile_data.py <file1> <file2> --out profile_reports/<short-name>-<yyyymmdd>
   ```
   Add `--sample-rows 500000` for very large files.
4. **Read `summary.md`** in the output folder. For detail, read `profile.json`. Do not read the
   HTML file, since it is for humans.
5. **Report back** using the output contract below. Quote the real findings. Do not invent statistics.
6. **Suggest next steps** (cast types, dedupe, add validation rules, check keys). Do not change or
   transform the data unless the user asks.

## Output contract

Respond with these sections, in this order:

1. **Overview**: per file or sheet: rows, columns, duplicate rows.
2. **Critical findings**: empty columns, duplicate rows, identifier columns with duplicates or nulls,
   non-parseable values in typed columns.
3. **Warnings**: high null rates, outliers, mixed types, numbers or dates stored as text,
   whitespace, invalid emails, inconsistent boolean encodings, constant columns.
4. **Column notes**: a short table of inferred type and key stats for the important columns.
5. **Recommended next steps**: specific, prioritized actions.
6. **Artifacts**: the paths to `report.html`, `summary.md` and `profile.json`.

## Notes

- Inferred types are heuristics. Say so when a type looks wrong, and mention the column and the
  evidence.
- Excel files produce one dataset per sheet. Name them in the output as `file / sheet`.
- If a file fails to load, list it under the errors and continue with the others.
