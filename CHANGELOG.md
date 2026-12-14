# Changelog

Versions follow semver. `TOOL_VERSION` is the profiler release. `SCHEMA_VERSION` is the
`profile.json` contract, documented in [docs/profile.schema.json](docs/profile.schema.json).

## 0.2.0 (tool) · schema 1.0.0

- Added `schema_version` as the first key of `profile.json`. Consumers must check it before reading.
- Added the JSON Schema for `profile.json` at `docs/profile.schema.json`.
- Regenerated `reports/sample_run` with this version.
- Plugin manifest bumped to 0.2.0.

## 0.1.0 (baseline)

- Profiler for CSV, TSV, Excel, Parquet and JSON: types, nulls, distinct values, outliers, duplicates
  and text checks. Outputs `report.html`, `summary.md` and `profile.json`.
- Claude skill `data-profiling` and agent `data-profiling-agent`.
- Pilot guide in `docs/TEAM_TEST_GUIDE.md`.
- Known limitations: exact-row duplicates only; mixed date formats not flagged; `phone` inferred as
  numeric; the `is_active` message lists values that are not in the file; `profile.json` contains raw
  preview values.
