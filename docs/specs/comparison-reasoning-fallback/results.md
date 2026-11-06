# Reasoning Fallback Results

## T at 4096
三次完整HTTP200/stop/DONE，均实际思考；全题0/3，T1/T3遗漏85Pa且续写伪对话，T2正文为空、首正文时间None。完成时间38.824/84.926/38.843s。退路未合格，默认不改。

T2的6823个非空纯思考SSE事件与采样flush源码支持越4096窗口的token下界；T1/T3无精确输入token数，不能等同归因。旧max_completion_tokens并非native实际4096输出硬上限。完整raw/metadata在validation/cold-results/raw.tar.gz。后续S选择与H容量为不同假说，不追溯改判此失败。
