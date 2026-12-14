# Third-party notices

This project does not copy any third-party code. It imports these libraries at runtime, as listed in
[tools/requirements.txt](tools/requirements.txt). Each library keeps its own license.

| Library | Used for | License | Checked |
|---|---|---|---|
| pandas | Loading and profiling tables | BSD-3-Clause | Installed metadata (3.1.2) |
| openpyxl | Excel input (.xlsx) | MIT | PyPI metadata (3.1.5) |
| pyarrow | Parquet input | Apache-2.0 | Installed metadata (26.0.1) |
| numpy (pandas dependency) | Numeric work | BSD-3-Clause, plus other permissive licenses | Installed metadata (2.5.5) |

All of these are permissive licenses, compatible with the MIT license in [LICENSE](LICENSE).
Re-check the table when requirements change.
