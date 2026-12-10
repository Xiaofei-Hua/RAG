# Skills

Each skill is a self-contained capability unit that implements `BaseSkill`. The
source of truth is the **directory** form: `agent/skills/<name>/skill.py`.

## Interface

```python
class BaseSkill(ABC):
    name: str
    description: str

    @abstractmethod
    def execute(self, context: SkillContext) -> SkillResult: ...

    @abstractmethod
    async def aexecute(self, context: SkillContext) -> SkillResult: ...
```

Each skill directory may also carry `prompts.py` (re-exporting from
`core/prompts/profile_prompts.py`), `config.yaml`, and a `README.md`.

## Pipeline Flow

```
AgentSkill -> ToolsSkill
                | ordinary tools only -> GenerateSkill
                + retrieval present -> RetrieveSkill -> GradeSkill (conditional edge)
                                           |                +-> GenerateSkill
                                           |                +-> RewriteSkill -> AgentSkill
                                           +-> shared RetrievalWorkflow
                                               plan -> retrieve -> authority/select
                                               -> accept|weak|conflict|empty
```

`RetrieveSkill`、Fast 模式和 MCP `rag_retrieve` 默认复用同一 `RetrievalWorkflow`。
外层 LangGraph 拓扑不变，但检索节点内部已经不是固定的单次 Dense+BM25 调用。
`GradeSkill` 只决定路由，不写共享状态；Rewrite 达到次数/预算边界时可进入 Generate 终止路径。
生成结果由 harness 必经输出检查后发布，完整边界见 `../AGENTS.md`。

## Adding a Skill

1. Create `agent/skills/<name>/skill.py` inheriting `BaseSkill`.
2. Set `name` and `description` class attributes.
3. Implement `execute()` and `aexecute()`.
4. Register in `agent/harness/orchestrator.py` `register_defaults()` (or wire
   into `build_graph()`).

## Current Skills

| Skill | File | Description |
|-------|------|-------------|
| agent | agent/skills/agent/skill.py | Tool-call decision node |
| tools | agent/skills/tools/skill.py | Ordinary tool execution and retrieval handoff; wired by build_graph() |
| retrieve | agent/skills/retrieve/skill.py | Adaptive/corrective retrieval with shared workflow, hybrid channels and safe terminal states |
| grade | agent/skills/grade/skill.py | Document relevance grading |
| rewrite | agent/skills/rewrite/skill.py | Query rewriting |
| generate | agent/skills/generate/skill.py | Bounded single generation, adaptive checked publication; legacy reasoning/grounding preserved |

> Note: `IntentSkill` has been removed — intent classification lives in the chat
> router (`api/routers/chat.py` via `core/intent/classifier.py`), not in the graph.
> Legacy flat shim files (`agent/skills/*_skill.py`) have also been removed — they
> only re-exported the directory skills. Always use the directory form above.

## Local Execution Policy

合格本地9B/general控制调用256、最终生成2048 tokens，最多一次最终作答，不在线逐句judge。所有实际SDK调用共用可选单槽调度；ModelBusyError必须越过控制/改写/生成retry到Harness终止，不能继续调用或填0分。generate按同一选择函数将比较/任何已改写问题留在完整bounded路径，其它问题条件合并后分段检查发布。完成性走generation_outcome/model_queue_outcome，检查器/receipt仅在SkillContext，详见[状态契约](../AGENTS.md)与[设计/实测](../../docs/specs/local-scheduling-streaming/)。
