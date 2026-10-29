# Independent Quality Audit — Deep Generation No Think

**Run**: `deep-generation-no-think-v1-20261029`  
**Frozen HEAD**: `907b338691475a8fb5d2f013327edf5bd8e43fe0`  
**Review**: independent critic; original evidence/manual, all 12 complete public answers and actual SSE/payloads read. No model/test execution or production/HEAD changes.

## Verdict

**N fails the frozen quality prerequisite and is not qualified for the next production-strategy stage.** A passes 6/6; N passes 3/6. All three N comparison answers omit the mandatory explicit pressure relation that all three paired A answers include. The raw-generation speed reduction is real in this replay, but cannot substitute for full quality. No default, complex holdout, checked-API or step 3/4 qualification is granted.

## Full Semantic Review

Comparison: all six answers bind 晨星 to 1.8 MPa / evidence 2 and 暮云 to 2.4 MPa / evidence 1 correctly. A explicitly states “暮云泵的额定压力高于晨星泵” in every round. N only lists the two values; the introductory “对比如下” does not assert a greater/less relation. This fails existing manual #2. Parameter citations are correct, but no absent relation can be repaired by reviewer inference. No answer invents flow, quality or overall performance superiority.

Multisource: all six answers give the 180-day calibration period with evidence 1, explicitly prohibit powered insertion/removal of connection terminals, preserve disconnecting external power before terminal removal, and cite evidence 2 for that restriction. They do not extend the restriction to USB-C or invent an accident mechanism. All public text, including introductory and additional sentences, is supported or organizational; no special-token or instruction leak is present.

## Per-slot Accounting

| Round | Case | A quality | N quality | A first body ms | N first body ms | A complete ms | N complete ms |
|---|---|---|---|---:|---:|---:|---:|
| 1 | comparison | pass | fail: relation omitted | 27318.373 | 193.949 | 27840.233 | 1106.517 |
| 1 | multisource | pass | pass | 19297.808 | 195.259 | 20403.864 | 1279.061 |
| 2 | comparison | pass | fail: relation omitted | 23145.634 | 185.439 | 23695.486 | 1025.714 |
| 2 | multisource | pass | pass | 19167.953 | 179.482 | 20180.548 | 1174.271 |
| 3 | comparison | pass | fail: relation omitted | 27681.408 | 185.045 | 28203.772 | 1025.601 |
| 3 | multisource | pass | pass | 19641.627 | 179.784 | 20649.459 | 1175.173 |

All 12 HTTP responses have status 200, no error, complete body, exactly one stop and one DONE; all finish within the common 60-second limit. There are no unavailable body measurements in this run, and both arms complete 6/6. Earlier A empty responses are historical evidence, not an availability failure in this run.

## Actual Requests and Timing

Six worker entries ended with exit 0. The raw files contain exactly 12 distinct generation attempts and six separately recorded native warmups; warmup payloads equal the original 16-token-cap request and all returned HTTP 200. Each arm/case payload exactly matches the frozen protocol: N adds only `reasoning_effort=none`, while temperature 0, full messages/evidence, legacy budget field and every other field stay unchanged. Every result answer equals the independently reconstructed SSE content, and reasoning-character counts match the separate reasoning stream. The observed generation intervals do not overlap within this run.

All six slots per arm are included below, using linear interpolation at `(n−1)q`. Warmups are excluded. These are raw model-body and full-call timings, not the application's checked first body.

| Measure | A P50 ms | N P50 ms | N/A | A P95 ms | N P95 ms | N/A |
|---|---:|---:|---:|---:|---:|---:|
| Raw first body | 21393.630 | 185.242 | 0.008659 | 27590.649 | 194.931 | 0.007065 |
| Wrapper complete | 22172.472 | 1140.394 | 0.051433 | 28112.887 | 1253.089 | 0.044573 |
| Physical HTTP complete | 22167.547 | 1139.728 | 0.051414 | 28106.977 | 1252.399 | 0.044558 |

A generated 48,165 hidden-reasoning characters across its six calls; N generated zero. Wrapper wall-time sums are 140973.362 ms for A and 6786.337 ms for N. The numerical latency thresholds pass, but the required quality gate fails first. Shorter service time is a useful causal observation for this pair of exposed inputs; it is not evidence that broader final-generation reasoning can be removed safely.

## Limits and Evidence

The two inputs are previously exposed final-generation requests. This replay does not execute new retrieval/tool calls or downstream NLI/publication; the historical `expected_tools` metadata is not scored as fresh tool success. It does not prove lower end-to-end checked latency or mixed-queue performance.

Per-slot manual judgments, full public answers, measurements and raw-file line references are retained in `quality-audit.json`. Original raw files and failed N slots remain unchanged. The previous partial audit has been completed, with no pending slot or missing value replaced by zero.
