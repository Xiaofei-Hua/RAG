# Cold Selection Results

S三次回答均完成全部原义务，独立两方均3/3语义PASS：两方85Pa、原0.52m³/s到1872m³/h、1872>1656与210W>185W、正文引用/英语，且无第三对象身份错归。自动选择依据现有typed+witness与已知score，而非manual指定源。实际请求只改变证据块。

后发现另一用户任务从15:05:28运行全量测试，并从15:05:55调用主Ollama，与S15:07重叠。因此**独占前提不满足、完整协议不能记PASS**；4.328/4.446/4.797s仅共享资源原始记录，不能用作干净性能证据。实际payload、权重未变，3/3语义足以继续受限设计开发；真实API/耗时/默认资格必须重新冻结验证。

完整流、选择协议与资源记录见validation/cold-results/raw.tar.gz。后续改动移至隔离worktree，防止另一任务的源码编辑混入测量。


## Actual API Development U4
Frozen source/protocol 7cce7ad, original 12 exposed questions and25 documents, one actual Fast and Thinking scenario each (24 API +2 original warmups), isolated full4096GPU. Raw answers/HTTP/inputs/receipts archived under validation/api-development-results/raw.tar.gz.

Independent material review: **Fast12/12 PASS, Thinking8/12 PASS**. Fast cp01 now preserves both attributes, conversion/ordering,85Pa and source identities without third-entity alias. Six Fast complete plans use zero generation; six use one actual generation.

Thinking cp02/cp06 retain facts/conditions but omit explicit recorded-value ordering. cp11 has relevant numeric+explicit-missing records and accepted retrieval, but grade says no then rewrite has two60s HTTP timeouts and one cancellation until180s work budget, producing only a safe limit notice. The notice arrival is not a useful answer TTFT. cp12 actually generates0.375×3600=2700 and wrong greater-than; NLI even accepts the arithmetic claim but rejects another relation, aggregate5/7=.714 still allows the wrong body. This is real user harm, not mere internal score disagreement. These4 FAILs remain U4 FAIL. Bilingual heading(cp04)/derived internal marker(cp07 Fast) are presentation issues with intact required facts, not expanded correctness gates.

The next bounded fix reuses existing deterministic relevance/complete comparison logic in Thinking (control-call-cost REQ009–011). No default enabled and no U4 overall promotion claimed. New independently authored8 questions have not been read by the main thread; this12-question panel is development only.
