# Implementation Critic — Judge Intro Rationale (P4)

**Date**: 2026-10-29  
**Mode**: 完整critic；独立只读生产diff、golden、实际HTTP mock回归、原始失败与新192槽协议。与E6/E7分开裁决。

## Verdict

- 新增Critical / High / Medium / Low：0 / 0 / 0 / 0。
- **P4当前实施无剩余阻断，可在主线完成Ruff及冻结后进入192槽核验。** 该结论只授予实验资格；模型理由是否改善尚未证明，后续QA36仍以192全文合格为前提。

## Findings

无新增未解决finding。临时QA基线的换行问题已修正并有红绿证据；新协议继承的旧臂名/分母文字也已在本次复读版本统一，没有遗留首调用阻断。

**praise (non-blocking)**：生产只在DomainProfile的entail_single末尾追加已批准语义规则；没有用声明过滤、布尔改写或理由后处理掩盖原始错误。

## Production and Test Assessment

`core/prompts/domain_profile.py`中P4改动与设计追加文字一致。相同文件中的Fast规则属于另一stage，未混入核验指令。P4没有修改judge、source mapping、split_claims、schema、parser、预算、重试或计数；原P1前缀、可信规则位置及不可信资料/声明分隔均保留。

同步与异步继续共用原`_entail_prompt`，本地Ollama及JUDGE_SINGLE_CONTRACT_ENABLED默认关闭边界不变。完整新prompt参与原缓存key，未复用旧P1响应；批量和非本地接口仍旧路径。无法渲染、HTTP错误、解析不可用和熔断仍返回None，不转false或0，也不增加修复调用。

已读取永久golden及`test_answer_publication_api.py`的新HTTP断言：候选文字仅在single_contract为true的实际请求中出现；JSON/SSE、来源上下文开关和正负来源组合仍保持2个claim、2次实际judge请求和完整计数。原单元同时覆盖本地/非本地、同步/异步、绑定隔离、缓存和失败None。mock只证明输入与调用契约，不能证明真实模型会按新语义正确判断。

已保存验证：

- `judge-intro-local/red.log`为9失败/8通过，失败来自新完整golden及8个应启用P4的实际HTTP断言。
- `judge-intro-local/green.log`为161通过，17.02s。
- `judge-intro-local/probe-red.log`两臂因未配置新I1/I4策略失败；`probe-green.log`为28通过，2.94s。
- `fast-record-answer-local/frozen-probe-first.log`保留QA P1多余结尾LF的失败；当前`.rstrip("\n")`已复读，新增完整P1指令比较回归包含在`frozen-probe-green.log`的30通过中。该修正不改变192的正确NLI指令装配。
- `record-intro-full-matrix.log`为2482通过、6跳过、3警告，273.10s；Ruff由主线完成后记录。本评审未重复执行。

## Protocol Assessment

已用静态数据逐字比较确认：新协议前27个完整case对象等于原source-mapping协议；新增actual的claim/context与原QA r1-TjJ-c4第15行实际HTTP分隔内容相等，归档`actual-failing-wire.json`也等于该完整原记录。新context不会再套source renderer或额外[片段N]。四个控制保持同一上下文：180天true、90天false、错误否认已有资料false、把180天赋给资料未出现的另一对象false，均未把引言形式作为事实豁免。

当前I1恢复冻结P1，I4读取生产P4；两臂均source context/mapping/single/none/原judge预算开启，其余共同配置一致。临时NLI探针对实际指令与冻结baseline/candidate分别断言，映射非None才跳过原aentail；未改生产入口的降级和输出。E6/E7的Fast开关在此配置中为false，不产生第二因子。

当前协议已统一为32×2×3=192逻辑槽、每臂96；每臂90事实+6引言、84模型+12确定性，0预热。原27、两个引言、严格格式及候选门槛没有旧M0/M1或69模型分母残留。确定性raw为N/A，不能写成96个模型严格JSON通过；unknown与未执行保留且不合格。两个引言允许任一可解析bool，但必须给出完整、符合证据的理由；原false不会被强制翻true。

`source_mapping_verdict`和原模型fallback的每槽收据/完整实际HTTP继续保留。P4需要全部96槽质量合格且逐项不退步，之后才运行I1/I4的原三题c1/c4三轮QA36，并独立审候选18/18完整正文、全部理由及覆盖。旧失败不回写、新开发控制不称留出，默认及第3/4步资格不变。

本次仅静态读取并写本报告：**没有运行模型、测试或业务函数，没有修改生产代码、原始结果或HEAD。**
