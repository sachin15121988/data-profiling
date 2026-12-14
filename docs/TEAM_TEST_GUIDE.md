# Data Profiler — team test guide

Thanks for testing this. The goal is to find what's wrong or missing before we build more on it.
Expect 30–45 minutes. Please don't use real customer data unless your data policy allows it.

## Step 0 — What you need

- Python 3.10 or newer (`python3 --version`)
- Claude Code installed, if you want to try the skill and agent (optional for Step 2)
- The `data-profiler` folder from the team share

## Step 1 — Install

```bash
cd data-profiler
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r tools/requirements.txt
```

## Step 2 — Run it on the sample file

```bash
python tools/profile_data.py samples/sample_customers.csv --out reports/my_test
```

Open `reports/my_test/report.html` in a browser. Then check:

- [ ] Did it flag the invalid email (`meera.nair@example`)?
- [ ] Did it flag the age outliers (`250` and `-3`)?
- [ ] Did it flag numbers or dates stored as text, and the `inf` value in `annual_income`?
- [ ] Did it flag the inconsistent boolean encodings in `is_active`?
- [ ] Did it flag the high null rate in `phone`?
- [ ] Does the page look right at phone width and in dark mode?

Missed something? Note it. False alarm? Note it too.

## Step 3 — Run it on your own data

Pick one file you know well, ideally 1–5 MB, and run:

```bash
python tools/profile_data.py path/to/your_file.csv --out reports/my_real_test
```

Then answer these questions in the feedback form (Step 5):

1. Did it finish? If not, paste the error message (remove any real values).
2. Does each finding match what you know about the data? Which were wrong?
3. What did it miss that you'd have expected to see?
4. Which column types were wrong?
5. Would you share `summary.md` with a colleague as-is? If not, what would you change?

## Step 4 — Try it through Claude Code (optional)

Open Claude Code in the `data-profiler` folder and type:

```
Profile samples/sample_customers.csv and give me the findings in the team format.
```

Claude should use the `data-profiling` skill, run the tool and report back in the output contract
(Overview, Critical findings, Warnings, Column notes, Next steps, Artifacts). Note if it:

- ran the tool, or wrote its own code instead
- skipped a section
- invented numbers that aren't in the report

## Step 5 — Send feedback

Use this template (copy into a message or a shared doc):

```
Name / role:
Files tested (describe, no real values):
Ran Step 2? (yes/no)  Ran Step 3? (yes/no)  Ran Step 4? (yes/no)
Works as expected:
Wrong findings (false positives):
Missed findings (false negatives):
Wrong column types:
Confusing or unclear output:
Speed (rough time for your file):
Would you use it again? (yes / maybe / no) — why:
Top 3 things to change:
Attach: reports/<your_folder>/summary.md (check it has no sensitive values first)
```

## Known limitations (so you don't report them as bugs)

- Type inference is heuristic. Columns that mix meaningful codes and numbers may be mislabeled.
- Duplicate detection is exact-row only. Near-duplicates (e.g. same customer, different ID) are not
  detected yet.
- Very large files load into memory. Use `--sample-rows 500000` as a workaround.
- No database connectors yet. Export to CSV or Parquet first.
- Claude's output can vary from run to run. The tool's numbers should not.
