# Native Backport NLI Results

## Execution

协议为nli-protocol-backport-v1.json，应用HEAD ad88f0f，运行时0.24.0-format-backport，原生runner同源重编且使用原版CUDA库。原27完整输入、P0/P1三轮162槽均执行，一槽一次HTTP200/stop，零重试、零预热。实际加载33/33层GPU，权重5.6GiB、KV1.4GiB、计算图555.3MiB在CUDA0；不得以较新运行时34/34的结果替代。

第一次准备阶段health误用继承代理而拒连，没有任何模型调用；保留v1 preparation-failure记录。v2控制器显式禁用health代理，worker沿原隔离环境清除代理，未改模型请求。宿主服务已空驻留，候选首槽包含5663.18ms冷加载耗时，不剔除。

## Observations

| Arm | Factual labels | Strict JSON | Unknown | P50 ms | P95 ms |
|---|---:|---:|---:|---:|---:|
| P0 | 72/78 | 78/81 | 3/81 | 616.98 | 741.15 |
| P1 | 78/78 | 81/81 | 0/81 | 729.02 | 949.80 |

P95按冻结协议使用(n-1)q线性插值（N=81时此处与最近秩相同），所有81槽参与耗时统计。intro三条保留原分母与任意bool诊断，不强行设true标签。

P1来源映射和所有事实标签正确，但negative_fabricated_source三轮rationale均止于来源文件名，没有完整拒绝依据。不能把格式与布尔成功当作理由质量通过；也不能把该结果改写为解析未知。完整事实理由仅75/78可证，QA36暂不准入。原P0来源误判和无效JSON均保留。

## Next Stage

P2尚未实施。另行设计最小P3完整理由提示，只改变一次输入表达，不改schema、parser、调用数或判据。独立全文审阅见nli-backport-v1-audit-critic.md/defender.md；原始所有响应、调用、manifest、GPU与准备失败记录见nli-backport-v1-raw.tar.gz。默认仍关闭。
