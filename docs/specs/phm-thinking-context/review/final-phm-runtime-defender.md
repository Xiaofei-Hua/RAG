# Defender Report — Final PHM Runtime Protocol

**Review date**: 2026-09-16

**Scope**: `final-phm-runtime.md`，本feature的requirements/design/final-holdout及现有runner、session、recorder、live bridge/gate/ownership/resources、入库接口。先独立核源码，再评估critic提出的F-07/F-08。仅静态阅读；未运行模型、服务或测试，未修改原始数据及业务代码。

## Decision

修订后的协议 **Critical 0 / High 0，可进入冷控制器实现与密封验证**。正式九案派发仍须等待该控制器冻结及独立实施评审。本结论不表示控制器已经实现，也不预判候选通过；原生30/45失败不改变本次独立PHM候选或门槛。

| Finding | Severity | Decision | Basis and accepted alternative |
|---|---|---|---|
| F-07 | High | defended-with-alternative | 现有runner不足以证明本轮模型加载归属及持续采样有效性；协议第21–27行新增空态加载、daemon/runner/RAG GPU身份与独立带时间戳采样守卫。 |
| F-08 | High | defended-with-alternative | safe/abort与已发现record子集不能代替整案终态；协议第31–35行改为逐案直接调用、三轮六次完成、动态目录全集及无在途请求门禁，未知不清理。 |

## Five-step Adjudication

### F-07 — Load Ownership and Shared Resources

1. **Fact**：`runner.py:375–389`只排除异名驻留，不能排除同alias由外部预先加载；`:390–399`的采样线程没有异常状态及时间戳，`:507–516`以join后不存活作为sampling_complete。线程中途异常退出、只留下早期正常样本时，现有汇总仍可能通过。此项由defender独立指出，并非仅依赖critic结论。
2. **Reachability**：同alias既有驻留可被误归本轮；采样线程退出后，各次dispatch仍只检查旧样本数值。它们分别影响清理权限与16GB共享资源结论。
3. **Cost / impact**：影响为High；复用既有身份、空态及独立监控机制的冷控制器修订成本有限，无需改其他组件或热路径。
4. **Scope**：属于REQ-004的真实共享GPU证据及REQ-005的可复现运行协议。
5. **Alternative**：接受修订后的空ps及alias不存在门禁、本地base建alias原始记录、当前daemon/唯一runner绑定、实际RAG GPU compute PID与正检索、逐案前后重验；只有本轮load允许卸载/删除。独立采样器须覆盖案首尾、记录单调时间/异常/存活/间隔，不能以旧runner线程退出单独宣称完整。设计替代已明确，实际正负控和实机证据仍待后续。

### F-08 — Complete Request Inventory and Terminal State

1. **Fact**：`session.py:102–111`的abort确认仅来自接口返回true；`runner.py:442–446,502–505`可据此保留safe为true，main在`:635`只检查safe。另`:517`仅遍历存在的record；`recorder.py:147,205`先建目录/写request，而record在finish中才落盘，故已完成子集不能证明没有在途请求。
2. **Reachability**：中断时OpenCode确认abort，但另一个目录尚无终态record；仅依靠safe及已发现records可能继续派发或清理。不能把接口确认等同服务端生成、算法业务请求均完成。
3. **Cost / impact**：误续案、误清理及缺失证据会破坏固定分母和安全归属，影响High；外层全集门禁为有限成本。
4. **Scope**：属于本次九案调度与终态管理，不能推给评分器自行处理。
5. **Alternative**：接受不用runner.main、逐案调用同一run_case；要求status completed、三轮probe/business全完成、safe为true，再核案前后动态目录全集与本session归属、request/response/record及原流终态、OpenCode idle和无在途业务请求。缺件、未知目录或超时保留服务与未执行清单；不因abort成功放行。本轮不改评分，也不把未知转换为模型0分。

## Reuse and Executability

现有`live_gate.py`能核已完成工具的public/private原件哈希、投影、工作区、实际数据库行hash与新算法执行输入；`live_ownership.py`能核实例进程、有效源码文件、manager响应、loopback监听和实际gateway匹配。`live_resources.py`同时核容器预算、实际发布端口与完整网络集合。这些机制可继续复用，控制器补生命周期边界即可，无需另建真实链评分器。

入库路径修订必要且足够小：`live_prepare.py:203–216`无条件POST公共SYN-TURBO，原版`AircraftConfigService.java:47–52`对已有模型拒绝。新协议改为只读核验公共引用，三seed全部业务键先预查，再逐seed调用现有seed_case一次；其256行CSV读回、sortie/item/table关联及输入hash机制保留。部分失败停止并保留已成功项，避免整批重入库。

已明确沿用compact及enhanced工具定义，避免`live_bridge.py:215`默认raw造成候选漂移；recorder真实上游、端口、alias/tokenizer及`<run-root>/provider`路径与runner读取一致。RAG none/T0/4096/ollama方言、BGE cuda/reranker cpu和OpenCode high/T1/top_p .95/8192分别配置，不由P4名称推断。每轮probe与business共享180秒，三轮最多540秒请求预算，与原生整案180秒区别已写清。

## Implementation Admission Checks

控制器实施评审需看到：冻结精确九个唯一case及候选/语料/工具/权限SHA；采样最大间隔阈值在派发前明确冻结；同alias已驻留、daemon/runner替换、采样异常/停止/过期、空record子集/缺原流、abort为true但未完成等负控均阻止续案与自动清理。RAG GPU proof必须来自当前进程和本轮预热，旧boot或仅配置cuda不能代替实态。以上是既有设计的验收项，不要求扩大业务改动。

质量失败可成为结论，已知模型0分与基础设施null保持区分，未执行案仍保留在九案分母。新目录完整保存HTTP/provider/工具证据，既有不可逆入库记录不为取得成功而重写。

## Limits

本协议验证有阶段指导的选定真实PHM链，CSV落DM、IoTDB旁路；不代表自主规划或全部PHM功能。九案仅三个新基础情境跨三档历史目标，实际完整输入可能大于正文目标；不得把它们称为九个独立模板或64K填满测试。report≥8/9、链9/9、末轮事实≥25/27及768MiB余量保持联合边界，严格JSON另列。F-07/F-08设计替代获准，实现、实机证明及commit/tracking均未提前closed。
