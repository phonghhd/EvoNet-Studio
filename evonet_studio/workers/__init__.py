"""Isolated subprocess compute workers for EvoNet-Studio (Training & Multi-Node Distributed CLI)."""

from __future__ import annotations

__all__ = ["EVENT_PREFIX", "execute_training_spec"]


def __getattr__(name: str):
    if name in ("EVENT_PREFIX", "execute_training_spec"):
        from evonet_studio.workers import train_worker

        return getattr(train_worker, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
