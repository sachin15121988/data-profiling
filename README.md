# Data Profiler — agent, skill and plugin prototype

A team-shareable data profiling tool for enterprise data engineering. You give it data files
(CSV, TSV, Excel, Parquet, JSON). It returns an HTML report, a Markdown summary and a JSON profile.
The same logic is exposed three ways: a CLI tool, a Claude skill, and a Claude subagent. All three
are packaged as one Claude Code plugin.

## 1. Layered design

Build the bottom layer once. Everything above it reuses it.

```
┌──────────────────────────────────────────────────────────────┐
│ Plugin (.claude-plugin/plugin.json)  ← what the team installs │
│   ├─ Skill   skills/data-profiling/SKILL.md   (when/how to use)│
│   ├─ Agent   agents/data-profiling-agent.md   (autonomous run)│
│   └─ Tools   tools/profile_data.py            (deterministic)  │
├──────────────────────────────────────────────────────────────┤
│ Contract  profile.json  (stable schema, versioned)            │
│           → future agents read this, never the raw data       │
├──────────────────────────────────────────────────────────────┤
│ Engine    pandas: load → infer types → profile → findings     │
└──────────────────────────────────────────────────────────────┘
```

Why this split:

- **Tool (deterministic code)** does the math. The same input always gives the same numbers, so
  results are auditable and testable.
- **Skill** tells Claude when to use the tool and how to explain results. It holds the team's
  conventions (the output contract, what counts as critical).
- **Agent** runs the whole job on its own and returns a finished summary. Use it for multi-file
  batches.
- **profile.json** is the hand-off point to future agents. Every later agent consumes this
  contract, so the agents stay decoupled.

## 2. What the profiler checks today

| Area | Checks |
|---|---|
| Dataset | rows, columns, memory, fully duplicated rows, unnamed index columns, empty dataset |
| Type inference | native type vs. logical type: numbers stored as text, dates stored as text, boolean-like text, categorical vs. free text |
| Completeness | null count and %, entirely empty column, high null rate (≥20%) |
| Uniqueness | distinct count and %, constant column, candidate key (unique on every row), identifier columns with nulls or repeats |
| Numeric | min, max, mean, std, quartiles, zeros, negatives, IQR outliers, infinite values, non-numeric junk |
| Text | length stats, leading/trailing whitespace, email format (columns named *email*), mixed numeric/text values, top values |
| Dates | min and max, unparseable values |
| Consistency | inconsistent boolean encodings (e.g. `Y`, `N`, `yes`) |

Sample data for testing: `samples/sample_customers.csv` contains 30 rows with planted problems.
The profiler flags 9 findings on it. Use it to check the tool before you point it at real data.

## 3. Roadmap: the future agent family

Each agent below reads `profile.json` or writes its own contract, so each can be built and tested
independently.

| Agent | Input | Output | Built on |
|---|---|---|---|
| **Data profiling** (today) | raw files | profile.json, report | `profile_data.py` |
| **Data validation** | profile.json + rule set (YAML) | pass/fail per rule, violations sample | Great Expectations or custom rules |
| **Data quality** | profile.json + history | DQ score, trend, owner-routed issues | validation results over time |
| **Data model** | profile.json + business description | star/snowflake model draft, keys, relationships | profiling key and join evidence |
| **Data transformation** | model + mapping spec | dbt/SQL/PySpark code, tests | model contract |
| **Data deployment** | code + environment config | PR, pipeline run, promotion log | Git + CI/CD (Azure DevOps / GitHub Actions) |
| **Data monitoring** | scheduled profile runs | drift alerts (null spikes, schema change, volume drop) | profile.json diff over time |

Build order we recommend: profiling → validation → monitoring (reuses profiles) → model →
transformation → quality → deployment. Deployment touches production, so build it last and keep a
human approval gate.

## 4. Team rollout plan

1. **Pilot (1–2 weeks):** 3–5 people run the tool on their own data using `docs/TEAM_TEST_GUIDE.md`.
   Collect feedback in a shared sheet: what was wrong, what was missing, what was slow.
2. **Harden:** fix false positives, add the checks the team asked for, add tests for each type rule.
3. **Package:** publish the plugin to the team's Git repo, then install it with
   `claude plugin install <repo>` (check the current command with `claude --help`).
4. **Govern:** agree on rules for where profile outputs are stored and which data can go through a
   Claude session, following your data-classification policy.

## 5. Data handling

- Everything runs locally. The tool reads files from disk and writes reports next to them.
- Do not put personal or regulated data in the samples folder. Profile sensitive files only where
  your policy allows Claude sessions to read them.
- Reports include sample values (5 per column) and top values. Treat report folders as sensitive
  when the source data is.
