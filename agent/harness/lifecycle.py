"""
Lifecycle Hooks

Provides before_skill, after_skill, and on_error hooks that the
orchestrator calls around each skill execution.

Hooks are callables that receive (skill_name, context, result) and
can perform logging, tracing, metrics, or state manipulation.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent.skills.base import SkillContext, SkillResult
from core import request_budget as work
from core.async_work import await_owned
from core.workflow_steps import adrive, drive
from utils.log_utils import log

__all__ = [
    "LifecycleHook",
    "HookType",
    "LifecycleManager",
]


class HookType:
    """Hook type constants."""

    BEFORE_SKILL = "before_skill"
    AFTER_SKILL = "after_skill"
    ON_ERROR = "on_error"


@dataclass
class LifecycleHook:
    """
    A registered lifecycle hook.

    Attributes:
        name: Human-readable name for the hook
        hook_type: One of 'before_skill', 'after_skill', 'on_error'
        callback: Callable to invoke
        priority: Lower values run first (default 100)
    """

    name: str
    hook_type: str
    callback: Callable
    priority: int = 100


class LifecycleManager:
    """
    Manages lifecycle hooks for the agent harness.

    Supports three hook points:
    - before_skill: Called before a skill executes
    - after_skill: Called after a skill succeeds
    - on_error: Called when a skill fails

    Example:
        >>> lm = LifecycleManager()
        >>> lm.on_before_skill(logging_hook)
        >>> lm.on_after_skill(metrics_hook)
        >>> lm.on_error(error_handler)
    """

    def __init__(self):
        self._hooks: dict[str, list[LifecycleHook]] = {
            HookType.BEFORE_SKILL: [],
            HookType.AFTER_SKILL: [],
            HookType.ON_ERROR: [],
        }

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def _register(self, hook_type: str, callback: Callable, name: str, priority: int):
        hooks = self._hooks[hook_type]
        hooks.append(LifecycleHook(name or callback.__name__, hook_type, callback, priority))
        hooks.sort(key=lambda hook: hook.priority)

    def on_before_skill(
        self,
        callback: Callable,
        name: str = "",
        priority: int = 100,
    ) -> None:
        """
        Register a hook to run before a skill executes.

        Callback signature:
            (skill_name: str, context: SkillContext) -> Optional[dict]

        A hook may optionally return a dict of state increments (e.g.
        ``{"shared_state": {"relevant_memories": [...]}}``) that the
        orchestrator merges into the graph state so downstream nodes see them.
        Returning ``None`` (the default) is a no-op.
        """
        self._register(HookType.BEFORE_SKILL, callback, name, priority)

    def on_after_skill(
        self,
        callback: Callable,
        name: str = "",
        priority: int = 100,
    ) -> None:
        """
        Register a hook to run after a skill executes successfully.

        Callback signature:
            (skill_name: str, context: SkillContext, result: SkillResult) -> None
        """
        self._register(HookType.AFTER_SKILL, callback, name, priority)

    def on_error(
        self,
        callback: Callable,
        name: str = "",
        priority: int = 100,
    ) -> None:
        """
        Register a hook to run when a skill fails.

        Callback signature:
            (skill_name: str, context: SkillContext, error: Exception) -> None
        """
        self._register(HookType.ON_ERROR, callback, name, priority)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    @staticmethod
    def _merge_increments(increments: dict, update) -> None:
        if isinstance(update, dict):
            for key, value in update.items():
                if key == "shared_state" and isinstance(value, dict):
                    increments.setdefault(key, {}).update(value)
                else:
                    increments[key] = value

    def _callbacks(self, kind):
        from agent.guardrails.manager import GuardrailBlockError

        increments = {}
        for hook in self._hooks[kind]:
            try:
                value = yield hook.callback
            except Exception as exc:
                if kind != HookType.ON_ERROR and isinstance(
                    exc, GuardrailBlockError | work.BudgetExceeded
                ):
                    raise
                log.warning("{} hook '{}' failed: {}", kind, hook.name, type(exc).__name__)
                continue
            if kind == HookType.BEFORE_SKILL:
                self._merge_increments(increments, value)
        return increments

    def _fire(self, kind, *args):
        def perform(callback):
            if kind != HookType.ON_ERROR:
                work.check_active()
            return callback(*args)

        return drive(self._callbacks(kind), perform)

    async def _afire(self, kind, *args):
        return await adrive(self._callbacks(kind), lambda callback: await_owned(callback, *args))

    def fire_before_skill(self, skill_name: str, context: SkillContext) -> dict[str, Any]:
        """Collect ordered state increments from the hooks preceding the skill."""
        return self._fire(HookType.BEFORE_SKILL, skill_name, context)

    def fire_after_skill(self, skill_name: str, context: SkillContext, result: SkillResult) -> None:
        self._fire(HookType.AFTER_SKILL, skill_name, context, result)

    async def afire_before_skill(self, skill_name: str, context: SkillContext) -> dict[str, Any]:
        return await self._afire(HookType.BEFORE_SKILL, skill_name, context)

    async def afire_after_skill(
        self, skill_name: str, context: SkillContext, result: SkillResult
    ) -> None:
        await self._afire(HookType.AFTER_SKILL, skill_name, context, result)

    def fire_on_error(self, skill_name: str, context: SkillContext, error: Exception) -> None:
        self._fire(HookType.ON_ERROR, skill_name, context, error)

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    def clear(self) -> None:
        """Remove all hooks."""
        for hook_type in self._hooks:
            self._hooks[hook_type].clear()

    def list_hooks(self) -> dict[str, list[str]]:
        """List all registered hook names by type."""
        return {hook_type: [h.name for h in hooks] for hook_type, hooks in self._hooks.items()}
