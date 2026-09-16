# Critic Report — Final PHM Runtime Protocol

**Review object**: `final-phm-runtime.md`，对照requirements/design/final-holdout、冻结selection及现有live runner、session、recorder、bridge、入库和所有权代码。

**Review mode**: 冷路径运行协议的完整证据与生命周期评审；不变更生产热路径，不作模型质量保证。

**Review date**: 2026-09-16。

## Disposition

- 初审Critical 0、High 2；两项均已被主任务采纳为明确的冷控制器设计替代，修订读回后剩余设计C/H为0。
- 可进入临时控制器实现与密封门禁验证；正式派发仍须通过协议要求的控制器独立实施评审与实机前置检查。没有提前确认九案结果或清理成功。
- `praise (non-blocking)`：候选与九案/27事实门槛未因原生30/45结果改变；新boot重新建立实例与路由身份；入库、模型加载、provider终态及评分证据分别登记，保留未知与未执行项。

## Findings

### F-07 — Current load ownership and shared residency need independent evidence

`issue (blocking, must-fix)`；本feature连续编号，设计修订后不再阻止冷控制器实现。

- **id**: F-07。
- **severity**: High。按critic §2边界/失效路径未闭合；本项仅影响冷路径归因与资源管理，未声称生产热路径已发生故障。
- **location**: 初稿`final-phm-runtime.md`的Seeding and Service Startup与清理段；`runner.py:375–399,507–550`，`configure_phm_component.py:97–113`。
- **symptom**: 相同alias已被外部加载时，runner只从当前tags取digest、拒绝异名驻留，不能证明加载属于本轮。RAG检索正控可以在CPU工作；整卡GPU有占用也不能证明BGE驻留。runner采样线程异常退出后，旧的非空样本加`not sampler.is_alive()`仍可能成为complete证据。
- **impact**: 可把外部模型或非共享资源场景计为本轮16GB共享配置，或在失联采样后继续使用旧资源值；清理也缺少“本轮自有加载”的依据。违反REQ-004/005及不可用不计质量分的证据要求。
- **root_cause**: alias、检索可用和已有样本都是局部状态，不能代替固定加载身份、BGE实际GPU归属和持续采样证明。
- **recommendation**: 在冷控制器冻结0.24二进制/version、权重层及show模板；首载要求严格空驻留且本轮alias不存在，从已核对本地base创建、保留原流。加载后绑定当前boot/daemon/唯一runner完整身份和实际65536窗口，每案前后复核；RAG显式cuda/CPU配置、当前GPU compute PID和本轮来源正检索共同证明共享。另设记录时间戳、alive/error、缺测及最大间隔的独立采样器，失败保持原始记录、主验收unknown并停止后续派发。仅当前身份仍匹配的本轮load允许卸载/删除alias，不停止系统daemon。
- **verification**: 控制器密封负控覆盖初始同alias驻留、外来alias、daemon/runner替换、RAG仅CPU或GPU PID消失、采样线程异常退出但旧样本仍在、None与过期/缺口样本；均须禁止下一派发和错误卸载。正常共享与完整采样正控另列。真实实机证明须在本boot重建，不能使用旧运行owner。
- **status**: 设计等价替代已采纳，按`defended-with-alternative`进入实施；未标closed，控制器实现、验证与提交仍待归档。

修订读回：协议现已明确空态与新alias、固定后端与show、每案前后LLM/RAG GPU身份、独立时间戳采样及自有load清理。已有runner不承担这些新增证明，不要求修改生产评分器。

### F-08 — Safe or acknowledged abort does not prove every request is terminal

`issue (blocking, must-fix)`；设计修订后不再阻止冷控制器实现。

- **id**: F-08。
- **severity**: High。按critic §2超时/缺证据边界未闭合；可触发提前推进，不是要求消除所有模型失败。
- **location**: 初稿`final-phm-runtime.md`的Dispatch and Terminal Rules；`runner.py:442–446,502–504,521–533,635–638`，`session.py:102–109,164–170`，`recorder.py:140–174,205,277–294`。
- **symptom**: probe或business超时但abort返回true时，runner仍可能保留`safe_to_continue=true`；CLI仅凭该字段决定是否继续。recorder在接收请求时创建目录、写request，而record在结束时才落盘；runner只glob已有record，可能遗漏仍在途或尚未完成归档的请求。已发现子集全completed不等于请求全集终态。
- **impact**: 可在前案未完成时派发下一留出，或把不完整provider集合当作清理依据；污染顺序资源比较并丢失晚到证据。abort的HTTP确认也不能改成模型成功或后台已停止的证明。
- **root_cause**: runner的局部安全标记、abort确认和provider已落盘子集被赋予了完整调度终态的含义。
- **recommendation**: 冷控制器直接逐案调用既有`run_case`，不用CLI自动循环；推进要求status=completed、三轮probe/business终态、safe=true及全部证据门禁。记录案前provider目录全集，动态核对新请求目录与request/response/record一一对应，核对本session及无在途业务，并复查OpenCode idle。超时、缺流、身份变化保存已完成/未执行清单并停止派发；未知时保留相关服务，不将abort或清理提升为质量分。固定三轮，每轮probe+business共用180秒，不能宣称整案180秒。
- **verification**: 密封负控覆盖abort=true但probe超时、部分completed record加一个缺record请求目录、晚创建请求、缺原流、OpenCode仍busy、桥接隔离、owner替换；均不得推进/自动清理。三轮全部完成、完整provider集合和正常owner的正控通过；原模型错误答案仍保留0，不修改原评分。
- **status**: 设计等价替代已采纳，按`defended-with-alternative`进入实施；未标closed，完整终态门禁的实现与验证待归档。

修订读回：协议已明确直接run_case、三轮完成与动态请求全集、idle/无在途联合门禁、abort语义及3×180秒。不能把未来控制器门禁的设计声明写成当前已有真实证据。

## Other Contract Checks

- 原`live_prepare.py seed`会无条件POST公共SYN-TURBO，再写各业务对象。修订协议已改为只读核公共模型与三seed全部业务键，再按41/52/63各调用seed_case一次；任意部分失败保留成功项、停后续，不通过重跑CLI补齐。每seed的256行和数据库绑定仍使用原fetch_bound_series验证，不从oracle构造回包。
- `live_bridge`默认raw；修订已显式冻结compact、`render_tools(..., enhanced=True)`及工具SHA，保留private raw与完整投影验证。P4只用于部署参数等价，不把P12原生提示注入PHM。RAG none/T0/4096/ollama及BGE cuda、reranker CPU明确登记，不从profile名称猜测。
- recorder固定11436、上游11434、目标alias/tokenizer和`<run-root>/provider`；OpenCode实际baseURL指向recorder。该安排与runner读取路径一致，可避免旧路径错配再次使完整请求不可见。
- 新静态gateway规则不载入旧动态端口；实例实际有效双文件hash、manager模板（包括restart_always=false）、loopback监听及infer/state路由仍由既有verify_owned_instance核对。运行控制器需在当前boot包住此原函数的进程证明，不复用旧boot owner。
- 六份手册按冻结SHA上传/复用并等待indexed；正检索不得预先调用本案算法工具或把正确最终答案写入工作区。正式会话、工作区、业务任务和registry均归属新运行目录，原oracle保持隔离。
- 评分仍使用固定九个ID和27个末轮事实。错误答案、漏工具属于模型质量失败；已返回证据损坏或资源不可核验属于unknown，不能互换。因协议停止而未执行的剩余案保留在九案分母，不删除、不择优重跑。

## Admission Conditions

控制器冻结前必须把采样间隔阈值等具体数值、完整argv/env非秘密配置、所有语料/工具/source SHA与实例/容器清单写入执行登记；不可在见到模型成绩后更改。按F-07/F-08完成密封负控及独立实施评审，再运行本boot实机前置门禁。真实RAG驻留、九案链路和清理尚未执行，本报告不把它们提前判为通过。

本轮仅读取文档与源码并写本报告；未运行模型、服务、测试、下载，未修改业务代码、关联仓库或原始证据。
