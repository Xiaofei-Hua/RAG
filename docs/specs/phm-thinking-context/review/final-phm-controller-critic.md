# Critic Report — Final PHM Controller

**Review object**: `tests/integration/_phm_final_live.py`对`final-phm-runtime.md`的实施。

**Review date**: 2026-09-16。

**Review mode**: 有界冷控制器静态实施评审；只读代码、接口源码快照与已有自检输出，不运行测试、模型、服务或下载。

## Initial Disposition

Critical 0，High 5项实施边界（既有F-06/F-07/F-08及新增F-09/F-10）。首次约1025行版本尚不能派发正式留出。主任务已收到具体修订建议并正在改动；只有后续明确版本及验证记录复核后才更新准入。

主任务提供的初版SHA为`cc8b94535c49dbd2134145f7a60db505f19a554098faebae5dd53f490ba4f91b`；本次初读期间文件已进入修订，后续观测SHA为`d7536bd5d4f107f9d4e2fd99d76b4144c389eca9e8fbe8d15e77e473a47d35f9`，不将后者当成原自检覆盖的版本。已独立读回自检日志一行passed，日志SHA为`0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`。初版自检覆盖若干样本/终态及缺record边界，没有覆盖以下全部真实控制流。

## Findings

### F-06 — Runtime hashing does not enforce the preapproved protocol

`issue (blocking, must-fix)`；沿用既有冻结协议finding的实施边界。

- **id**: F-06。
- **severity**: High；critic §2边界未闭合，修改既有协议后仍可派发。
- **location**: 初版`registration:841–873`、`execute:876–882`、`schedule_gate:154–181`。
- **symptom**: 修改控制器、source或case连同其本地manifest后再execute，入口只现算并写新registration；没有与派发前独立批准的清单比较，也未固定selection原SHA。源码变更会得到新的“登记”，并不会被拒绝。
- **impact**: 失去留出执行前冻结约束，可能把不同题目、评分或参数当作同一候选；只记录哈希不能证明遵守原选择。
- **root_cause**: 生成本次审计记录替代了对外部冻结预期的验证。
- **recommendation**: 在任何launch、入库或alias创建前验证独立冻结登记，包括controller/副本、selection、九个manifest及文件、运行源码/评分/工具/配置与必要上游来源；保留旧登记和失败证据，禁止执行时自动刷新期待值。
- **verification**: 密封修改selection、case+manifest、评分源码、控制器或关键配置，均须在首次副作用前拒绝；完整冻结正控通过。
- **status**: open，待明确修订版本与控制证据。

### F-07 — Load and cleanup ownership is not maintained through the final action

`issue (blocking, must-fix)`；沿用设计F-07。

- **id**: F-07。
- **severity**: High；critic §2身份替换与采样失效边界未闭合。
- **location**: 初版`create_bundle_and_alias:415–486`、`load_gate:578–604`、`Sampler.finish/sample_gate:656–680`、`stop_owned/cleanup:784–838`。
- **symptom**: 每次load_gate重新接受当前唯一runner，没有和预热后的固定runner身份比较；base模型/show仅保存，没有比较冻结权重层、template或二进制SHA。最后一案后若同alias换daemon/runner/digest，cleanup只按alias名称卸载/删除；算法实例DELETE只按ID，没有重验实例owner/路由。stop_owned只终止uv/npm父PID，无子进程与端口后验。独立采样gate也未核案首尾覆盖，且finish在保存原样本前先抛验证错误。
- **impact**: 可把替换模型或不完整资源采样作为通过证据、误清理同名外部实例，或报告服务已停而实际监听子进程仍在。失败样本还可能无法归档。
- **root_cause**: 身份只在部分阶段保存，没有贯穿warmup到破坏性动作；采样完整性与证据落盘顺序不足。
- **recommendation**: 首次预热固定runner与权重argv，后续只比较；检查冻结二进制/show/权重。卸载、删除alias、删除实例前各自重验完整当前身份，停止RAG后使用不依赖其存活的模型身份门禁。核验并停止本轮实际进程组/子树成员，确认对应端口关闭。采样记录案首尾时间、异常和缺口，先保存再判定；run_case异常也在finally停止并保存采样。控制器额外门禁失败保留原result，另给明确unknown/停止的控制器裁决，不能据原score宣称有效质量样本。
- **verification**: daemon/runner/digest同名替换、实例同ID替换、子进程存活、首尾缺采样、异常/None/大gap负控均禁止不当清理或下一派发；失败证据存在，已停止与端口全闭正控成立。
- **status**: open；主任务已开始最小身份修订，本报告尚未把改动中版本判为通过。

### F-08 — Partial progress and complete provider evidence can be lost

`issue (blocking, must-fix)`；沿用设计F-08。

- **id**: F-08。
- **severity**: High；critic §2异常归档和不完整证据边界未闭合。
- **location**: 初版`provider_gate:683–709`、`run_matrix:745–781`、`execute:893–915`。
- **symptom**: 第N案失败会使run_matrix无法返回，outer completed仍为空，controller-error把之前已完成及当前已派发案全部标为not_executed。provider gate只核文件名和record声明；response.body损坏但record仍completed可以通过。目录全集只在session_idle之前扫描，期间新出现的请求没有最后复核。
- **impact**: 中断记录错误指示可以重派发已暴露案；缺原流或晚请求可能被漏过并成为清理依据。
- **root_cause**: 进度只通过正常return传回；provider元数据与文件存在被当成原始字节和静默终态的证明。
- **recommendation**: 派发前持久记录attempted，逐案更新共享进度；失败清单区分completed、attempted_failed/unknown、not_started，不能靠局部return重建。核request/response SHA、原流终态及usage；idle之后再核目录全集稳定，无新请求或在途业务才继续。保留原错误，不因晚到终态重新记为模型成功。
- **verification**: 首案成功、第二案抛错时首案仍completed，第二案attempted，后七案not_started；原流截断/换字节、idle检查期间新增目录、缺record和abort-only均拒绝推进与自动清理。
- **status**: open，待修订与密封证据。

### F-09 — Database absence checks misread the original Java contract

`issue (blocking, must-fix)`。

- **id**: F-09。
- **severity**: High；critic §2入库失效边界未闭合，可将未知或已有表当作空键后执行写入。
- **location**: 初版`precheck_database:342–372`；冻结上游`AircraftController.java:105–122`、`CsvController.java:181–213`。
- **symptom**: plane 500/401等任意>=400与空sorties组合可通过。实际tables返回`deviceName=synthetic_41`，控制器却在字符串里找`csv_synthetic_41`，因此已存在目标表可以漏检。上游tables SQL失败还直接返回HTTP200和空列表，空列表本身不能证明数据库为空。
- **impact**: 违反三seed全部键先只读预检与禁止重入库约束；基础设施不可用可能被当作允许写入的“空库”。
- **root_cause**: HTTP错误泛化为不存在，且未按原版字段/前缀规范解释响应。
- **recommendation**: plane只接受原API明确的目标不存在契约，其他错误停止；tables按结构化deviceName规范化一次csv_前缀。写入前再用既有不回显密钥的DM只读SQL核验目标表、元数据及业务键全空，查询失败即拒绝，不能信任降级200空列表。仍仅逐seed调用现有seed_case一次。
- **verification**: 密封plane500/401、未知shape、已有synthetic_41字段、tables200空但DB表存在、SQL失败均须零入库；三套确实为空且接口匹配才通过。部分成功后不重跑。
- **status**: open，已通知主任务。

### F-10 — The generated Web proxy still targets the old gateway port

`issue (blocking, must-fix)`；defender独立发现，本critic已静态核对。

- **id**: F-10。
- **severity**: High；critic §2配置边界未闭合，正常真实业务链会落到错误服务。
- **location**: 初版`create_bundle_and_alias`和`start_components`；`configure_phm_component.py:115–122`。
- **symptom**: 本轮gateway启动18080，而render_bundle默认`VITE_PHM_PROXY_TARGET=http://127.0.0.1:8001`，控制器未覆盖web.env。Web/RAG正检索可以正常，但随后真实PHM业务工具走错端口。
- **impact**: 可能在首个留出已暴露后才发现基础设施失败；不能把它记为候选模型能力失败。
- **root_cause**: 新gateway端口与旧bundle默认配置没有显式连接。
- **recommendation**: 渲染后、配置SHA冻结与Web启动前将实际Web代理目标设为GATEWAY；正式派发前通过Web对原Java/manager执行只读正控，核实实际路由和目标。
- **verification**: 密封渲染配置断言精确18080，旧8001负控在模型派发前拒绝；实机只读路由证明另存，不调用本案算法或预热工具缓存。
- **status**: open，主任务已收到修订建议。

## Verified and Pending

`praise (non-blocking)`：初版已固定三seed×三长度九案顺序；三个probe/business完成才过case gate，abort确认不代替完成；新路径存在即拒绝；局部入库结果逐seed保存；异常分支没有无条件finally清理。增强工具、compact和recorder root/provider已按设计接入。这些正确边界不抵消上述缺口。

本轮只写本报告，未改业务、测试或原始数据。后续仅复核已列修订及对应密封证据，不扩展研究或启动模型。当前尚不允许以初版一行self-test passed作为正式留出派发准入。

## Final Revision Verification

2026-09-16 有界差量复核结论：**剩余 Critical 0、High 0；允许按最终冻结清单进入九案执行**。下列裁决取代初读版本的准入结论，保留上述历史发现。实施修订已接受，正式 `closed` 仍须由 tracking 补齐提交及验证四列；本报告不预先认证九案模型质量、实际共享资源或最终清理结果。

本次独立核对最终控制器及准入清单字节 SHA：

| Object | SHA-256 |
|---|---|
| `tests/integration/_phm_final_live.py` | `cc7f8d87c6092cec3c35a3f9150abe79e72e2bd47957732c5f8ed5edad94a72d` |
| `final-holdout-v1/phm-execution-admission.json` | `5d5b27d848b0e278a57e436fd42dee14f149c9e8dcd0d824a4a8f1afdab8174e` |

准入清单含 617 项文件；其中控制器绑定与上表一致。两处外部仓库分别登记 frontend `e9e2ca6c478a00f1104f5d1375abfb741d92fb05`、Entity `d6f2595ce8a318c628211380efb7ff4dd7cf9bac`，入口要求其 HEAD 匹配且工作区干净。该结论不混用最初 `918c9122…` 控制器及 `5ceadfc0…` 清单。

| Finding | Final readback and disposition |
|---|---|
| F-06 | `admission_gate` 在 launch、入库、创建 alias 等副作用之前校验外部提供的准入 SHA、完整必需清单、逐文件 SHA、selection 和固定二进制/权重，以及外部仓库身份；九案 schedule 另行核验。已接受修订，待提交闭环。 |
| F-07 | 模型二进制、权重 argv、show/template/参数受门禁约束；预热后固定 runner，逐案前后比较同一 load，并要求 RAG 与 runner 实际 GPU PID。采样异常、首尾覆盖与最大 gap 单独判定，先保存原样本再给控制器裁决；失败保持有效分数 `None` 并停止。卸载、实例删除、服务组停止及端口后验均已补所有权约束。已接受最终修订，见下述最后一处删除窗口。 |
| F-08 | `progress` 跨正常返回与异常共享，派发前保存 attempted，逐案保存 completed；错误记录区分已完成、已尝试但未有完成终态、尚未执行。provider 核 request/response SHA、原流 usage/结束标记与 session，再在 idle 后复核目录全集及记录稳定。已接受修订，不允许重派发已暴露案。 |
| F-09 | plane 只接受目标明确不存在的 400 原契约；table 按结构化字段规范化一次前缀；实际写入前再以只读 DM 查询核目标业务键、元数据和表全空，错误停止。三个 seed 仍各调用一次既有入库逻辑，部分成功保留。已接受修订。 |
| F-10 | bundle 显式设置实际 gateway `18080`，启动前核配置；`web_route_gate` 比较 Web 与固定上游的 Java/manager 只读响应，发生于模型正式派发前。已接受修订。 |

复核 `918c9122…` 时，F-07 仍存在卸载之后、DELETE alias 之前的身份窗口：30 秒等待期间 daemon 或同名 alias 被替换，删除动作没有再次核验；未知 `/api/ps` 还可能被解释为空。此项已即时告知主任务。最终版本通过 `parse_ollama_models` 拒绝缺键、null、非对象库存，并在 DELETE 前调用 `alias_delete_gate`，重新核 boot、daemon PID/start/argv、unit/binary SHA、严格 `models=[]` 及唯一 alias digest；未知或变化不发 DELETE。当前 `self_test` 含库存未知负控、完整删除正控和 boot/process/binary/非空驻留/digest 替换负控。该最小修订解决本轮最后一个 High，未扩大候选或评分范围。

## Evidence and Remaining Runtime Boundary

以下持久日志位于 `data/phm_system_eval/thinking-context-v1/final-holdout-v1/`，已读回内容及 SHA；本 critic 没有重新执行这些检查，也未重复读取大权重。617 项实际准入核验由已归档的门禁正控记录支持，并将在正式入口再次执行。

| Evidence | Observed result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v3.log` | check / format-check 通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v3.log` | self-test passed；覆盖当前代码列出的密封门禁 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v2.log` | 完整正控与四个密封负控通过 | `d43d10e9198a95a28d90fd8987e26db536d33f268695a13247c48433802d2dc0` |
| `phm-controller-readonly-preflight-v2.log` | 只读预检通过 | `cdbda1c2f83229d2a59282b514e74965470dfc4c481a25868a493d1d5fd52e7e` |

上述日志不等于已实际执行过全部失败场景或完成九案。正式派发仍必须在当前 boot 下通过实例、数据库、Web、共享显存、provider 与 session 的运行门禁；任一未知即保留现场并停止。完整九案分母、报告 8/9、真实链 9/9、末轮事实 25/27 与每轮 180 秒均未放宽。控制器失败裁决与原始 result 分开保存，不能引用其未经额外门禁确认的原分数声称验收通过。

本次仅追加本文件，未修改控制器、准入清单、其他仓库或原始证据；未启动服务、模型、下载或测试。现停止文件写入。

## Setup Recovery and Isolated Upstream Runtime

2026-09-16 再次有界只读复核：**新增 Critical 0、High 0；允许按新冻结版本重新 setup，随后通过原运行门禁才首次派发九案**。本节更新控制器身份，不覆盖前次失败或前述审查历史。

| Object | SHA-256 |
|---|---|
| 修订控制器 | `b6c2d3ccbed2b1a6ebae095c04604dc1ee8e0cb65c969ead203b5d199c4072a1` |
| 642 项 `phm-execution-admission.json` | `065b788711eb399e18b3ab9ece68997aa72fc815f4873c7a6feffcf7b0d03d92` |
| `phm-execution-attempt-1-setup-failed/setup-failure-recovery.json` | `4f5ab0773b274614c9b70c8cd435ad86a42f1ba3bff28f3f9f91106d67268ad5` |
| `phm-controller-attempt-1-setup-failed.log` | `0a0f8334908131ab50ac238cac562ad4cc56b045ea32f8bd297ef096f139261d` |

以上 SHA 已独立读回。attempt1 原异常发生在 `create_instances` 的 POST，控制器尚未进入数据库预检/写入、alias 创建或预热；其 attempted/completed ledger 均为空，九案仍全部未执行。因此这是 setup 失败，不能计为模型失败或质量复测。恢复记录保留唯一 `syn-analysis-0041` 的 STOP 状态、精确 partial instance/template 删除、对应 route 不存在，以及本轮 manager/gateway 进程组停止和 18000/18080 端口关闭；原 controller-error 的现场保留状态没有被改写。此记录是已归档恢复证据，本 critic 未重新操作服务。

修订边界符合原 F-06/F-07/F-08 约束：

- `upstream_source_files` 将实际复制的上游源码全集纳入派发前准入校验；`prepare_upstream_runtime` 在 `RUN/upstream-runtime` 新建副本，排除顶层 `instances/logs/datas` 和各级 `__pycache__`，重建空运行目录，并要求源、副本逐文件 SHA 清单完全一致。本次只读检查源树没有符号链接。
- manager 的 cwd 和实例模板改用该隔离副本；子进程 PATH 明确前置固定 `.venv/bin`，使模板中的 `uvicorn` 使用既定环境。原始上游源码字节及算法有效文件校验保持不变。
- manager 启动后必须同时满足 `instances=[]` 和 gateway rules 与冻结两条 static rules 完全相同。该检查位于创建新实例及数据库写入之前，未知或继承旧状态即停止，不能靠后续业务调用掩盖旧路由。
- selection、九案语料、评分、参数与分母没有改动；setup 失败仍保留，下一次执行不接管旧实例，也不以重新开始为由重派发任何已暴露质量案。

已读回下列日志内容与 SHA，未重新运行：

| Evidence | Observed result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v4.log` | check / format-check 通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v4.log` | self-test passed，当前代码含隔离复制正控 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v3.log` | 新准入正控及四个密封负控通过 | `fb3bfc2c49d49710464dea9cfac31bdfa2829d6396f152a633be7b22513b9a27` |
| `phm-controller-upstream-isolation-test.log` | 实际冻结上游 162 文件隔离复制校验通过 | `2a12f2107e5433bbd81c548c3a3164991c4cc4169a5918c51a0963daaba61aeb` |
| `phm-controller-readonly-preflight-v3.log` | attempt1 恢复、attempt2 只读预检通过 | `1f2354f7d7e427dadc025ff80b233ee08b50571c23c328a1b01d4dde90aefb16` |

复制与密封检查不等于新 manager/实例已实际启动成功，下一次仍须通过现有启动、共享资源和真实链门禁；正式九案及提交闭环继续待验。本次只追加此报告，未改控制器、清单、原始结果或其他仓库，未运行服务、模型、下载或测试。

## Attempt 2 Recovery and Attempt 3 Review

2026-09-16 只读差量评审。首次收到的 attempt3 控制器为 `d04728a450e41707df7d920188b25e55a832d20eebf6e9616b9ba0700d75bec2`，642 项准入清单为 `7e016b8d9a3b1caa4ad3f28be1786402551c54f4c01e9c9cfb8ca15a497a8bdf`，均已独立核对。**该版本剩余 Critical 0、High 1（既有 F-07 的字符串模板身份遗漏），须修订后才准入第三次 setup。** 后续明确版本的读回裁决才可替代此结论。

### Recovery Evidence

attempt2 仍是零质量案的 setup 失败，但已创建三份数据库夹具与 alias，不能沿用 attempt1 的“零 DB/零 alias”表述。原 controller-error 指向 `model_identity_gate`；attempted/completed 均为空，九个 not_executed 与原计划一致，尚无 cases/provider 目录。此错误发生于 start_components、预热和 run_matrix 之前，支持九案没有向模型暴露。

已核对原控制器失败日志 SHA `397b878d899aebe84c58221d392a6b344d40587d7f4650046862dac7d0c51212`，恢复记录 SHA `885e1502d45b7d1bdc1442f5b19685164f88d49dba618c57f7fe1ea835b909d0`。恢复目标对应原 binding：seed41/52/63 的 sortie/item 分别为 7/8/9、机号为 `PHM-SYN-0041/0052/0063`、表为 `csv_synthetic_41/52/63`。gateway 原日志记录这些精确机号和 ID 的 DELETE 200；manager 原日志记录三个指定 instance/template 的 DELETE 200。恢复中保存的三份 owner 与原 owner 文件逐对象一致，记录了相同 PID/start/argv、实际端口及删除后进程消失/端口关闭；manager/gateway 原日志亦有终止记录。

alias 删除前记录了同一 daemon 身份、空驻留及准确 digest，最终另存 alias absent、模型空态和直接 DM 查询为 0；三个容器明确保留运行，没有把它们记成已停止。14 份归档 bundle 的 SHA 全部匹配恢复清单。当前证据未显示越界删除，但不能仅凭最终目标为空推断所有数据库历史行均逐项审计无变动。

两次恢复中断没有被误记为一次连续成功：恢复 JSON 明示首次动态端口模板断言导致停止及随后归档路径回绑；seed41 的 `observed_after_prior_delete=true` 表明其删除发生于上一段恢复。初读证据未包含第二次恢复异常的独立原 stderr 或明确原因，此为中间审计留痕限制，已通知主任务另存补充说明；不得补造历史日志或覆盖上述恢复记录。今后应先确认相关进程终止，再重命名其运行目录，避免绝对日志路径失效。

### F-07 — String template IDs are discarded from the cleanup proof

`issue (blocking, must-fix)`；沿用既有 F-07 清理身份边界，本项仅影响冷控制器。

- **id**: F-07，attempt3 实施补充。
- **severity**: High；critic §2 清理后验未闭合，未知/被忽略的身份不能作为已消失证明；FMEA 为 30。
- **location**: `tests/integration/_phm_final_live.py:736–739,1533–1542`；冻结上游 `asgi.py:204–211`；对应 final-phm-runtime 的精确清理与未知停止不变量。
- **symptom**: 原版 GET `/templates` 返回字符串 ID 列表，当前 `entity_ids` 只保留字典。由代码可直接推出 `["phm-final-stat-0041"]` 被映射为空集合，因此目标模板仍出现时也能满足“不在集合中”的后验；本 critic 未执行服务或反例测试。
- **impact**: 可将未证明的模板清理记为成功，影响后续 setup 的归属与零残留证明；不改变当前零暴露 ledger，但阻止批准该错误清理协议用于九案终态。
- **root_cause**: 将真实字符串身份当作无关元素过滤，以修复混合类型解析异常。
- **recommendation**: `entity_ids` 保留非空字符串（允许规范化一次 `.json`）和非空字典 `id`；拒绝未知元素、空值及错误类型，不能静默丢弃。清理继续按精确目标 ID 判断。
- **verification**: 永久或当前密封控制中覆盖目标以字符串/带 `.json`/字典出现仍被识别，完整混合正控，以及空 ID、null、未知对象/类型拒绝；既有 cleanup 后验不得被字符串目标绕过。
- **status**: open（针对 `d04728a4…`）；主任务与 defender 已收到最小修订。

### FMEA Readback

| Component | Failure mode | Effect | Cause | Current control / decision | S | O | D | RPN | Disposition |
|---|---|---|---|---|---|---|---|---|---|
| P4 alias identity | 正确 alias 被拒绝 | setup 中断，尚未推理 | expected_parameters 漏 num_predict | 实际 Modelfile 与恢复参数均为 8192；新预期补齐六字段，仍为精确比较 | 2 | 5 | 1 | 10 | 修订接受，不是增加原输出预算 |
| Algorithm owner capture | 保存端口占位模板 | 后续身份门禁停止清理 | 实例就绪与模板动态更新异步 | 等模板唯一 rewrite_host 等于已观察监听端口后再保存 owner | 2 | 4 | 1 | 8 | 修订接受；保持原实例及有效文件约束 |
| Cleanup inventory | 字符串模板身份丢失 | 未证明模板消失却可报告清理成功 | 仅过滤 dict | 当前正控误将合法字符串忽略，需上述 F-07 修订 | 3 | 5 | 2 | 30 | High，修后再准入 |

新旧 642 项准入清单对比仅改变控制器与 `final-phm-runtime.md`；selection、九份语料及全部评分源码 SHA 未变。原顺序仍为三 seed×4K/8K/16K，阈值仍为报告 8/9、真实链 9/9、末轮事实 25/27、GPU 余量 768 MiB、每轮 180 秒×三轮。

已只读核对 `ruff-v5` (`989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533`)、`self-test-v5` (`0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`)、`admission-test-v4` (`441100ee94cfc211dec423d32272680fc5bfba1fb61c5ccb4fdb0d86d1cbade4`) 和 `readonly-preflight-v6` (`a1c6e2e04e507af2526f879fcf9f13cde028006df815893572ef2ba91f93b1a3`) 的通过日志；原 self-test 对字符串忽略的错误预期不能覆盖上述 High。本轮只追加此报告，未执行测试、模型、服务或修改其他文件。

### Attempt 3 Final Admission

最终差量已只读核验，**剩余 Critical 0、High 0；允许第三次 setup**。F-07 字符串模板身份遗漏的实施阻塞已解除，原 `d04728a4…` 的错误及前两次 setup 失败继续保留。正式 tracking `closed` 仍需相应提交与验证列；不提前通过九案质量和实际运行门禁。

| Frozen object | SHA-256 |
|---|---|
| 最终控制器 | `ef83edc1aac12747deb3ed7808a28fb3ad8fe48c72f7a39c64b74389c5ca355f` |
| 最终 642 项准入清单 | `e6e0a375c869733cd0383a2c4601b8564f1636de16df8f5f4b588c5aa8af5d9e` |
| `final-phm-runtime.md` | `d6507b91534982e95ede57878e013bfd6dee724665a5341f1471a02b74884d72` |
| 恢复过程补充说明 | `16ec22f2b5c9277397fab352ad0f14aa7a9b2f0b4d6578ef392b6aa4f5bda555` |

`entity_ids` 现保留字符串 ID、一次 `.json` 后缀规范化以及字典中的非空字符串 ID，对空字符串、null、无 ID 对象等拒绝。新增明确目标控制 `"phm-final-stat-0041" in entity_ids(["phm-final-stat-0041"])`，使同名模板仍存在时不能被集合后验忽略。结合已有混合正控与非法项负控，F-07 本轮缺口的修订接受；P4 六字段预期和动态端口 owner 等待保持不变。

`setup-failure-recovery-continuation.json` 明确标识 `operator_reconstruction`、`raw_stderr_preserved=false`，按顺序说明两次停止、外层目录移动、临时符号链接回绑及 seed41 先行删除。它准确引用原 `885e1502…` 最终恢复记录，没有冒充原始 traceback；原恢复文件 SHA 仍相同。这消除了中间过程的文字歧义，但不能恢复缺失的历史 stderr，本报告保留该证据限制。

最终日志内容及 SHA 已读回：`phm-controller-ruff-v7.log` 为 `989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533`；`phm-controller-self-test-v7.log` 为 `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`；`phm-controller-admission-test-v6.log` 为 `93b1bfc2de36ced86e0ac532b7e15194e2260a4e56cff2b89ef5e619fa98f61b`；`phm-controller-readonly-preflight-v8.log` 为 `1dbf8cf382f6812349783ec9e87f1672c9ad5c7e6a8371d4ba87e8f981c5d37f`。本 critic 仅核对现有记录，没有重跑这些检查。

再次对比 attempt2 准入：变化仍只有控制器与运行协议文档，其余 640 项 SHA 未变；九案、选择、语料、评分及阈值不变。重新 setup 必须先通过新准入和原数据库空键/实例/资源门禁，不能引用零暴露恢复为跳过门禁的依据。现停止读取与文件写入。

## Attempt 3 Recovery and Attempt 4 Node Runtime Admission

2026-09-16 有界静态复核结论：**新增 Critical 0、High 0，允许按本节冻结版本进入 attempt4 setup**。这仅解决 Web 启动环境缺陷，不是对九案质量的提前认证。

| Object | SHA-256 |
|---|---|
| attempt4 控制器 | `4a0eadd31acd1ac546e1fd0cbb7bd76dbd29e21493a5fbba677445de92ec13bf` |
| 645 项准入清单 | `bb4ff7625035fc02884d42bc073ced05548ed6ebdcc21a7b8bdf939473b81e68` |
| attempt3 原失败日志 | `287fb1bab4e5e20ca452fa7b77c39d95281164eceffea537253b98161dc63f03` |
| attempt3 恢复记录 | `0cb0650b1268bc6045c53dc1d09f7b31da56ebc01788656f925a461fe5715472` |
| `phm-recovery-attempt-3.log` | `16feb5f2736bb23f57b1db7294184f0ab3ae631ddaa8c671722cd44759b6b6e0` |

以上原件 SHA 均已独立读回。attempt3 在 `start_components` 启动 web 时因 `npm` ENOENT 停止；此前已有 gateway/manager/entity/rag，但 attempted/completed 均为空、九案全部 not_executed，且没有 cases/provider 目录。控制流尚未到正式预热及 run_matrix，支持九案零暴露。恢复日志记录 recovered、16 个事件；原失败仍保留，不能将 setup 失败改记为模型 0 分或质量重测。

恢复目标核对结果：DB sortie/item IDs 10/11/12 与本次三份 binding 一致，gateway 原日志有对应精确删除；三实例恢复前的嵌套 owner 均与本轮原 owner 文件相同，manager 日志有三个指定 instance/template 的 DELETE 200。四个服务的恢复 owner 与原文件相同，原日志记录退出，恢复记录给出进程组和端口终态。alias 删除前为本轮 daemon、准确 digest 与严格空驻留，最终 alias absent、模型空态；直接 DM 目标查询为 0。三个原容器明确保留运行。15 份 bundle 原件全部符合归档 SHA。未发现本轮恢复的越界删除证据，亦不将这些针对本轮目标的证明扩写为全库历史审计。

Node/npm 修订接受：

- npm 使用固定绝对路径 `/home/outsiderzz/n/bin/npm`，其符号链接解析目标必须为 `/home/outsiderzz/n/lib/node_modules/npm/bin/npm-cli.js`；Node 的目录置于 Web 子进程 PATH 首位。两处 npm 内容 SHA 均为 `8e5f6f3429f8cdbe693cdc29904e9d5a7b127a494bd15c804bd54c7403bfcbe7`，Node 原件 SHA 为 `b2959781cc5a74c357ffa02367efa8a0330cbb1c9cb347732fdfaaaca381cbcd`，本次已独立读回。运行门禁要求版本分别为 npm `11.13.0`、Node `v24.16.0`，不添加下载或安装步骤。
- 三个绝对路径加入派发前冻结清单；Web 启动前再核 SHA、符号链接目标及版本。`node-runtime.json` 只记录路径、版本、SHA 与 PATH 前缀，没有记录整份环境。
- `start_component` 先构造最小宿主环境，再用 `build_launch` 的白名单/渲染配置覆盖；模型、服务地址和隔离配置不会被宿主同名变量覆盖。没有把宿主 API key、token 或 Node 注入选项加入继承白名单；RAG 的 `PYTHON_DOTENV_DISABLED`、OpenCode 的独立 home/config 和禁外部配置选项仍由渲染环境保留。本次未读取或打印宿主 secret 值。

已核对现有通过日志：`phm-controller-ruff-v9.log` SHA `989f3a37909cae8cb237e7891db6c3724c6357cf06c64f1670bd6ef15edbe533`；`phm-controller-self-test-v9.log` SHA `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`；`phm-controller-admission-test-v7.log` SHA `d0365e916d920f248ab82af74ec15bb8db4357ae825bb4756addcd4b5411cefc`；`phm-controller-readonly-preflight-v9.log` SHA `6971ad145d188d4fde5daa69fd302ff5266430a75974632dcd5d0c25add3d660`。本 critic 未重跑这些检查或执行 Node/npm 命令。

与 attempt3 的 642 项准入比较，仅新增上述三个 Node/npm 路径并改变 controller/runtime 文档；其他 640 项 SHA 不变。九案选择、语料、评分、顺序、时限和阈值保持原协议。attempt4 仍必须通过数据库空键、实例路由、共享资源、provider/session 及完整终态门禁；正式提交和九案验收继续待完成。本次只追加此文件，未启动服务、模型、测试或改动其他文件，现停止读写。

## Attempt 4 Recovery and RAG Storage Isolation

2026-09-16 独立只读复核：新增确认 F-11（High，旧库复用及不完整恢复边界），当前隔离修订和精确补充清理已接受，**最终剩余 Critical 0、High 0；允许按以下冻结版本进入 attempt5 setup**。九案质量仍未执行，正式提交/tracking 闭环不由本次准入替代。

| Frozen object | SHA-256 |
|---|---|
| 控制器 | `7739ff096a50a2cc0953863a1f231c835f267f016e17403c88b6c49db3fe2fb8` |
| `final-phm-runtime.md` | `a8d6f04f1ba1cc1bf5aacbd1ed6c7437f3f6b737266bcaaa68dda6541a71b673` |
| 645 项准入清单 | `307b1913507a0de1cba2db2c65a51d9a7c2eeafeeafa81a5cd6ec78708d371d4` |
| attempt4 原恢复记录 | `23460768326aba360f555265539584ccc0575f020935b9c307e959e764b55c96` |

### F-11 — Repository-local RAG storage leaks into a supposedly fresh setup

`issue (blocking, must-fix)`；本项影响冷控制器隔离与恢复，未改 RAG 生产热路径。

- **id**: F-11。
- **severity**: High；critic §2 的持久化/失败恢复边界未闭合。实际写入既有运行库，不能把新部署目录等同于新文档/向量库；本轮在质量派发前停止，因此不声称已污染九案分数。
- **location**: 修前控制器 `start_component/start_components/seed_rag_and_prewarm`；修后对应 `tests/integration/_phm_final_live.py:946–1100,1401–1410`；`documents/document_registry.py:17`、`documents/parent_store.py:38`、`documents/markdown_parser.py:928–940`、`api/routers/documents.py:718–766`。
- **symptom**: attempt4 从仓库 cwd 启动 RAG，复用旧 documents/Milvus。新增文档 `47c96519` 在解析后因 collection embedding fingerprint 不匹配而失败，旧 14 条加新失败条成为 15 条。仅删除文档 registry 行后，解析阶段先写入的 parent 行仍可残留；本轮已精确查实一行。
- **impact**: setup 可读写旧运行数据、引入旧来源或错误指纹，并使“恢复完成”超出实际证据。文档 metadata 回到 14 条不能单独证明 parent/向量等关联存储全部复原。
- **root_cause**: bundle 隔离没有覆盖 RAG 实际 cwd/持久化路径；普通文档 DELETE 不负责 parent_store 清理。
- **recommendation**: 使用本轮全新 `rag-runtime` cwd，支持 env 的存储均指定该目录下绝对路径；上传前严格零文档，上传后严格为六份冻结来源且全部 indexed。失败恢复只处理可证明属于本轮的精确记录，保留删除前原件与后验，不能扩大删除历史库或伪造完整恢复。
- **verification**: 既有库内容不能通过上传前空态门禁；总数/来源 hash/重复 ID/失败状态/零 chunks 均不得通过六文档门禁。核对专用路径的实际消费者及新目录拒绝复用；旧库恢复须比较 before/after 完整清单，并单独核 parent 残留。当前实现、自检记录及下列原始/派生证据已读回，真实新服务的隔离和索引成功仍由运行门禁验证。
- **status**: 修订和恢复验证接受，实施阻塞解除；pending commit/tracking，不提前标正式 closed。

### Recovery Verification

原 controller-error 为 `synthetic RAG document did not become indexed`；attempted/completed 为空、九案全部 not_executed，尚无 case 结果。provider 目录只有 `recorder-config.json`，没有请求目录。因此这是上传/索引阶段失败，没有正式质量题派发，不能记为模型失败或成功。

文档恢复的原 HTTP before 清单 SHA 为 `8655ba81f124278796f1977bf118d63a7739556b4266513897f73b680ae11559`；恢复后只读 SQLite 导出的 after 清单 SHA 为 `5eb45ae732cd3bbf604bbc0612491ffcbcd3768f3d294efa04092df77f2ac322`；补充说明 SHA 为 `db3894d5610af83b29c0c814a1c6417121ae6f57e81d159dc008325460b2c2c1`。本 critic 独立解析确认 before 的 15 行仅去掉 id `47c96519`（failed、chunks=0）即与 after 的 14 行完整列表严格相等；按排序键、紧凑 JSON 重算，清单 SHA 均为 `004128997ffb5658fe114a78d9b198dd8a59828844555e4f98c6af6fbee21ee4`。原 RAG 日志也记录该精确文档 DELETE 200。after 是恢复后的 SQLite 清单，未被冒充为当时的 HTTP 响应。

审查进一步指出 Markdown parent 写入早于 Milvus 失败，普通 DELETE 无 parent 清理。主任务补查确认唯一残留 parent_id `9af52c8fda5c3ca9`、source `/tmp/47c96519_phm-synthetic-41-45b38c607d24-manual-current.md`，先备份再按两字段精确 predicate 删除一行。删除前库副本 SHA 为 `b2de020a5747afbc96856cb0f566d02a75fb37443aa0a8be839195053d4bc19a`；补证 SHA 为 `020ffbe1fec5d94c049188df6ca8e19884312db1f3a174d0b5b21d1879b342c0`；删除后库 SHA 为 `edde7a9d5b97b5a10523be0c5e49cd5ad04fb8798fa1448c1a7ff215b3378c60`。本 critic 用只读、immutable SQLite 连接比较副本与删除后库，确认 20→19，剩余全部行逐字段一致。该步骤明确是 post-recovery supplemental cleanup；原 `23460768…` 记录保持原字节，不能改称其最初已涵盖 parent 清理。

其他恢复证据亦一致：八个服务 owner 与原记录相同；三实例 `before.owner` 与原 owner 相同并有进程/端口后验；数据库 IDs 13/14/15 对应三份本轮 binding，目标空键查询为 0；alias 为空驻留后精确删除；三容器保留运行。7666 份归档 bundle 文件的 SHA 清单均核对一致。以上证明限定于已列对象，不扩写成整个旧 Milvus 或所有仓库运行库的全量无变化证明。

### Implementation and Admission Evidence

专用 RAG 目录以无 `exist_ok` 的 mkdir 建立，存在即拒绝复用；Milvus、embedding registry、Graph、RAPTOR、visual、PDF assets、sessions 使用本轮绝对路径。已对照实际消费者核验变量名；documents、parent、checkpoints、memory、inferences 等相对路径依赖新的 cwd。`uv run --project <ROOT>` 配合 `uvicorn --app-dir <ROOT>` 保留业务导入来源，渲染的 dotenv 禁用继续有效。上传前零清单、上传记录与上传后六份精确 SHA/唯一 ID/indexed/正 chunks 门禁发生于模型共享预热和正式派发前，旧文档或索引未知不能转为质量分。

GPU 归属修订也接受：不再要求 uv 包装 PID 自身占用 GPU，而是从已验证 RAG owner 的完整进程树中要求唯一实际 GPU compute 进程，预热后冻结其完整进程身份；后续必须保持该身份。它仍结合实际检索和固定配置证明 BGE 场景，不把整卡有占用或任意外部 GPU PID 当作 RAG 归属。

| Evidence | Result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v10.log` | check / format-check 通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v10.log` | 包含文档清单及唯一 compute 门禁的现有自检通过 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v9.log` | 最终准入正控及四负控通过 | `b1a5e20df85650cc4ff8197cb8bb0d3f2f5fc6f695445da475cca390131fcf7b` |
| `phm-controller-readonly-preflight-v12.log` | 最终准入、目标空键及 parent 补清理核验通过 | `32f6dcda5eddb171c8880fe2ddd1bb12ad1eea89a6f6c09ad7c1ba117217dd80` |

`readonly-preflight-v10` 因直连 Java 路径错误返回 404 的原失败日志 `9a989dc5…` 保留；v11 更正直连探针后通过，v12 再绑定最终准入与 parent 补查，未将 v10 改记通过。本 critic 未重跑自检或启动组件。

与 attempt4 准入对比仅 controller/runtime 文档变化，其余 643 项 SHA 不变；九案、选择、语料、评分、顺序、时限和阈值未改。下一次 setup 仍须实际通过隔离库、六文档、实例、共享 GPU、provider/session 及终态门禁。本次仅追加本文件；除只读数据核验外未运行测试、服务或模型，未改动控制器、准入清单或运行库，现停止读写。

## Attempt 5 Recovery and Frozen Offline Model Admission

2026-09-16 独立只读复审：确认 F-12（High，本地模型来源未闭合），当前修订已接受，**剩余 Critical 0、High 0，允许 attempt6 setup**。该结论只允许运行既定门禁，不提前认证六文档索引、共享预热或正式九案通过。

| Frozen object | SHA-256 |
|---|---|
| 最终控制器 | `14d4dad4905b27e1381cb201936c0ed5de815de1b6720df2d9da11f944daed46` |
| `final-phm-runtime.md` | `0667b30e08fc3681004b0f96c8ae2ff4dbb8dddbcd9ee20acfeb4989244ecd1d` |
| 661 项准入清单 | `8dfe0f2654c095b16e49b7a0bd6ced530de5c6686ba18465315fe1cddcf17f01` |
| attempt5 恢复记录 | `d223c055bc1817dd08ea7b7579346d6a0950d8e649a3817b18044d62822e6c4c` |
| attempt5 原控制器失败日志 | `40b068237c3f0027a8569269f1845591101c3a97c4564f8936c6ba217b854797` |
| attempt5 恢复日志 | `b20337fbd24e7f62fec79b9b7a1c3dc90391cfa6c8952462f4170491d8b2c676` |

本轮初次通知的 `a47df7de…/acb38cf4…` 不是最终准入版本。最终差量将首个实际 snapshot 的时间作为 sampler_started_s，并增加实际启动/停止采样器的自检；本报告绑定上表最终原件，已核 admission 内 controller 项与实际文件一致。

### F-12 — Missing local model paths permit an unfrozen Hub fallback

`issue (blocking, must-fix)`；影响评测部署来源和网络边界，修订仅在冷控制器。

- **id**: F-12。
- **severity**: High；按 critic §2，冻结模型来源和禁止下载的执行边界未闭合且已在 setup 触发。尚无质量案派发，不声称九案分数已污染。
- **location**: 修前 `create_bundle_and_alias` 的 models_dir；修后 `tests/integration/_phm_final_live.py:64–116,124–127,188–281,341–359,892–971,1285–1385,1983–2013`；`utils/env_utils.py:149–156`、`models/embedding_models.py:117–132`、`core/retrieval/reranker.py:30–34`。
- **symptom**: attempt5 的隔离文档库确实为空，但集成 checkout 的本地模型目录不存在；原 RAG 日志实际写出 `source=BAAI/bge-m3`、`path=BAAI/bge-m3`，首文档超过原索引等待期仍为 processing。恢复记录将外连 Hub 与此回落关联；本轮未将该恢复说明冒充独立抓取的全量历史 socket 原件。
- **impact**: 相同模型名称不能证明使用已冻结的本地字节；回落可能触发下载、改变资源与等待行为，使正式共享部署不满足来源和离线约束。
- **root_cause**: bundle 路径按另一 checkout 推导，未将真实本地 BGE/reranker 文件纳入外部准入；生产加载器在本地目录不可用时允许使用 Hub ID。
- **recommendation**: 固定现存两模型的绝对目录与实际加载文件 SHA，在任何启动前验证；显式传递 HF/Transformers 离线配置。索引及共享预热以独立进程树连接采样保留观测，采样未知或发现非 loopback 时拒绝正式派发，不延长等待或下载另一份模型补救。
- **verification**: 本地 16 文件独立流式 SHA 全匹配，文件和两目录均非符号链接；检查实际环境传递、采样覆盖和错误门禁。读取既有缺文件/变更 SHA/错误 admission/外部仓库身份负控，以及网络外连/异常/未停/缺样本/超间隔负控；未重新执行测试。真实索引和预热仍必须在 attempt6 运行时通过。
- **status**: 修订验证接受，实施阻塞解除；正式 commit/tracking 待主任务闭环，不提前标 closed。

FMEA：S=7（评测来源及离线边界失真），O=4（checkout 路径差异已实际触发），D=3（既有索引终态门禁阻止了质量派发，但此前不能提前识别来源回落），RPN=84。修后以文件/离线前置门禁和采样后验降低发生与漏检风险；未以该评分替代真实运行验证。

### Recovery Evidence

已独立核对 attempt5 的 attempted/completed 都为空，controller-error 保留九个 not_executed；没有 cases 结果，provider 目录只有 recorder-config.json，recorder/OpenCode 日志也没有质量生成请求。原 `synthetic RAG document did not become indexed` 失败保留，不能算质量 0 分、成功或已暴露后的重测。

隔离目录整体归档。只读 immutable SQLite 核验其中唯一文档 `2210ac9e` 为 processing、chunks=0，与恢复记录一致；没有删除该失败隔离原件。共享 documents 库仍为 14 行，物理 SHA `a28bdc13e71c949c03e9c545f4c292ec935d7ce99abf762ce3e77fe9943ebad1`；共享 parent 库 SHA `edde7a9d5b97b5a10523be0c5e49cd5ad04fb8798fa1448c1a7ff215b3378c60`，均与恢复证明一致。本轮不将这两个库的证明扩成所有运行文件均无变化。

八个服务恢复 owner 与原 owner 文件逐项相同；RAG 的 SIGTERM 后升级 SIGKILL 被明确保留，没有伪称优雅退出。三个实例恢复前 owner 与原件相同，后验记录实例/模板/进程消失及端口关闭。DB IDs 16/17/18 与三份原绑定一致，gateway/manager 日志保留精确 DELETE 200，直接 DM 目标空键为 0。alias 删除前是本轮 daemon/digest 且空驻留；最终模型空、alias absent、八个正式端口关闭，三个原容器保留运行。未见本次恢复越界删除的证据。

### Offline and Network Boundary Verification

16 个冻结文件合计 4,583,514,020 字节，已独立逐文件读取并流式重算 SHA，全部匹配 admission。BGE 与 reranker 的绝对路径分别指向现有 `/home/outsiderzz/Projects/RAG/models/local_models/bge-m3` 和其 `reranker/bge-reranker-v2-m3` 子目录；控制器不增加复制、pull 或下载步骤。`sha()` 采用文件流摘要，不将大权重整体读入内存。与 attempt5 的 645 项清单比较，新增仅这 16 个模型文件，既有项仅 controller/runtime 文档变化；其余 643 项、两个外部仓库登记、九案语料/选择/评分和参数阈值不变。

`render_bundle(models_dir=LOCAL_MODELS_ROOT)` 的两条实际模型路径被显式核验；四个离线/遥测变量由 rag.env.json 经 build_launch 的环境更新进入 RAG 子进程，未被宿主环境覆盖，另保留 UV_OFFLINE 和 dotenv 禁用。已对照实际 embedding/reranker 消费路径，不仅检查变量名称。

NetworkSampler 从已核验 RAG owner PID 的当前完整子进程树采集 inet 远端，包含首个同步 snapshot、后台 0.25 秒采样和结束 snapshot。采样包住六文档索引及共享预热，在 finally 保存原件；run_matrix 位于 network_gate 之后。异常、线程未停、少于两样本、首尾未覆盖、相邻间隔超过 2 秒或任一观测远端非 loopback 均拒绝正式派发。首个 snapshot 时间作为 started 边界发生于上传前，修订没有把索引阶段移出采样区间。实际 owner/GPU 子进程身份仍由既有 load_gate 冻结和复核。

这是离散连接观测与离线配置的组合证据，不是网络防火墙，也不能证明所有短于采样间隔的连接均被捕获。实际报告应表述为“该采样覆盖内未观察到非 loopback 连接”，不得泛化为全时段数学意义上的零网络活动。

| Final evidence | Result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v13.log` | check / format-check 通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v13.log` | 门禁负控及采样器启动/停止正控通过 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v11.log` | 661 项正控及四负控通过 | `456f90a3fe604177db2a06da15e7c59657104d258d6e6a42fb9bc7b26e582bf7` |
| `phm-controller-readonly-preflight-v14.log` | 五轮零案恢复、文件、空业务键/端口/驻留预检通过 | `f3fb1f7cb8ed8091baf6918e3fc3e74155e93d7cca49b63597994b4047f7eb2b` |

以上是读取已有日志的核验，不是 critic 重跑记录；自检的一行通过不能替代正式部署后六文档和共享 GPU 证据。本轮只追加本文件，未运行测试、模型、服务、下载或修改控制器/原始数据，现停止读写。

## Attempt 6 Recovery and Per-thread Child Enumeration

2026-09-16 独立只读差量复核：**剩余 Critical 0、High 0，允许 attempt7 setup**。本次修订解决子进程枚举造成的错误拒绝，没有放宽唯一 runner、权重、实际窗口或后续身份检查。正式九案仍未派发。

| Frozen object | SHA-256 |
|---|---|
| 控制器 | `f940c9a0d6cde26e3a1f0c351af2cc1bcba576cf7753a5c27b30e821d1c186d4` |
| `final-phm-runtime.md` | `063fc1d0f5cf1f10c82f2325e00c58fbb0596c0e500146abfad03925a2e29291` |
| 661 项准入清单 | `be09cc86c0501361f1bd18710484d672c332be2c9d159339d2541197a45db859` |
| attempt6 原恢复记录 | `c09c576194ced3a86548e641de74f58652515f577a90198c79f89f7cfbba025e` |
| 原失败日志 | `04cb8a8ab4eef506c4a39de571f4983ceb6e9a6498c66c8fb8d37096253ec1be` |
| 恢复日志 | `ed9d2bfc5faddf639cf9ba02459a77288758f75a980aaf17484a584ec47b8367` |

### F-13 — Leader-thread-only enumeration rejects an owned worker-thread child

- **id**: F-13；F-07 进程归属门禁的最小正确性补充。
- **severity**: Medium；按 critic §2，已触发合法 setup 被拒绝并需人工恢复。现有门禁失败时停止，原始九案未暴露；本次不把该实际后果升级为已发生越权清理或质量分数污染。
- **location**: `tests/integration/_phm_final_live.py:1259–1273,1416–1437,1466–1471,2154–2183`。
- **symptom**: 原控制器只读取 `/proc/<daemon>/task/<daemon>/children`，返回空列表并报 `one attributable Ollama runner required`。恢复记录 event9 保存主线程 children 为空、全直接子进程为 `[77367]`，其 argv 含既定 `dec52a44…` 权重；实际创建 runner 的线程不是 daemon 主线程。
- **impact**: 正确的共享预热仍无法进入正式矩阵；后续恢复若继续使用同一不完整视图也会错误停止。必须修复枚举来源，不能取消唯一子进程或模型身份检查。
- **root_cause**: 把线程级 children 清单误作整个进程的直接子进程全集。
- **recommendation**: 合并 `/proc/<pid>/task/*/children`，解析 PID 后去重排序；保持唯一直接 runner、完整进程身份、固定权重 argv 和实际 65536 驻留约束。线程退出导致单个 children 文件消失可略过，其他读取错误不得当作有效空态。
- **verification**: 当前实现符合上述边界；自检覆盖多列表去重，并由实际 worker thread 创建等待 stdin EOF 的子进程，以 Event 协调后断言新枚举能找到它，finally 释放并等待回收。现有 `self-test-v14` 通过日志已读回；本 critic 未运行该测试，也不把缺失的旧版本红日志描述成已执行的红绿证据。
- **status**: 修订验证接受，无剩余实施阻塞；正式 commit/tracking 待主任务闭环。

FMEA：S=4（setup 可用性受阻），O=7（本次线程创建方式已触发），D=2（错误在正式派发前明确停止），RPN=56。修订保留所有权保护；并发线程退出导致无法形成完整快照时仍可停止，不能为继续执行而接纳未知 runner。

### Recovery and Evidence Limits

独立核验 attempted/completed 均为空，controller-error 的九个 not_executed 与冻结顺序相同；没有 cases 目录，provider 只有 recorder-config.json。原失败在 `seed_rag_and_prewarm → load_gate`，不能计为模型质量失败或一次正式重测。

原恢复记录顶层 root_cause 仍写 discovery-runner 瞬态，这是第一次恢复 helper 留下的**旧猜测，superseded / unverified**；同原件 `runner-ownership-correction-for-recovery` 事件才是本次最终诊断依据。恢复日志保留两次唯一身份断言停止及最终 recovered，不能改写成首次恢复即成功。没有修改上述原件。

六份 current/superseded 文档逐份与冻结语料 SHA、文件名相符，均 indexed、chunks=1。原网络文件 SHA `af004ac968348e4cbf08a6a2648d329980ac3aee74363f85a83cd2c665a29d3b` 包含 92 个样本，error=null、thread_stopped=true，最大相邻间隔约 0.262 秒，首尾覆盖索引/预热区间，全部记录远端为 loopback；这仍是采样观测，不是全时段防火墙证明。RAG 原日志记录本地 BGE/reranker 加载与检索 HTTP 200。

`shared-prewarm.json` 尚未形成：构造结果时 load_gate 先抛异常，因此未持久化完整检索 payload 或最终共享 GPU 身份证明。不得把 CUDA 配置/加载日志、临时未归档 GPU 观察或 HTTP 200 单独提升为“BGE GPU 与检索内容门禁已完整通过”。attempt7 必须重新形成这些原始证明；本次索引成功不替代它们。

八服务恢复 owner 与原文件一致，三个实例恢复前 owner 与原件一致；对应进程/模板/实例和端口后验均记录完成。DB IDs 19/20/21 精确对应三 seed 绑定，原 gateway/manager 日志与恢复中的 DELETE 200 相符，直接 DM 目标查询为 0。恢复在更正全线程直接子进程归属后绑定固定 runner 再卸载，删除前严格空驻留，最终 alias absent。共享文档/parent 库 SHA 延续前次值，隔离 RAG 目录保留，三个基础容器继续保留运行。未发现恢复范围扩大或九案重复派发。

| Final evidence | Result | SHA-256 |
|---|---|---|
| `phm-controller-ruff-v14.log` | check / format-check 通过 | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |
| `phm-controller-self-test-v14.log` | 含实际 worker-thread child 回归的自检通过 | `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a` |
| `phm-controller-admission-test-v12.log` | 661 项正控及四负控通过 | `04971ee6e8a362f2e26cf9325dc38770bfa79c43253751676691720d1c5c0f57` |
| `phm-controller-readonly-preflight-v15.log` | 六轮零案恢复、目标空键/端口/模型空态预检通过 | `fa8c322a195f84f88196e34db89f8970bd0954073c110fb7d2e42fe4e5f0fac8` |

661 项清单仅 controller/runtime 文档 SHA 改变，其余 659 项和两个外部仓库登记保持不变；九案、模型参数、顺序、时限、评分及阈值未改。本次仅只读代码/原件和纯数据核验，未运行测试、模型或服务，只追加此报告，现停止读写。

## Attempt 7 Recovery and WSL GPU Evidence Alternative

2026-09-16 有界只读复核：**剩余 Critical 0、High 0，允许 attempt8 setup**。沿 F-07 接受本机 WSL 的归属证据替代，不新增未复现问题；正式九案及完整共享预热证据仍待运行。

| Frozen object | SHA-256 |
|---|---|
| 控制器 | `e8969d20b53d1d194d774e63ecff43b64bdda3e90d5ad36d15af86203f7fb62c` |
| `final-phm-runtime.md` | `7c58f6225e7416adccc5599e16f3bb1e1acdf2086841d9889138b2e86505e211` |
| 661 项准入清单 | `e9f073731e2d9d4fb348dff0f6447f41a033318373c3a74d0adbf4073f45ca9c` |
| attempt7 恢复记录 | `228fcdcb5be0ceb5b4928972aa3c147ca79d67d6f418ace136be7975f883f050` |
| 原失败日志 | `895e79427c60b265cbaf3b59c1e9fbde0ca942086d6bfa8c9495f94f6137ebc1` |
| 恢复日志 | `edf6362dc2af587815eef1a248bf006483fccb6e89111417e861a849910d173c` |

F-07 的本次验证结论：原 `int('[N/A]')` 确实导致 setup 拒绝，质量 attempted/completed 仍为空，九案全部 not_executed、没有 cases 结果，provider 只有 recorder-config.json。恢复原件保留 `82335, [Not Found], GPU-ab934c3a-1e6c-46f1-38c3-0c27aec42f0d, [N/A]`；该 PID 的完整身份也在已登记 RAG owner 的恢复进程树中，记录两个 `/dev/dxg` 句柄和整卡 13924/16303 MiB。该单次整卡快照不能当作案内最小余量，也不能反推出 BGE 的显存用量。

当前 `parse_compute_apps` 查询明确的 pid/gpu_uuid/used_memory 三字段，保留 `[N/A]` 原字符串并输出 `used_memory_mib=null`，没有改写为 0。字段数错误、不可解析字段和重复 PID 拒绝；RAG 进程必须是 NVIDIA compute 清单与已核验 owner 进程树交集中的唯一 PID，零个或多个均拒绝。RAG compute 与固定 Ollama runner 都必须持有 `/dev/dxg`；runner 仍需唯一直接子进程、固定权重 argv、后续完整身份不变，resident 仍需同 alias/digest/65536 且正整数 size_vram。案内独立整卡采样的完整性与至少 768 MiB 余量约束没有取消。

接受该联合证据作为本机共享 GPU 归属替代（F-07：defended-with-alternative，正式 commit/tracking 待闭环）；它不依赖 NVIDIA 的 `[Not Found]` 进程名，也不单凭设备句柄或整卡占用认领进程。**每进程显存继续未知，不能据此声明精确显存分配、全层物理驻留比例或任意瞬时 GPU 使用量。**自检包含 N/A/null 与已知值正控、零/多个 RAG PID、未知字段及重复 PID 负控，既有通过日志已读回；critic 未重跑测试。

恢复范围已逐项核对：八服务 owner、三实例恢复前 owner 均与原件相同；DB IDs 22/23/24 与三份 binding 精确对应，删除回执和目标 DM 查询为 0。alias 删除前 daemon 与本轮登记相同、模型为空，最终 alias absent；实例/模板/进程/端口后验保存，三容器记录与原登记完整相等并继续运行。共享 documents/parent 物理 SHA 仍为 `a28bdc13…/edde7a9d…`，隔离数据保留。没有发现误删、质量分数改写或暴露后重跑。

最终日志为 `ruff-v16` SHA `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6`、`self-test-v16` SHA `0e36869a9ce8d2c053d203eae91f06f8a3dd06fca4997e7611c158dc645adf4a`、`admission-test-v13` SHA `04971ee6e8a362f2e26cf9325dc38770bfa79c43253751676691720d1c5c0f57`、`readonly-preflight-v16` SHA `fbbb8234cb051a087e57bd706f06773d6421ce9ff9dced8e55023ae12fbc4b6f`。`ruff-v15` 的 format-check 未通过原日志保留，未计作最终绿。

与 attempt7 登记比较，661 项仅 controller/runtime 文档 SHA 改变，其余 659 项及外部仓库登记相同；九案、参数、评分、顺序、时限和阈值保持。只追加本报告，未启动服务、模型或测试，现结束并停止读写。

## Attempt 8 Recovery and Cross-user GPU Evidence

2026-09-16 独立只读复核：**剩余 Critical 0、High 0，允许 attempt9 setup**。沿 F-07 接受明确的跨用户证据替代，正式提交/tracking 与实际九案继续待完成。

| Frozen object | SHA-256 |
|---|---|
| 控制器 | `b0543d422846e2b247dc619ad5f8a6552dddc44aa59838ffe2e2472f02e6dc31` |
| `final-phm-runtime.md` | `13cc5b55ae1f2bced8a8e8c966a4a48dba59700d6b266dffcf863b2478625a7c` |
| 661 项准入清单 | `00e9c4bf25ac04b8a7fe86bbac1d7d39a84ef01a202158cad9eea612c8a965c8` |
| attempt8 原恢复记录 | `83c7a3083ac2ca6f321d1c9546db7553fca7b1eb821279ddcbed4aedf87430cd` |
| 原失败日志 | `0c0b37f2d7074ac1515cb65e32fcfe3d69a6d2c6b50368c1786eed9964225f62` |
| 恢复日志 | `7ca0a8e90065bf657f2dcb801471fa7d5a45c92c9dc345786479e26defca3ee5` |

原失败明确发生在列举系统 Ollama runner `/proc/86856/fd`，为 PermissionError。attempted/completed 为空，九案全部 not_executed，无 cases 结果，provider 只有配置文件。恢复证据中 RAG compute PID 86407 的完整身份属于已登记 owner 的原进程树，两个 `/dev/dxg` 句柄为 `[20,29]`；原 NVIDIA used_memory 仍为 `[N/A]`。同记录保留固定权重 runner 86856、同 alias/digest、65536 窗口及 size_vram=11325940352，未伪造不可读取的 runner fd 清单。

当前 `load_gate` 不再把跨用户 runner fd 可读作为前置条件，也没有提权或新增忽略 PermissionError 的分支。Ollama 侧必须通过冻结 daemon/二进制/unit 身份、全线程唯一直接 runner、固定权重 argv、实际唯一 alias/digest/65536 resident、正整数 size_vram，预热后仍核完整 runner 与 resident 身份不变。RAG 侧继续要求 NVIDIA compute 清单与 owner 进程树唯一交集、实际 `/dev/dxg` 句柄及后续完整身份不变；相关读取错误仍会停止。案内独立整卡采样和至少 768 MiB 余量门禁保持。

F-07 本次状态为 defended-with-alternative：可接受以上联合证据支持本机共享 GPU 归属，不能将 Ollama 报告的 size_vram 当作独立逐进程实测值，也不能声称全层物理驻留或精确分配比例已由此证明；RAG 的逐进程显存继续为 null。正式预热仍须实际落盘完整联合证据，本轮 setup 失败不提前视为通过。

恢复已核：八个服务 owner、三个实例原 owner 均与各自原件一致；DB IDs 25/26/27 与三 seed binding 精确对应，删除成功并有 DM 空键后验。alias 删除前 daemon/digest 与本轮登记一致且 resident 严格为空，最终 alias absent；实例/模板/进程/端口终态保存，三个保留容器记录与原登记完全相同。共享 documents/parent 物理 SHA 仍为 `a28bdc13…/edde7a9d…`，失败隔离目录保留，未见超范围删除或质量题重派发。

已读回最终 `ruff-v17`（`ce04ce92…`）、`self-test-v17`（`0e36869a…`）、`admission-test-v14`（`04971ee6…`）及 `readonly-preflight-v17`（`8809fbc88d7a016df456690a8e5fd60ee5c0c23782c34b200d59b176a43bedef`）通过记录。它们不替代正式跨用户部署后的原始证据。661 项准入仅 controller/runtime 文档变化，其余 659 项、外部仓库登记、九案和全部评分/资源阈值未变。本轮仅追加此文件，未运行测试、服务或模型，现停止读写。
