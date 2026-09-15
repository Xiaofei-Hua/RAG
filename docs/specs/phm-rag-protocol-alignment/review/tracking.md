# Tracking

## Design Gate

独立critic与defender均为Critical=0、High=0，无新增发现ID；没有需要虚构关闭的C/H。两方已读回并接受以下实施约束：仅Chat Completions、实际选中Ollama子类的MockTransport与HTTP E2E、invoke/bind覆写、同步/异步/stream、general默认继承而显式profile覆盖不变。

## Evidence and Pending Work

根因及原九案/四探针结果已经在提交8978ec6归档，并由独立结果评审核验258来源SHA。两次180秒客户端超时、一个502和未知usage保持原记录。Grade未知/空对象为False与内部异常重试耗尽True是不同分支，设计及测试不得混同。

设计后已完成最小实现，永久回归有效红51 failed/18 passed，定向最终137 passed。首次完整矩阵缺少离线设置，因外部I/O按身份终止（exit143），原日志保留；离线补跑1724 passed、9 skipped、3 warnings，exit0。独立implementation-critic与implementation-defender均C/H=0，无需虚构发现关闭编号。命令、基线格式差异、提示签名和剩余风险见validation.md。

工程验证及独立登记的真实预算18案已完成；原生45案与PHM九案新留出尚未执行。修改范围限本RAG仓库，不改旧实验bundle或其他PHM组件；单元/E2E通过不等于质量改善或最终方案验收。

## Runtime Controls

初始设计非空驻留接管风险已改为预热前严格空态，实施F-01至F-04分别落实实例归属、冻结文件自校验、采样存活与新鲜性、统一绝对HTTP截止。初审与最终准入均保留于runtime-controls及runtime-controller两方文档，最终控制器3ad0a6e6、登记6adf10b2、自测v3共18项密封检查。这里只记录冷路径验证，不等同18案模型评分。

真实18案均已完成：17次200含1次可见截断、1次502，零客户端超时；36次provider终态完整，六份SSE usage未知。六条件均记录实际daemon/runner前后身份、清理自有进程与空驻留。F-04晚到主结果不改判由MockTransport反例覆盖，本轮未出现真实超时，不宣称实测900秒等待。一次性执行控制器保留冻结原件及自测日志，后续运行须使用新目录、新登记，不覆盖已有结果。

后续45/9留出不以本18案代替；本轮结果评审见runtime-results-critic.md及runtime-results-defender.md。

## Archive Reproduction

执行时控制器原件位于data/phm_system_eval/thinking-context-v1/rag-protocol-controls-v1/controller-frozen.py，SHA为3ad0a6e6d65e27fd0d1065593f46ef9c5c2a9a79153571daa35cbe00e3f9bc41。临时tests/integration入口结束后删除；需要重现控制器自检时先还原此原件到该路径，并按controller-registration.json恢复其引用的原评审字节。执行时四份review原字节已保存到protocol-controls-archive/，当前文档仅规范化行尾空格，新旧SHA见review-format-provenance.json。正式新推理必须另建登记和结果目录，不得覆盖本18案。

原根索引中的报告SHA指向8978ec6版本，implementation节添加后未及时更新；其余313项原SHA匹配。旧索引和所引用报告字节已保存于protocol-controls-archive/，新索引更新到当前报告；原实验记录未变。F-05文案修正：180秒HTTP截止/晚归有密封模拟，900秒await_terminal观察分支本轮未运行验证，正常18案的终态核验与其分开。

## Results Gate

两方独立结果评审新增Critical=0、High=0；475原始SHA、18案、36调用和1189样本核对一致。F-05为Medium文案范围误述，critic已读回修订，defender裁决accepted-by-defender；本表归档该接受，不伪造生产修复或永久回归测试。原失败、未知与留出门槛不变。

| ID | Severity | Disposition | Verification |
| --- | --- | --- | --- |
| F-05 | Medium | accepted-by-defender | 两份runtime-results评审；报告现区分HTTP截止密封模拟、正常终态实测、未触发的900秒观察。 |

最终派生artifact在独立读取版本之后只补充了三组Sparse警告的限制及归档原件SHA，475份执行原始文件及所有案件字段不变；最终根索引再次逐项核验。此次只有结果/报告归档，无生产代码改动，未重新运行模型或全量单元矩阵。
