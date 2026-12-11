"""Extension points: stage factories and lifecycle hooks."""

from qlora_memory_lab.plugins.hooks import HookManager
from qlora_memory_lab.plugins.registry import StageRegistry

__all__ = ["HookManager", "StageRegistry"]
