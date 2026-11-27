"""Show modal message dialogs.

Merges ``show_message`` and ``DialogBuilder.create_message_dialog`` from
``core.utils.ui`` (review 03 finding 9): errors get their own dialog type
so a failure no longer looks like progress text.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk


class MessagePresenter:
    """Show modal info and error dialogs, destroyed once answered."""

    def show_error(self, parent: Optional[Gtk.Window], text: str) -> None:
        """Show ``text`` in a modal error dialog owned by ``parent``."""
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        self._present(Gtk.MessageType.ERROR, parent, text)

    def show_info(self, parent: Optional[Gtk.Window], text: str) -> None:
        """Show ``text`` in a modal info dialog owned by ``parent``."""
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        self._present(Gtk.MessageType.INFO, parent, text)

    @staticmethod
    def _present(message_type: Any, parent: Optional[Gtk.Window], text: str) -> None:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        dialog = Gtk.MessageDialog(
            transient_for=parent,
            flags=Gtk.DialogFlags.MODAL,
            message_type=message_type,
            buttons=Gtk.ButtonsType.OK,
            text=text,
        )
        dialog.run()
        dialog.destroy()
