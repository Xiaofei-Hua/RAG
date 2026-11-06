# Tracking

| ID | Severity | Status | Evidence |
|---|---|---|---|
| Design | — | accepted | critic.md / defender.md 并行独立评审，Critical/High为0；只准入16次诊断 |
| Debug field | — | corrected before execution | 原生字段为 _debug_render_only / _debug_info，MockTransport全场确认无隐藏生成 |
| GPU residency | — | implemented before execution | 非零size==size_vram校验及实际服务日志；失败则准备无效，不当质量0分 |

实现独立review待归档；无未解决Critical/High设计发现，不新增实验臂或默认切换。
