# Legacy Outline Results

## Decision
2026-11-06，独立critic/defender均确认：已曝光题取得可重复的局部交付改善；不授默认资格，不能称Deep性能问题全部解决。业务冻结1b82955，原生模型qwen3.5:9b、同0.40.15双槽、同完整17资料、同预算，H0/H1/H1/H0四场全部保留。

| Round | H0 useful first body | H1 useful first body | H1 assessment |
| --- | --- | --- | --- |
| 1 | None；180.016s预算通知 | 165.511s | 6 total / 5 judged / 1 unknown |
| 2 | None；180.022s预算通知 | 161.583s | 6 total / 5 judged / 1 unknown |

四份生成输入及原始正文逐字相同；H1公开正文保留9小时、600分钟=10小时、芦序记录更长、8W/5W条件、不能推断同负载优劣及双来源，两个独立全文评审未见实质回退。原generic自动quality=0不是该题完整人工判据，保留原值而以冻结manual逐项裁决。H0没有有效正文，不能以180秒当成功样本计算有效TTFT提速率。

## Actual Cost and Remaining Bottleneck
H0两轮各12逻辑/12物理HTTP，H1各10/10；合计44逻辑=44物理，无SDK重试。实际judge为8+8→6+6，下降25%；总HTTP24→20，下降16.7%。原9候选并未全部开始，因此不是完成9→6。H0每场两条物理调用因请求限额取消；H1让原未获得预算的末尾条件限制也进入核验。

H1五项有实际true及正确理由，简写“**结论**：不能”两次思考到length/空正文，仍为None而非true/false，公开未完全核验提示保留。这个残句缺少问句语境，不能再作为纯标题删除。生成后仍等待约123–128秒；分句级生成式核验的架构成本远高于合理用户等待，下一主线按用户最新要求调研并改为有界推理与轻量验证，暂停新增提示/采样矩阵。

## Verification and Evidence
实施红8失败→定向143通过；完整矩阵2728通过、6跳过，5个安装测试受宿主代理影响，清除代理后该文件16通过。Ruff通过；未改业务来掩盖环境失败。详见review/tracking.md及validation日志。

完整真实请求/响应/判定/成本/环境归档validation/legacy-outline-raw-v1.tar.gz；协议、工具、金例及两份独立结果报告同目录可追溯。实验服务结束并卸载，主配置不变，结构筛选仍默认false。无新留出资格结论。
