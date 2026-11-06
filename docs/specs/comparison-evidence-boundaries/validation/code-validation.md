# Code Validation

- Initial red: 6 failed, 8 passed, four reproduced causes.
- First directed matrix: 203 passed, 3 known warnings.
- Independent F-CEB-01 reproduction: 1 failed; scoped fix and related directed matrix: 81 passed, 1 known warning.
- Full matrix v1 stopped after 7 missing-subprocess-PATH failures and 11 expected shared-prompt golden differences: 18 failed/750 passed/2 skipped. Logs retained.
- Full matrix v2, explicit local uv PATH and reviewed shared golden update: **2617 passed, 6 skipped, 3 known warnings**, 510.93s.
- Ruff check + format check: passed, 8 files.
- No frontend changed; Playwright not applicable.

## Commands
PATH=/home/outsiderzz/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short --maxfail=1

Directed commands and individual failure traces are retained in code-validation.tar.gz. Golden diff adds only the reviewed evidence-language/conversion instruction to Fast rule and two Deep rendered messages. No scoring or answer expectations were weakened. Real model quality is not inferred from these tests.
