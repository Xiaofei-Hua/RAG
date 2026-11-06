# Code Validation

## Red and Green
- Unit workflow red: 2 failed, 3 passed. Actual sync/async retrieval retained unrelated third source.
- JSON/SSE E2E red: 2 failed. Public sources and model context still included third source.
- First green: 15 passed; expanded selection/retrieval/comparison/API matrix: 88 passed, one existing jieba warning.
- Independent experiment flag: 1 failed (missing mapping) → all 5 control experiment tests passed.
- Ruff check and format check: all six edited Python files passed.

## Final Matrix
Command: PATH includes uv; EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false TMPDIR/TMP/TEMP=/tmp uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q --tb=short.

Executed in a separate local-network namespace with no Ollama service: 2640 passed, 7 failed, 6 skipped, 3 existing warnings, 174.32s. Original log retained. Five dependency-routing failures were the inherited host proxy refusing connections inside this namespace; one HTTP-table failure was the new worktree lacking the existing web/dist; one benchmark failure detected source changes while the main thread was adding the experiment flag. These are not selection behavior failures and are not erased.

Cleared proxy variables for the test subprocess, linked the already-built original web/dist, stopped all tracked-file edits, then reran affected files/tests: test_ci_dependency_routing.py, test_wsl_deployment_contract.py::test_wsl_guide_http_table_exactly_matches_openapi, test_benchmark_matrix_child_e2e.py. **18 passed in 12.68s**, covering all seven failures. No business-code adjustment, no additional full-matrix rerun. All collected applicable matrix tests now have passing evidence; six existing real-backend-dependent skips remain unclaimed. No frontend code changed.

## Review and Limits
Independent code critic/defender: no new blocking finding. F-CSS-01 is implemented and directly regression tested; fix commit recorded in tracking after commit. Selection remains default false. Mocked E2E verifies call count and real adapter wiring, not real-model quality. Exposed twelve-case golden preserves conflicting/partial/missing data and unsupported extra obligations; it is not holdout evidence.
