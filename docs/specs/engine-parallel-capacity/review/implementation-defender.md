# Implementation Defender — Engine Parallel Capacity

**Date:** 2026-11-06  
**Decision:** 当前实现无未解决阻断；允许在既定独立namespace中冻结执行8 API。未授予N2收益或默认资格。  
**Scope:** 独立只读核对三个冷工具/测试与复用清理路径；未读取另一实施报告，未运行模型、GPU或测试，未修改tracked文件/HEAD。

## Finding and Resolution

| ID | Severity | Decision | Evidence / verification |
|---|---|---|---|
| EPC-D01 | Medium | 最小修正已核实 | 初版外层只终止application进程组，而原API使用独立进程组，900s超时可能遗漏自有API。当前 service.py:115–129直接以目标用户运行sys.executable，去掉runuser/uv中间包装；mixed.py:272–279把SIGTERM交给当前task取消，穿过原measure_scenario的finally/stop_owned。service.py:151–161给application 45s，覆盖旧API的30+10s清理，再卸载/结束自有engine。新回归覆盖取消到finally及handler移除。 |

此处仅修复新增外层的实际取消边界，不扩大到业务调度或通用进程管理。协作取消测试使用模拟controller；实际API进程清理的连接关系经源码核对，未冒称已在真实GPU异常场景执行。

## Contract Check

- **Only parallel：** 服务环境由固定字典构造，N1/N2只改变OLLAMA_NUM_PARALLEL；同一release路径、models-ro、HOME、4096上下文、keep-alive与单模型限制保留。每场复制原协议只选当前entry，不改语料、两题、模式、manual、CONTROL及应用c2；正常轮换须完成/取消本场并结束自有服务。
- **Version/capacity：** mixed.py:92–127、174–185按协议版本/digest和全GPU正值校验；新协议从实际runner启动日志读取-np、总-c及完整offload，N1/N2分别要求4096/8192总context，每请求仍4096。旧协议保留原驻留字节断言。错误容量、部分GPU或缺收据不会被当作成功容量。
- **Arrival/publication：** 已验证的30s绝对到达、case.mode分发及effective_body_ms复用未改。传输通知与有效正文分列，block/失败/不可用保持None；没有从首chunk直接计算精确排队。
- **Failures and slots：** 外层预写四场unexecuted/result=None；场景子工具保存原观测及未执行记录。版本、容量或代码身份失效使本场停止并保留后续None，无补题或搜索其他槽数。语义失败仍留原收据，不被伪装成零延迟。
- **Service boundary：** 仅操作本启动器持有的进程组，先拒绝已占用的监听，再以隔离模型路径启动；没有主systemd服务变更。脚本本身不创建namespace，执行仍使用设计既定的专用namespace入口。
- **Qualification：** 工具只收集数据，不把旧runner自动质量汇总当人工资格。结果须以同新版N1为分母；N1已交付而N2新增None是实质退步，不能引用旧0.24的共同阻断豁免。20%只是后续验证门槛，其他成本列取舍，不要求所有字段全面改善。

## Validation Record and Limits

主线程提供：最初9项定向测试通过；取消缺口修复后新增协作取消回归，**10 passed，1.79s**。源码覆盖新/旧容量契约、错误容量/上下文/部分GPU拒绝及取消清理；本审阅未重跑、未扩矩阵。

实际槽初始化、运行资源、完整公开答案及同版两轮收益仍待既定真实实验记录；当前代码检查不能代替这些结果。默认、工作预算、发布与未知语义保持原边界。


## Follow-up — Scene Failure Propagation

已只读核实 require_valid_scene（run_engine_parallel_service.py:44–48、148）：即使capacity已经通过，任一acceptance.scenarios[*].error也会进入既有停止/清理分支，后续场景保持未执行None。检查不以样本block或effective_first_body_ms=None作为环境错误，正常Deep预算通知仍是有效观测。test_engine_parallel_probe.py:92同时覆盖这两个分支。主线程记录新增回归先ImportError为红，修正后相关 **11 passed，1.80s**；本审未重跑。该具体缺口已解决，无新增未解决阻断，不扩矩阵。
