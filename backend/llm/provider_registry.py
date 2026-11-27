"""Resolve provider names to LLM instances via injected factories."""

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderDescriptor:
    """Metadata about a registered provider, e.g. for /health."""

    name: str
    label: str


class UnknownProviderError(ValueError):
    """Raised when a provider name is not registered."""


class ProviderRegistry:
    """Creates and caches LLM instances, one per (name, temperature)."""

    def __init__(
        self,
        factories: Mapping[str, tuple[ProviderDescriptor, Callable[[float], Any]]],
    ) -> None:
        self._factories = dict(factories)
        self._instances: dict[tuple[str, float], Any] = {}
        self._lock = threading.Lock()

    def resolve(self, name: str, temperature: float) -> Any:
        """Return the instance for (name, temperature), creating it once."""
        if name not in self._factories:
            valid = ", ".join(sorted(self._factories))
            raise UnknownProviderError(
                f'Unknown LLM provider "{name}". Valid providers: {valid}.'
            )
        key = (name, temperature)
        with self._lock:
            if key not in self._instances:
                _, factory = self._factories[name]
                self._instances[key] = factory(temperature)
            return self._instances[key]

    def descriptors(self) -> tuple[ProviderDescriptor, ...]:
        """Return every provider descriptor, sorted by name."""
        return tuple(
            self._factories[name][0] for name in sorted(self._factories)
        )
