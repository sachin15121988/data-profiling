# Data profile summary
Generated 2026-12-14T17:35:31 · profiler v0.1.0

## sample_customers
- Rows: 30
- Columns: 11
- Duplicate rows: 0

| Column | Type | Nulls % | Distinct | Findings |
|---|---|---|---|---|
| customer_id | text | 0.0 | 30 | Unique on every row: candidate key |
| full_name | text | 0.0 | 29 | 1 values have leading/trailing whitespace |
| email | text | 0.0 | 29 | 1 values are not valid email format |
| signup_date | datetime_as_text | 0.0 | 29 | Dates stored as text: cast to date type |
| country | categorical | 0.0 | 4 | - |
| age | numeric | 0.0 | 24 | 2 outliers outside IQR fences |
| annual_income | numeric | 10.0 | 26 | 1 infinite values (inf / -inf); 2 outliers outside IQR fences |
| plan | categorical | 0.0 | 4 | 1 values have leading/trailing whitespace |
| loyalty_points | numeric | 3.33 | 28 | - |
| is_active | categorical | 0.0 | 3 | Inconsistent boolean encodings: n, y, yes |
| phone | numeric | 76.67 | 6 | High null rate (76.7%) |

**Dataset findings:** none

