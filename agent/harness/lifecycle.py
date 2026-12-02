"""Ordered hooks around skill execution in the sync and async harness."""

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
    """Lower priority numbers execute first within each hook type."""

    name: str
    hook_type: str
    callback: Callable
    priority: int = 100


class LifecycleManager:
    """Run before, after and error callbacks in registration order within each priority."""

    def __init__(self):
        self._hooks: dict[str, list[LifecycleHook]] = {
            HookType.BEFORE_SKILL: [],
            HookType.AFTER_SKILL: [],
            HookType.ON_ERROR: [],
        }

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
        """Register callback(skill_name, context), which may return state increments."""
        self._register(HookType.BEFORE_SKILL, callback, name, priority)

    def on_after_skill(
        self,
        callback: Callable,
        name: str = "",
        priority: int = 100,
    ) -> None:
        """Register callback(skill_name, context, result) for successful skills."""
        self._register(HookType.AFTER_SKILL, callback, name, priority)

    def on_error(
        self,
        callback: Callable,
        name: str = "",
        priority: int = 100,
    ) -> None:
        """Register callback(skill_name, context, error) for failed skills."""
        self._register(HookType.ON_ERROR, callback, name, priority)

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

    def clear(self) -> None:
        """Remove all hooks."""
        for hooks in self._hooks.values():
            hooks.clear()

    def list_hooks(self) -> dict[str, list[str]]:
        """List all registered hook names by type."""
        return {hook_type: [h.name for h in hooks] for hook_type, hooks in self._hooks.items()}
