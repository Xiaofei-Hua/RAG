# Reasoning Fallback Results

## T at 4096
三次完整HTTP200/stop/DONE，均实际思考；全题0/3，T1/T3遗漏85Pa且续写伪对话，T2正文为空、首正文时间None。完成时间38.824/84.926/38.843s。退路未合格，默认不改。

T2的6823个非空纯思考SSE事件与采样flush源码支持越4096窗口的token下界；T1/T3无精确输入token数，不能等同归因。旧max_completion_tokens并非native实际4096输出硬上限。完整raw/metadata在validation/cold-results/raw.tar.gz。后续S选择与H容量为不同假说，不追溯改判此失败。

## H Preparation
原生与OAI debug渲染相同，但8k预载只32/33 GPU，size8933014464/vram6445453312。按协议未执行任何生成，三槽None，不是质量FAIL。同期另一任务占用GPU，不能据此断言本机独占时8k放不下。保留原实验目录；未来在空闲环境必须另建冻结运行，不覆盖本次缺测。
