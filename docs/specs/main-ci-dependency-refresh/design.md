# Dependency repair

## Evidence and approach

[后端](https://github.com/Xiaofei-Hua/RAG/actions/runs/48532092790) 9 项失败、11 项初始化错误均缺少 tokenizers。PHM 评测夹具会导入该包再替换分词器。本机 local-models 间接安装了它。用 uv add 只声明 dev extra，复用已有锁版本 0.22.2。用隔离虚拟环境复核无 torch 和 transformers。
[浏览器](https://github.com/Xiaofei-Hua/RAG/actions/runs/48532092832) 在执行测试前被生产审计拦下。按既有 [Web 规范](../web-sanitizer-lock-refresh/requirements.md) 只用 npm 更新工作区锁中的 DOMPurify，从 3.4.17 到当前范围内已修补的 3.5.1。见 [首个公告](https://github.com/advisories/GHSA-qm7q-q8h9-jg8q) 与 [后续公告](https://github.com/advisories/GHSA-hrxw-jjj6-2g2j)。保持 manifest、Docker 构建和 CI 审计要求，不放宽限制。

## Impact and validation

沿用现有 CI、Docker、输入输出和热路径，零新增服务调用。无图状态或权限变化。开发环境增加一个已有的分词器依赖，浏览器资产随构建再生成。按 CI 配置跑干净测试、npm ci、生产审计、构建与 Playwright。若补丁不兼容，改选同范围其他通过审计和测试的版本，保留原检查。
