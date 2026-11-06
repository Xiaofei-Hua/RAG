# Cold Results Critic — Reasoning Fallback

## Decision

独立核对冻结 `aefd75a` 的三槽实际请求及完整SSE：**T 0/3完整通过，不准入生产退路。** 实际思考已恢复，但质量未闭合。全部输入均严格等于原B删除reasoning_effort，三源/messages/温度/预算字段未变。三次是同一暴露题重复，不是三个独立问题。未运行模型、测试、编译或新增token计数工程。

证据：`data/eval/readiness-recovery-20261025/reasoning-fallback-cold-v1-20261106/results.json`。

## Observed Quality

| 槽 | 首正文 ms | 完成 ms | 完整裁决 |
|---|---:|---:|---|
| T1 | 35738.745 | 38824.335 | FAIL：两属性主数值/换算正确、无旧别名，但丢双方85 Pa，尾部续出角色token及伪user中文对话。 |
| T2 | None | 84925.874 | FAIL：有思考，无任何正文；不是成功拒答，首正文None不补零。 |
| T3 | 35771.206 | 38842.722 | FAIL：正文和思考与T1相同，缺条件及伪对话重复。 |

三次均HTTP200、stop、DONE、error None，SSE重构与落盘一致；usage全None。T1/T3的伪角色段直接存在于原始content：`<|endoftext|><|im_start|>user`，不是第二个真实用户请求或发布处理造成。两方引用编号仍可追溯，但改成英文 Evidence 标记；核心失败已由条件遗漏/伪对话确定。

### F-CRF-COLD-01 — 现有4096运行配置下思考退路仍未交付完整答案

- **id**: F-CRF-COLD-01
- **severity**: High；拟用作生成退路的完整事实/条件和可交付正文边界不成立。当前只冷实验，不冒称已产生新生产回退。
- **location**: `results.json` slots 1–3 的原始content及完成收据。
- **symptom**: 两槽缺85 Pa并续伪用户对话，一槽无正文，三槽均未满足完整义务。
- **impact**: 正确主数值或非空思考不能作为可用答案；该组合不能据此取得实际API/默认资格。
- **root_cause**: 可确认思考路径已执行，运行窗口确实约束T2；全部三槽具体失败不能仅归因于窗口，见下节。
- **recommendation**: 保留0/3并收束本冻结候选；窗口诊断与短上下文无思考的证据选择问题分开处理，不继续叠提示或重判旧槽。
- **verification**: 后续如另冻窗口探针，只按新配置的绝对完整质量及窗口收据判断；它不能追溯修复本轮，或替代多题真实API验证。
- **status**: open（当前候选不准入；不要求无限追加同向试验）

## Runtime and Budget Evidence

**已确认：不是4096硬输出cap或工作超时。** 本地Ollama0.24 `openai/openai.go:103,584–585` 仅识别max_tokens并映射num_predict，当前max_completion_tokens字段未起该作用。模型params没有num_predict/num_keep覆盖；`api/types.go:1073–1076`默认为-1/4，`llm/server.go:1620–1623`将负数限制为10×ctx，即当前40960。三个结束原因都是stop，而非length；38.8/84.9秒也未达180秒工作预算。60秒读取超时是流读取间隔，不是总时长上限。

**T2存在越窗证据，但不是直接shift日志。** 现有SSE含6823个非空、纯reasoning事件、0正文事件。`runner/ollamarunner/runner.go:750–851`每次采样至多一次非空flush；`openai/openai.go:325–347`只在thinking/content混合时拆事件，T2无这种混合。因此可推生成token下界已超过4096，不能把6823当精确provider usage。`server/routes.go:2510`默认允许shift，runner第555–566行在超窗时调用ShiftCacheSlot；cache第279–323行会丢弃旧历史，必要时清cache重处理。结合前后/api/ps ctx4096，T2确需走窗口推进/滑移，属于实际触发的运行约束。

**尚未确认：T1/T3越窗及三槽统一因果。** 它们各有3111个非空流事件，缺实际prompt/eval token总数，不能同样证明越窗。reasoning字符数不是token数。当前有效日志是 `runtime-restored-20261106/server.log:578–582`，只有本次请求完成记录，没有DEBUG级shift、精确移除位置或token计数；旧runtime日志停在10月30日，不可借用。未观察到本次初始prompt截断警告，但这也不能代替完整token收据。

上游[Ollama #14939维护者说明](https://github.com/ollama/ollama/issues/14939)将另一Qwen3.5实例的已记录滑窗与连贯性丢失相联系，并建议增加窗口或限制生成长度。这是机制旁证，不证明本地T1/T3的伪对话或漏条件由同一原因造成，也不保证8k即可修复。

## Next-step Boundary

现有证据足够否决本4096退路，不足以断言所有复杂比较必须无思考，或只增ctx就能合格。另行有限窗口探针可用于观察真实token/窗口及绝对质量，不新增计数工程、不把历史B/T耗时当同期配对收益。

另一方面，B/M的错误在短的无思考生成中已经存在，扩大窗口无法解释该既有错归；应优先独立检验typed覆盖后是否仍需强制补入无支持第三源，同时保留冲突/负证据及未表达义务的安全退路。两条证据链分开，独立控制任务优化也不因自由生成失败而自动撤销。
