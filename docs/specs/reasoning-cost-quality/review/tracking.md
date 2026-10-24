# Review Tracking

| Finding | Severity | Requirement | Decision | Design | Fix commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-RCQ-01 | High | REQ-002/004 | accepted | v2/v3 finite confidence + literal optional decision | pending | red: direct positive 4 failures; green 54 tests incl real JSON/SSE and unknown judge | test_direct_retrieval_dispatch.py; test_intent_retrieval_decision.py; test_direct_retrieval_e2e.py | open until commit |
| F-RCQ-02 | Medium | REQ-005/006 | accepted | v2 per-case known→unknown, v3 actual utility negatives | pending results | per-case public comparison pending | offline report + intent negatives | open |

v3 两名独立评审均 accepted，无新增未缓解 C/H。默认 tools 含 utility 由进程内 E2E 实测发现并修订；不能宣称 v2 已在真实部署省调用。
