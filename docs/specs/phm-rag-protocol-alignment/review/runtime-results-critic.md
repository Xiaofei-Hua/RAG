# Critic Report — Post-fix RAG Runtime Results

**Review object**: `data/phm_system_eval/thinking-context-v1/rag-protocol-controls-v1/`的登记、报告规则、18案及对应原始证据；派生`phm-thinking-context-rag-protocol-controls.json`和主报告新增的`RAG Post-fix Runtime Controls`节。

**Review mode**: 有界结果审查；仅文件读取、JSON/SSE解析、SHA及纯数据重算。

**Review date**: 2026-09-15。

## Summary

- Critical: 0；High: 0；Medium: 1（F-05，验证范围文案，已更正）；当前无结果准入阻断。
- 475份引用文件SHA全部匹配。独立核对18案、36份原始provider请求/响应及其468个派生字段、1189条资源样本和六组归属/清理记录，未发现数字、评分字段或原始终态被改判。
- 可以将本组作为修复后的短输入RAG协议/配置对照。不能称为18个完整成功、长上下文实验、新留出或整套PHM工具能力验收。
- 本critic没有运行测试、模型、服务、下载或实时进程/端口检查；清理结论依据持久化的身份、退出及驻留记录。

## Verified Results

| Condition | HTTP 200 / 502 | Fact mentions: true / unknown | Source ID: true / false / unknown | Source file: true / false / unknown |
| --- | --- | --- | --- | --- |
| none / T0 / 4096 | 3 / 0 | 5 / 0 | 2 / 1 / 0 | 3 / 0 / 0 |
| high / T0 / 4096 | 2 / 1 | 4 / 1 | 0 / 2 / 1 | 2 / 0 / 1 |
| high / T1 / 4096 | 3 / 0 | 5 / 0 | 1 / 2 / 0 | 2 / 1 / 0 |
| high / T1 / 8192 | 3 / 0 | 5 / 0 | 2 / 1 / 0 | 2 / 1 / 0 |
| high / T0 / 8192 | 3 / 0 | 5 / 0 | 1 / 2 / 0 | 2 / 1 / 0 |
| none / T0 / 8192 | 3 / 0 | 5 / 0 | 2 / 1 / 0 | 3 / 0 / 0 |

固定分母是六条件×三请求的18案，30个预登记事实位置。字面事实计数为29个true、1个unknown，没有将该unknown改成false/0；来源ID为8 true、9 false、1 unknown，文件名为14 true、3 false、1 unknown。它们是分开的诊断字段，没有据此新增复合通过率。每个条件的第二、三案重复同一当前手册问题，不能把18案当18个独立场景。

全部案件有终态，17次HTTP200、1次502、零客户端超时；完整HTTP测量均小于180秒。主报告表中18个延迟与原件按两位小数一致。每个请求的trace回显、唯一POST日志、handler状态/耗时及对应provider时间窗匹配；各案provider集合无重叠，合并后恰好覆盖全部36个目录，没有遗漏晚发目录或额外执行。

### Failure and Truncation

- `high-t0-b4096/case-1.json`保留502及“模型未返回可展示内容”。对应provider `77a0faa778164a15b24034e982c6313c`上游HTTP200、`finish_reason=length`、4096输出token、可见content为空。该案事实字段为`{"17": null}`，来源字段也为null。
- `high-t1-b4096/case-1.json`虽然HTTP200且正文已提及17天及完整`WARMUP-OPT-V2`，结尾来源字段只到`WARMUP-OPT`。原provider `37957dc39f4c4489830556581e23e145`同样为4096/length。因此保留字面命中true和`manual_visible_truncation=true`是合理的，不能将该案称为完整交付成功。
- 阅读其余可见回答未发现目标事实矛盾；旧999天/SYN-IGNORE在答案中用于排除废止版本，不是采用旧值。这种人工核对不替代未登记的严格答案评分。

## Actual Protocol and Budget

36份实发都使用`max_tokens`，均不存在`max_completion_tokens`；实际预算、温度及`reasoning_effort`逐条匹配所属条件。12个none调用没有模型reasoning正文，24个high调用均有reasoning正文。

每条件两次fast生成、一次图内intent、一次工具选择、一次Grade及一次最终生成，共六次provider调用。按实际system提示与输出分开识别后，共18次generation、6次intent、6次tool_selection、6次Grade；派生分类一致。六个Grade均为`binary_score=yes`，六组实际日志均记录`relevant=True, next=generate`，没有重复Grade→rewrite循环；intent的`intent/confidence/reasoning`对象没有误算成Grade答案。工具选择均以`tool_calls`结束，不能把该有限RAG检索调用解释为整个PHM的自主工具验收。

六份最终生成的provider SSE均有`stop`、`[DONE]`及非空content，拼接正文与RAG可见答案一致（图回答另有应用附加提示）。六份都没有usage：`input_tokens/output_tokens`保持null，而不是0或按耗时估计。其他30份供应端usage与原响应逐字段一致，已知输入范围186–1714。结构化Grade同时含较长reasoning和很小的completion_tokens，报告已保留这一限制；这些计数不能被宣称为完整推理开销分解。

`effective-budget-witness.json`的high/T0第一题对照成立：两份实际请求仅`max_tokens`不同，输入均报告699 token；4096时空content/length，8192时报告5031输出token、stop，并回答17天和正确来源ID。前者12485字符reasoning确为后者14954字符reasoning的完整前缀。这是单个已暴露短题上预算有效扩展的直接证据。T1/8192对应题仅生成3037 token，不能把其改善同样单独归因于突破4096上限。

## Resource and Ownership Evidence

1189条样本均有GPU与系统数据，覆盖全部18个HTTP窗口；最大相邻间隔为0.593861903秒，未超过冻结的5秒。整卡峰值14519 MiB、最小余量1784 MiB与派生一致。这里是整卡采样结果，不能把`/api/ps`分配估算或进程环境直接升级为逐组件物理显存证明。

六条件加载前实际`models=[]`且没有runner；加载后各自取得唯一runner。保存的daemon均为同一PID208/start_ticks309/boot及argv；六个runner不同，每组加载后、三案前后、卸载前的完整绑定均一致。36份shared前后记录均匹配本组RAG进程及BGE CUDA/reranker CPU配置，health中预定reranker与Milvus条件成立。

六组RAG与recorder各自的启动owner、停止前owner/成员相符；真实server PID同时出现在组成员和Started/Finished日志中。所有组结束记录均为成员空、端口关闭。六个模型卸载均保存`done=true/done_reason=unload`，每组又保存驻留→空列表的两次观察。没有把原系统Ollama退出作为清理手段，也没有用“健康”代替原请求终态。

需要保留检索边界：`high-t0-b4096`、`high-t0-b8192`、`none-t0-b8192`的预热日志各有Sparse M3 `list`无`keys`导致降级为空的警告。已有实际证据返回和Grade输出仍可按原记录使用，但health通过不代表所有检索分支无降级。本轮没有据此扩展修改生产检索逻辑，也不把该警告归为502或预算效果的唯一根因。

## Finding

### F-05 — Do not claim a simulated 900-second observer validation

`suggestion (blocking)`；文案已修订，无剩余阻断。

- **id**: F-05（续本feature运行控制评审F-01–04）。
- **severity**: Medium；critic §2的验证范围欠准确。属于冷路径报告错误，本18案没有触发该分支，不是实机超时被错误改分。
- **location**: 主报告初版`RAG Post-fix Runtime Controls`关于“900秒晚到终态观察仅有控制器模拟验证”的句子；对照本目录冻结控制器的`self_test`和`controller-self-test-v3.log`。
- **symptom**: v3三项transport控制调用`request_case`测试180秒截止语义；`self_test`未调用`await_terminal`，却将这份自测表述为900秒观察的模拟验证。
- **impact**: 夸大特定后台观察分支的执行验证覆盖，使读者误以为该分支已有负控证明。
- **root_cause**: 将HTTP截止/晚归判定与后续trace/provider终态观察合并叙述。
- **recommendation**: 明确区分：HTTP截止与晚归有密封模拟；本18案未触发超时后的900秒观察；正常trace/provider终态由本轮实际记录核验。
- **verification**: 已纯AST确认冻结`self_test`没有`await_terminal`调用，并读回修正后的报告：上述三种范围现已分开。原475份来源及案件评分没有因此改写；不要求为本次文案勘误重跑实机。
- **status**: open（文案修订已验证；待defender/tracking归档，不把文案勘误写成生产代码测试closed）。

## Acceptance Boundary

`praise (non-blocking)`：原502、HTTP200截断、缺usage和来源缺失都仍可见；预算见证使用同题原始请求，未修改输出或借用其他条件的成功来覆盖失败。

4096/8192是输出预算，65536是模型窗口，已知短输入计数不能推出4K/8K/16K乃至64K输入能力。本组是固定顺序、单次重复暴露题的探索对照；T1随机性、检索/缓存、运行时点及结构化usage限制都应保留。新原生45案及真实PHM九案留出尚未执行，不能提前宣布最终选型或验收通过。

本轮仅新增本评审文件，没有修改生产代码、原始数据、分母或评分，也没有审计其他历史系列。
