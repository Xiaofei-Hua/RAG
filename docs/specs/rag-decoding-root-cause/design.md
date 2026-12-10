# Design

## Root Evidence
P4只改变judge提示；r1-I1-c1 comparison第9条与r1-I4-c4 comparison第17条完整生成payload完全相同。前者约160s、54358 reasoning字符、正文0。多源first/retry payload也相同但输出不同。因此不把P4和生成停滞混为因果，也不把T0当可重复性保证。P4原36按用户新指示终止：33最终+3中断全部保留，候选已先因c4三超时失败；不再重复完整失败大矩阵。

当前api/show证据：模型参数temperature1/top_p.95/top_k20/presence1.5；RAG wire显式temperature0。原生sample.Sampler在T0直接greedy，跳过其他采样过滤；当前ollama-engine构造不消费presence/frequency/repeat penalty。OpenAI适配器未指定top_p会强写1.0，只读取max_tokens而忽略既有max_completion_tokens4096。以上是不同因素，首轮只改变T，其他缺口不混改。
[Qwen3.5-9B官方卡](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)建议按模式采样并说明重复/语言混合的取舍；本试验仅温度因子，不冒称官方全套配置。相关源码与范围由core-bottleneck-defender.md独立复核。

## Minimal Experiment
四个已曝光实际请求：Thinking comparison与multisource；Fast Cobalt转换来源遗漏与八参数完整性控制。Thinking多源首请求同样为空正文，属于第二个已曝光问题/完整性控制；Fast八参数为已通过完整性控制。不是留出，也不是完整RAG。每个payload使用现存模型实际HTTP的system/user全消息及原参数；参考答案/manual仅在协议，绝不发送模型。
A原T0；S只把Thinking温度改1.0、Fast改0.7（按用途分别报告，每对唯一变化均为温度）。同backport/原权重/原字段/原思考策略，top_p仍缺省及native无罚项现状保持。不要一起修4096预算兼容，避免把提前截断误认作结束循环。

3轮A/S、S/A、A/S，6场×4请求=24，场间fresh Python进程，每场原native16token预热1次，共6；所有GPU实验串行，测试先于计时。每请求一次真实HTTP，无SDK/整槽重试，统一60秒墙钟诊断上限（与生产180秒不同，双臂同限；只诊断是否及时生成完整正文，不拿该截断值直接声称生产收益）。已发送失败时长实际测量，未发送None。任何截断/无finish-stop或DONE/缺正文判未完成，完整产出再按原全部事实、条件、比较结论、来源性质、语言与引用人工实审。

按模式独立选择：每个候选模式须6/6完整质量，且该模式每个同题三轮不得出现相对A的新质量退步；只有两模式都合格才称合并12/12。报告每模式全6槽和各同题3槽延迟、reasoning字符、正文字符、所有失败，不只看成功集。在S该模式6/6完整质量前置成立后，Thinking某同题S3/3完整而A至少1/3在60秒内未完整（超时/无正文），即可记录完成率改善；内部循环仅据实描述，不自造字符阈值。另一准入分支仅当两臂该模式各6槽正文首到达均完整可用时，按线性(N−1)q计算S/A的P50<=0.8且P95<=1.05；任一缺失即相应分位/比值None，不选成功子集。通过其中一条才值得进入用途隔离修复设计；Fast若仍遗漏转换，不再继续叠提示，转向确定性完整ComparisonPlan路线。任一mode单独判决，不能互相覆盖失败。这是小实验路线选择，不是默认门槛替代；原质量、正式性能与3/4门槛不变。

## Harness and Validation
临时探针仅在tests/integration，复用现有HTTP原字节/到达记录器。主controller读取冻结协议、每场新进程，warmup和24槽分开。客户端流读取由同一60秒wall deadline包住；即时保存每槽结果，异常保留实际partial body，断连/取消不伪造None为0。旧observer complete_body=false现状原样保留，用实际finish/DONE与error另判完成；缺usage为None，不以字符冒充tokens。
先MockTransport验证真实payload唯一T变化、manual不泄露、分片SSE/缺正文/超时及全计划身份和无自动重试；无业务逻辑修改，因此无需为了诊断重复整个生产矩阵。仅实验工具，不声称已验证产品API端到端。实施审查确认后首调。原完整业务矩阵2483已归档，但不拿它替代新探针验证。

## Safety, Rollback and Invariants
不改生产源/配置/业务索引、不增共享状态。数据来自当前合成隔离语料。模型原始失败和停止决定完整保留；停止此临时探针即回原行为。计算可靠性与输出交付契约另由独立critic调查，不用本轮猜测替代设计。缺证据/None与发布前检查契约均不改变。
