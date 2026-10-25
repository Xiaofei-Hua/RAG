# NLI Results

## Measured Outcome

三轮AB/BA/AB、每臂每轮新进程/独立缓存，共72逻辑、72物理HTTP；无SDK重试/缓存替代槽位。T 30/36可判且语义正确、6unknown；TJ 36/36二值判断正确、coverage=1。

| Arm | Boolean correct | Unknown | P50 ms | P95 ms |
|---|---:|---:|---:|---:|
| T | 30/36 | 6 | 17832.180 | 43488.074 |
| TJ | 36/36 | 0 | 584.479 | 750.120 |

分位数严格使用(n−1)q线性插值，包含T六条截断请求的全部等待。TJ相对T P50减少96.7%、P95减少98.3%；这是逐条NLI调用，不是完整QA收益，12个内容重复三遍也不是36条独立内容。

## Independent Semantic Adjudication

critic逐条检查TJ全部36，defender逐条检查T全部36，并对TJ争议理由独立复核。TJ的33条无争议；另3条同一condition_neg理由准确说明“60摄氏度没有误差界限记录”，判false，但末句用了过强的“与检索内容矛盾”。critic严格解释保留33/36；defender与主裁依据完整理由判36/36：没有断言真实误差大于0.3%或实际界限不存在，资料缺口、温度归属和否定支持结论均准确；原门槛不要求false另作矛盾/不支持三值分类。原文、两种解释及逐sample结果全部保留，不删除分歧、不修改期望值。该措辞作为非阻断质量诊断，不对外宣称理由完美。

允许按原后续门槛进入QA，未授默认资格。若完整QA出现错误拒绝、来源声明不支持或coverage不足，必须保持关闭、另行复现修订；不能把NLI速度替代QA质量。

## Failure Evidence

T六条均HTTP200、finish=length、4096 completion tokens、空正文，不能算false或解析格式成功。r1 condition_pos/comparison_neg/missing_pos，r2 numeric_pos/condition_pos，r3 condition_pos。真实reasoning尾段中部分样本反复处理旧entailed与末尾supported格式冲突，支持该矛盾确会占用推理的观察；仍没有消融证明唯一根因。没有从隐藏推理抽取答案、添加字段别名或删除声明。

全局T已另外出现intent截断，继续不合格。此NLI的judge载荷可由用途限定预算重现；全QA两臂只对judge应用预算，其他节点保留原参数。用途隔离红6失败/39通过，修复和真实HTTP回归84通过，消息和预算/J参数等价测试通过；第一次错误测试路径未运行与中间E2E夹具未恢复工厂失败记录保留。
