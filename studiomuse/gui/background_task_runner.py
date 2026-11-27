"""Run blocking work off the GTK main loop.

Fixes review 03 finding 1 (LLM HTTP calls freezing the UI): ``work`` runs
in a daemon thread, and its result or error is delivered on the main loop
through ``schedule`` (``GLib.idle_add`` by default), so GTK stays on the
main thread and the window keeps responding.
"""

from __future__ import annotations

from threading import Thread
from typing import Any, Callable, TypeVar

T = TypeVar("T")

Schedule = Callable[[Callable[[], bool]], Any]
Starter = Callable[[Callable[[], None]], None]


class BackgroundTaskRunner:
    """Run ``work`` in the background, deliver its outcome on the loop."""

    def __init__(
        self, schedule: Schedule | None = None, start: Starter | None = None
    ) -> None:
        self._schedule: Schedule = (
            schedule if schedule is not None else self._idle_schedule
        )
        self._start: Starter = start if start is not None else self._thread_start

    def run(
        self,
        work: Callable[[], T],
        on_done: Callable[[T], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        """Start ``work``; schedule ``on_done(result)`` or ``on_error(error)``."""

        def worker() -> None:
            try:
                result = work()
            except Exception as error:  # delivered to on_error, never re-raised
                # Bind now: Python unbinds ``error`` when this block ends,
                # before GLib runs the scheduled callback.
                failure = error
                self._schedule(self._once(lambda: on_error(failure)))
            else:
                self._schedule(self._once(lambda: on_done(result)))

        self._start(worker)

    @staticmethod
    def _once(callback: Callable[[], None]) -> Callable[[], bool]:
        """Wrap ``callback`` so the scheduled call returns False (run once)."""

        def run_once() -> bool:
            callback()
            return False

        return run_once

    @staticmethod
    def _idle_schedule(callback: Callable[[], bool]) -> Any:
        # Imported here so this module stays importable without gi.
        from gi.repository import GLib

        return GLib.idle_add(callback)

    @staticmethod
    def _thread_start(worker: Callable[[], None]) -> None:
        Thread(target=worker, daemon=True).start()
