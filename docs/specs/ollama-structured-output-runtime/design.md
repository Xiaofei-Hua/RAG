# Design

## Evidence and Research

见grounding-entail-contract/validation/nli-v1-results.md；官方0.24.0 routes.go:2332只对gemma4立即施加约束。开发者公开复现[#14645](https://github.com/ollama/ollama/issues/14645)追踪到[#15901](https://github.com/ollama/ollama/pull/15901)修复；[0.31.2发布说明](https://github.com/ollama/ollama/releases/tag/v0.31.2)明确无思考结构化输出修复。本机带正确schema仍三次坏JSON与代码相符，不只依据文档猜测。

## Strategy and Cost

使用官方固定v0.31.2 Linux amd64发布资产，解压至忽略的本机实验目录，禁止运行远程安装脚本或覆盖/usr/local。创建专用网络命名空间rag-contract-0312-20261029，只启用lo；候选服务、所有实验controller/worker及健康读取均在其中执行，服务OLLAMA_HOST=127.0.0.1:11434、OLLAMA_NO_CLOUD=1，以现有ollama用户启动。将release和/usr/share/ollama/.ollama/models分别bind到专用/tmp/rag-ollama-v0.31.2-20261029下并remount bind,ro，OLLAMA_MODELS显式使用models-ro，OLLAMA_NOPRUNE=1（不pull/create/delete模型、不改旧权限）。日志/PID记实验目录。不变更系统service、依赖或原.env。命名空间没有外部网络，失败退出，禁止回宿主推理。

原127端点、_local_ollama和configure(root,local_required=True)不变，无需放宽应用或隔离runner的端点契约。启动controller前在同一命名空间确认/api/version为0.31.2；健康失败或不是该版本则停止。实际HTTP记录完整endpoint，另保存命名空间/服务版本记录，避免将宿主旧服务误当候选。无真实调用期间修改代码/HEAD。

下载/磁盘/启动成本单列，不算单次核验收益。正式首槽前查看原服务已加载模型，若驻留则用原native空请求keep_alive=0无推理卸载并确认释放（不停服务），整轮不向旧服务发推理，并记录资源操作；不能混合CPU回退时延。只在同一轮两臂比较收益，旧0.24结果仅根因证据。若驱动或下载不可用，保留记录另选路线，不自动升级驱动。

## Validation

先独立critic/defender设计评审；不允许复用旧cache。冻结0.31.2的P0/P1三轮162，全部27case对象与旧protocol不改，原严格格式/事实门槛不改。0warmup；开跑前在对应命名空间记录版本/模型/是否加载，运行日志确认CUDA33/33，全部实际请求/重试/未知保留。必要时可使用不推理的_debug_render_only验证单user模板，其请求单列，不混作模型调用。

生产代码没有新增内容，已完成2376后端矩阵和NLI实现红绿不重复。独立全文实审所有rationale/事实；通过后另冻结新QA36与后续Fast方案，不授离线全部指标或第3/4默认资格。性能报告两臂P50/P95/输入输出tokens/物理调用数与失败，不把None当0。

## Invariants and Rollback

系统安装及原API保持。新进程只处理合成公开测试资料，loopback、不上传或请求云；不改证据/阈值/预算/声明分母与检查后发布。回滚先终止本次候选server/controller/worker并确认专用命名空间没有存活进程，再删除专用命名空间和卸载两处实验只读bind；不能仅删名称留下后台推理。旧宿主服务继续可用。模型权重由现有registry读取；不迁移持久化数据。运行时升级可能改变其他模型行为，因此默认迁移必须等该组合完整质量和耗时验证；本阶段不自动部署。


## Review Repairs

F-01：configure本身会导入冻结端点常量，故接受父进程首导入前设置+已有local_required参数的最小替代，不通过事后env假装切换。

F-02：新服务启动会fixBlobs/prune，故禁用prune并用只读bind模型挂载、降权ollama身份，不能靠“不调用pull”声称只读。仅对实验挂载使用sudo；不改旧树权限/文件、不root裸启，需迁移则停止。退出指定新PID后卸载实验挂载，原系统服务不受停启影响。


## Preparation Record

2026-10-29：首尝试受home遍历权限阻止，第二次改为/tmp两处只读bind后受宿主*:11434监听占用阻止。两次均未推理；两端健康读取均返回0.24.0及空驻留模型，不能计作候选成功。保留日志及临时IPv6 runner验证记录，撤回不再需要的IPv6分支。两位独立评审接受上文专用仅lo命名空间的最小替代，服务本身仍runuser降权为ollama；WSL root入口仅处理隔离资源和降权。显存仍全局共享，整轮模型互斥要求不变。

## Minimal Backport Alternative

新版NLI的格式81/81但事实69/78、Fast非适用同wire题新增版本/型号混淆，暂不整体升级。P2证据前提提示设计已经独立评审，仅保留未编码；先隔离运行时因素。官方[#15901](https://github.com/ollama/ollama/pull/15901)只将forceImmediate从gemma4专名改为builtinParser非nil且HasThinkingSupport、req.Think显式false。已核对0.24 routes.go相同结构及parser接口，无需移入新的llama-server路径。采用该最小修复的假设是恢复原引擎原提示的格式约束，避免为全新引擎的其他行为同时修改多个业务提示；效果仍须实测。

官方[0.24构建说明](https://github.com/ollama/ollama/blob/v0.24.0/docs/development.md)及go.mod要求Go1.26.0、CGO和C/C++工具。本机已有gcc/cmake/ninja，Go缺失；下载固定官方Go1.26.0 linux-amd64到忽略实验目录，不系统安装或升级其他依赖。官方v0.24.0完整源解压至tests/integration/_ollama_runtime_build/（本机精确忽略，不提交vendor树），使临时上游测试仍位于tests子树。保留源码来源、实际单点diff、构建命令/日志/二进制版本，不新增全库哈希门禁。

保持v0.24.0源码的原生引擎路径和当前同版本GPU推理库，不把0.31.2库混入链接/搜索路径。StartRunner通过os.Executable启动自身，所以go build会重建包含CGO的同源runner，产物不是原发行二进制；不能宣称二进制或跨构建输出恒等。先审阅并运行上游#15901扩展qwen3.5的mock回归在原代码上的红结果，应用路由单点再绿；Think=true、无format与现有gemma4路径继续上游回归。实际服务仍独立仅lo netns、ollama用户、readonly原模型挂载、NOPRUNE/NO_CLOUD；实验release目录只放构建产物与明确同版库路径。若构建必须替换推理组件或改变模型模板，应停在新设计阶段，不能称单点回移。

保持原应用P1提示/schema/4096/none，新增27×2×3冻结阶段中的对照两臂仍只差single契约；未修补0.24原失败保留单列。全部真实HTTP/原始JSON/标签和rationale实审，格式81/81、事实78/78及逐槽不退步不变。若原生精确组合不能通过才回到P2设计。候选正式Fast/QA也必须使用最终回移组合，原0.24数值对照只隔离算法方向，不自动授部署资格。回滚仅停止/移除本次实验资源，系统原服务与实际.env保持。
