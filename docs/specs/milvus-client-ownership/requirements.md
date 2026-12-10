# Requirements

## Scope

表面需求：PHM 组件健康检查可靠。实质需求：一次探针不能破坏正在工作的知识检索连接。2026-09-12 在干净 Web 集成工作区实测「成功检索 → GET /health → 新 query」得到 `ConnectionNotExistException` 和空结果；重复旧 query 命中缓存会掩盖故障。本变更是已授权部署/真实评测范围内的必要缺陷修复。

- **REQ-001** WHEN 一个 MilvusManager 关闭，THE SYSTEM SHALL 仅移除自己创建的连接别名。
- **REQ-002** WHEN 健康检查完成，THE SYSTEM SHALL 保持其他已存活 manager 的未缓存检索可用。
- **REQ-003** IF Milvus 不可用，THE SYSTEM SHALL 保留既有降级语义，不把空结果或不可用改为可信 0 分。

不改变 collection、数据库路径、API 响应或 embedding 指纹契约。
